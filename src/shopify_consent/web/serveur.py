"""Serveur HTTP local : 127.0.0.1 seulement, contrôle de l'hôte (DNS rebinding), jeton pour toute écriture."""
import os
import secrets
import socket
import socketserver
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import annotations, client, exports, fiches, formulaire, pages, scanner, stockage, video, visite
from .archive import Refus

LIMITE_REQUETE = 50 * 1024 * 1024  # plafond du corps d'une requête d'analyse (le zip compressé)
LIMITE_FORMULAIRE = 1024 * 1024  # plafond du corps d'un formulaire d'annotation
LIMITE_VISITE = 10 * 1024 * 1024  # plafond du corps d'une requête d'import de visite
VISITE_EN_COURS = "Une visite est déjà en cours : attendez qu'elle se termine (environ 3 min 30)."
ACTIONS_ANNOTATION = ("annoter", "ajouter", "supprimer", "exporter", "video")
ACTIONS_CLIENT = ("exporter", "video")  # refusées si la version client est impossible
VIDEO_EN_COURS = "Une vidéo est déjà en cours : attendez qu'elle se termine (une minute environ)."
LIMITES = {**dict.fromkeys(ACTIONS_ANNOTATION, LIMITE_FORMULAIRE), "visiter": LIMITE_FORMULAIRE,
           "importer": LIMITE_VISITE}


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # sous Windows, SO_REUSEADDR laisserait prendre un port déjà occupé
    allow_reuse_port = False

    def __init__(self, donnees, port, maintenant=None, dossier_fiches=None, commande_scanner=None):
        self.donnees = Path(donnees)
        self.dossier_fiches = Path(dossier_fiches) if dossier_fiches else self.donnees / fiches.DOSSIER
        self.jeton = secrets.token_urlsafe(32)
        self.maintenant = maintenant or datetime.now
        self.verrou = threading.Lock()
        self.visites = scanner.Visites(self.donnees, commande_scanner, self.verrou, self.maintenant)
        self.videos = video.Videos(self.donnees, commande_scanner, self.verrou, self.maintenant)
        super().__init__(("127.0.0.1", port), Gestionnaire)

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        socketserver.TCPServer.server_bind(self)  # sans la résolution de nom de HTTPServer.server_bind
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]

    def server_close(self):
        self.visites.arreter()
        self.videos.arreter()
        super().server_close()


def creer_serveur(donnees, port, maintenant=None, fiches=None, scanner=None):
    """Crée le dossier de données (jamais celui des fiches), ouvre le port (OSError s'il est occupé), puis purge les
    travaux interrompus. `fiches` : dossier des fiches de correction, <données>/fiches par défaut. `scanner` : commande du
    scanner de boutique (texte ou liste d'arguments), scanner-boutique par défaut."""
    donnees = Path(donnees)
    donnees.mkdir(parents=True, exist_ok=True)
    srv = Serveur(donnees, port, maintenant, fiches, scanner)
    stockage.purger_travaux(donnees)
    return srv


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "shopify-consent"
    sys_version = ""

    def log_message(self, *args):  # rien sur la console : pas d'URL avec jeton, sortie déterministe
        pass

    # ----- réponses

    def _envoyer(self, statut, page, entetes=None, octets=None, type_="text/html; charset=utf-8"):
        octets = page.encode("utf-8") if octets is None else octets
        self.send_response(statut)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(octets)))
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                         "img-src data:; font-src data:; form-action 'self'"
                         + ("; media-src 'self'" if type_ == "video/mp4" else ""))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for cle, valeur in (entetes or {}).items():
            self.send_header(cle, valeur)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(octets)

    def _erreur(self, statut, titre, texte):
        self._envoyer(statut, pages.message(titre, texte, self.server.jeton))

    def _hote_autorise(self):
        port = self.server.server_address[1]
        hote = (self.headers.get("Host") or "").strip().lower()
        return hote in (f"127.0.0.1:{port}", f"localhost:{port}")

    @staticmethod
    def _decouper(chemin):
        """/rapport/<client>/<rapport>[/<action>[/<fichier>]] -> segments décodés, ou None."""
        if not chemin.startswith("/rapport/"):
            return None
        segments = chemin[len("/rapport/"):].split("/")
        if not 2 <= len(segments) <= 4:
            return None
        return [unquote(s) for s in segments]

    def _page_rapport(self, dossier):
        """Vue technique : le rapport V2.7 enrichi des annotations (si le rapport est lisible)."""
        entree = stockage.lire_rapport(dossier)
        echec = stockage.lire_echec(dossier)
        vue, illisible = visite.du_rapport(entree)
        if self._rien_a_annoter(entree, vue, illisible):
            return pages.rapport(entree, self.server.jeton, echec=echec)
        ann, raison = annotations.lire(dossier)
        etat = fiches.lire_dossier(self.server.dossier_fiches)  # relues à chaque affichage
        return pages.rapport(entree, self.server.jeton, ann, raison, exports.lister(dossier), etat,
                             self.server.maintenant().date(), echec, vue)

    @staticmethod
    def _rien_a_annoter(entree, vue, illisible):
        """Raison pour laquelle le rapport n'a rien à annoter ni à exporter, None s'il y a un thème ou une visite."""
        if entree.rapport is None:
            return "rien à annoter : rapport illisible"
        if entree.analyse is not None or vue is not None:
            return None
        return "rien à annoter : " + (Gestionnaire._visite_illisible(entree, illisible) if illisible
                                      else "ni thème ni visite")

    @staticmethod
    def _visite_illisible(entree, illisible):
        """La raison, avec le fichier en cause ; une visite d'avant la V3.1d du scanner n'avait qu'une page."""
        ancienne = "" if "pages_visitees" in entree.scan else ", visite à refaire : une seule page visitée"
        return f"visite illisible : {illisible} (fichier scan.json{ancienne})"

    def _version_client_refusee(self, entree, vue, illisible, dossier):
        """Raison pour laquelle la version client ne peut pas être produite : elle tairait une visite illisible."""
        if illisible:
            return self._visite_illisible(entree, illisible)
        if vue is not None and vue.scan["phases"]["avant_consentement"]["statut"] != "fait":
            return "visite à refaire (fichier scan.json) : les outils n'ont pas été relevés avant l'accord du visiteur"
        if vue is None and (raison := stockage.lire_echec(dossier)[1]):
            return raison
        return None

    def _fiche(self, ident):
        """GET /fiche/<id> : l'id doit être [a-z0-9-]+, le fichier est <dossier des fiches>/<id>.md, jamais ailleurs."""
        trouvee = fiches.trouver(self.server.dossier_fiches, ident)
        if trouvee is None:
            return self._erreur(404, "Page introuvable", "Cette fiche n'existe pas.")
        if isinstance(trouvee, fiches.Illisible):
            return self._erreur(404, "Fiche illisible", f"Fiche illisible : {trouvee.nom_fichier} : {trouvee.raison}")
        self._envoyer(200, pages.fiche(trouvee, self.server.jeton, self.server.maintenant().date()))

    # ----- GET

    def do_GET(self):
        if not self._hote_autorise():
            return self._erreur(400, "Requête refusée", "hôte non autorisé")
        chemin = urlsplit(self.path).path
        jeton = self.server.jeton
        if chemin == "/":
            return self._envoyer(200, pages.accueil(stockage.lister(self.server.donnees), jeton,
                                                    self.server.visites.occupee))
        if chemin == "/nouveau":
            return self._envoyer(200, pages.formulaire(jeton))
        if chemin == "/diagnostic":
            return self._diagnostic()
        if chemin == "/fiches":
            return self._envoyer(200, pages.liste_fiches(fiches.lire_dossier(self.server.dossier_fiches), jeton,
                                                         self.server.maintenant().date()))
        if chemin.startswith("/fiche/"):
            return self._fiche(unquote(chemin[len("/fiche/"):]))
        segments = self._decouper(chemin)
        if segments:
            dossier = stockage.trouver(self.server.donnees, segments[0], segments[1])
            if dossier is not None:
                if len(segments) == 2:
                    return self._envoyer(200, self._page_rapport(dossier))
                if segments[2] == "client" and len(segments) == 3:
                    return self._apercu(dossier)
                if segments[2] == "visite" and len(segments) == 3:
                    return self._page_visite(dossier)
                if segments[2] == "video" and len(segments) == 3:
                    return self._page_video(dossier)
                if segments[2] == "export" and len(segments) == 4:
                    octets = exports.lire(dossier, segments[3])
                    if octets is not None and segments[3].endswith(".mp4"):
                        return self._envoyer(200, "", octets=octets, type_="video/mp4")
                    if octets is not None:
                        return self._envoyer(200, "", octets=octets)
        self._erreur(404, "Page introuvable", "Cette page n'existe pas.")

    def _apercu(self, dossier):
        entree = stockage.lire_rapport(dossier)
        if entree.rapport is None:
            return self._envoyer(200, pages.rapport(entree, self.server.jeton))
        vue, illisible = visite.du_rapport(entree)
        if rien := self._rien_a_annoter(entree, vue, illisible):
            return self._erreur(409, "Rien à annoter", rien)
        if refus := self._version_client_refusee(entree, vue, illisible, dossier):
            return self._erreur(409, "Version client impossible", refus)
        ann, raison = annotations.lire(dossier)
        self._envoyer(200, client.document_client(entree, ann, avertissement=raison, vue=vue,
                                                  echec=stockage.lire_echec(dossier)[0]))

    def _page_video(self, dossier):
        v = self.server.videos.courante
        if v is None or v.dossier != dossier:
            return self._erreur(404, "Aucune vidéo", "Aucune vidéo de ce rapport n'a été lancée récemment.")
        self._envoyer(200, pages.video_du_rapport(v, dossier.parent.name, dossier.name, self.server.videos.dossier_voix,
                                                  self.server.jeton))

    def _diagnostic(self):
        """La visite en cours (la page se recharge seule), puis le rapport, ou la raison de l'échec s'il n'y en a pas."""
        v = self.server.visites.courante
        if v is None:
            return self._erreur(404, "Aucune visite", "Aucune visite n'a été lancée depuis l'ouverture de l'interface.")
        if v.en_cours:
            return self._envoyer(200, pages.diagnostic_en_cours(v, self.server.jeton))
        if v.a_un_resultat:
            return self._vers_rapport(v.dossier)
        self._envoyer(200, pages.diagnostic_sans_visite(v, self.server.jeton))

    def _vers_rapport(self, dossier):
        self._envoyer(303, "", {"Location": pages.url_rapport(dossier.parent.name, dossier.name, self.server.jeton)})

    def _vers_diagnostic(self):
        self._envoyer(303, "", {"Location": pages.url_diagnostic(self.server.jeton)})

    def _page_visite(self, dossier, statut=200, erreur=None, adresse=None):
        entree = stockage.lire_rapport(dossier)
        if entree.rapport is None:
            return self._envoyer(statut, pages.rapport(entree, self.server.jeton))
        self._envoyer(statut, pages.visite_du_rapport(entree, self.server.jeton, stockage.lire_echec(dossier), erreur,
                                                      adresse))

    # ----- POST

    def do_POST(self):
        if not self._hote_autorise():
            return self._erreur(400, "Requête refusée", "hôte non autorisé")
        url = urlsplit(self.path)
        segments = self._decouper(url.path)
        if url.path == "/analyser":
            limite, action = LIMITE_REQUETE, None
        elif segments and len(segments) == 3 and segments[2] in LIMITES:
            limite, action = LIMITES[segments[2]], segments[2]
        else:
            return self._erreur(404, "Page introuvable", "Cette page n'existe pas.")
        longueur = self.headers.get("Content-Length")
        if longueur is None:
            return self._erreur(411, "Requête refusée", "en-tête Content-Length requis")
        try:
            longueur = int(longueur)
            if longueur < 0:
                raise ValueError
        except ValueError:
            return self._erreur(400, "Requête refusée", "Content-Length invalide")
        if longueur > limite:
            return self._erreur(413, "Requête trop grosse", f"requête trop grosse : {limite // (1024 * 1024)} Mo au plus"
                                + (" (fichier zip compressé)" if action is None else ""))
        corps = self.rfile.read(longueur)  # lu en entier avant de répondre
        jeton = (parse_qs(url.query).get("jeton") or [""])[0]
        if not secrets.compare_digest(jeton.encode("utf-8"), self.server.jeton.encode("utf-8")):
            return self._erreur(403, "Accès refusé", "jeton absent ou incorrect")
        if len(corps) < longueur:
            return self._erreur(400, "Requête refusée", "corps de requête incomplet")
        if action is None:
            return self._analyser(corps)
        dossier = stockage.trouver(self.server.donnees, segments[0], segments[1])
        if dossier is None:
            return self._erreur(404, "Page introuvable", "Ce rapport n'existe pas.")
        if action in ACTIONS_ANNOTATION:
            return self._annotation(dossier, action, corps)
        self._ajouter_visite(dossier, action, corps)

    def _analyser(self, corps):
        """Nouveau diagnostic : le thème s'il est donné, puis la visite (lancée d'ici, ou importée)."""
        srv = self.server
        try:
            champs, recus = formulaire.decoder(
                corps, self.headers.get("Content-Type", ""),
                ("client", "boutique", "chemin", "adresse", "confirmer"), ("zip", "visite"))
        except formulaire.FormulaireInvalide as e:
            return self._erreur(400, "Requête refusée", str(e))
        _, scan = recus.get("visite", (None, None))
        reservee = False
        try:
            adresse = self._adresse(champs["adresse"]) if champs["adresse"].strip() else ""
            if adresse and scan is not None:
                raise Refus("lancez la visite d'ici (champ « adresse ») ou importez-en une (champ « visite »), pas les deux")
            nom_client, boutique, _, _ = stockage.identite(champs["client"], champs["boutique"])
            if adresse:
                reservee = srv.visites.reserver()
                if not reservee:
                    return self._erreur(409, "Visite déjà en cours", VISITE_EN_COURS)
            dossier = None
            if not adresse or champs["chemin"].strip() or "zip" in recus:
                dossier = stockage.analyser_et_stocker(srv.donnees, srv.verrou, srv.maintenant, nom_client, boutique,
                                                       champs["chemin"], recus.get("zip"), scan, bool(champs["confirmer"]))
            if adresse:
                reservee = False  # la place est rendue par la visite elle-même
                srv.visites.demarrer(scanner.Visite(nom_client, boutique, adresse, srv.maintenant(), dossier))
                return self._vers_diagnostic()
        except Refus as e:
            return self._envoyer(400, pages.formulaire(srv.jeton, str(e), champs))
        except Exception as e:  # une analyse ne doit jamais faire tomber le serveur
            return self._erreur(500, "Erreur interne", f"{type(e).__name__} : {e}")
        finally:
            if reservee:
                srv.visites.liberer()
        self._vers_rapport(dossier)

    @staticmethod
    def _adresse(texte):
        adresse = visite.completer_adresse(texte)
        if not visite.adresse_valide(adresse):
            raise Refus("champ « adresse » : adresse de boutique invalide (exemple : https://maboutique.fr)")
        return adresse

    def _ajouter_visite(self, dossier, action, corps):
        """Lance ou importe une visite pour un rapport qui n'en a pas encore."""
        srv = self.server
        if not srv.visites.reserver():  # l'import aussi : la visite en cours écrit peut-être dans ce rapport
            return self._erreur(409, "Visite déjà en cours", VISITE_EN_COURS)
        reservee, saisie = True, None
        try:
            entree = stockage.lire_rapport(dossier)
            if entree.rapport is None:
                return self._erreur(409, "Rapport illisible", f"illisible : {entree.raison}")
            if entree.dynamique is not None:
                return self._erreur(409, "Visite déjà présente", stockage.DEJA_UNE_VISITE)
            if action == "visiter":
                champs = parse_qs(corps.decode("utf-8"), keep_blank_values=True)
                saisie = (champs.get("adresse") or [""])[0]
                r = entree.rapport
                v = scanner.Visite(r["client"], r["boutique"], self._adresse(saisie), srv.maintenant(), dossier)
                reservee = False
                srv.visites.demarrer(v)
                return self._vers_diagnostic()
            champs, recus = formulaire.decoder(corps, self.headers.get("Content-Type", ""), ("confirmer",), ("visite",))
            with srv.verrou:
                stockage.importer_visite(dossier, recus.get("visite", ("", b""))[1], bool(champs["confirmer"]))
        except Refus as e:
            return self._page_visite(dossier, 400, str(e), saisie)
        except (formulaire.FormulaireInvalide, UnicodeDecodeError) as e:
            return self._erreur(400, "Requête refusée", f"formulaire illisible : {e}")
        except OSError as e:
            return self._erreur(500, "Écriture impossible", f"écriture impossible ({e.strerror or e})")
        except Exception as e:  # jamais de plantage du serveur
            return self._erreur(500, "Erreur interne", f"{type(e).__name__} : {e}")
        finally:
            if reservee:
                srv.visites.liberer()
        self._vers_rapport(dossier)

    def _annotation(self, dossier, action, corps):
        entree = stockage.lire_rapport(dossier)
        if entree.rapport is None:
            return self._erreur(409, "Rapport illisible", f"illisible : {entree.raison}")
        vue, illisible = visite.du_rapport(entree)
        if rien := self._rien_a_annoter(entree, vue, illisible):
            return self._erreur(409, "Rien à annoter", rien)
        if action in ACTIONS_CLIENT and (refus := self._version_client_refusee(entree, vue, illisible, dossier)):
            return self._erreur(409, "Version client impossible", refus)
        try:
            champs = {k: v[0] for k, v in parse_qs(corps.decode("utf-8"), keep_blank_values=True).items()}
        except UnicodeDecodeError:
            return self._erreur(400, "Requête refusée", "formulaire illisible : UTF-8 attendu")
        try:
            with self.server.verrou:  # lecture, modification et écriture d'un seul tenant
                ann, raison = annotations.lire(dossier)
                if raison:
                    return self._erreur(409, "Annotations illisibles", f"annotations illisibles : {raison}")
                if action == "video":
                    contenu = video.donnees(entree, ann, vue, stockage.lire_echec(dossier)[0])
                elif action == "exporter":
                    document = client.document_client(entree, ann, navigation=False, vue=vue,
                                                      echec=stockage.lire_echec(dossier)[0])
                    exports.exporter(dossier, document, self.server.maintenant(), threading.Lock())
                else:
                    if action == "annoter":
                        nouveau = annotations.annoter(ann, entree.analyse, champs, vue)
                    elif action == "ajouter":
                        connues = {f.id for f in fiches.lire_dossier(self.server.dossier_fiches).fiches}
                        nouveau = annotations.ajouter(ann, champs, connues)
                    else:
                        nouveau = annotations.supprimer(ann, champs)
                    annotations.ecrire(dossier, nouveau)
        except Refus as e:
            return self._erreur(400, "Valeur refusée", str(e))
        except OSError as e:
            return self._erreur(500, "Écriture impossible", f"écriture impossible ({e.strerror or e})")
        except Exception as e:  # jamais de plantage du serveur
            return self._erreur(500, "Erreur interne", f"{type(e).__name__} : {e}")
        if action == "video":
            if not self.server.videos.demarrer(dossier, contenu):
                return self._erreur(409, "Vidéo déjà en cours", VIDEO_EN_COURS)
            return self._envoyer(303, "", {"Location": pages.url_video(dossier.parent.name, dossier.name, self.server.jeton)})
        self._vers_rapport(dossier)
