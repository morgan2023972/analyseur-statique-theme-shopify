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

from . import annotations, client, exports, fiches, formulaire, pages, stockage
from .archive import Refus

LIMITE_REQUETE = 50 * 1024 * 1024  # plafond du corps d'une requête d'analyse (le zip compressé)
LIMITE_FORMULAIRE = 1024 * 1024  # plafond du corps d'un formulaire d'annotation
RIEN_A_ANNOTER = "rien à annoter avant la V4 : ce rapport n'a pas de source statique (thème)"
ACTIONS = ("annoter", "ajouter", "supprimer", "exporter")


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # sous Windows, SO_REUSEADDR laisserait prendre un port déjà occupé
    allow_reuse_port = False

    def __init__(self, donnees, port, maintenant=None, dossier_fiches=None):
        self.donnees = Path(donnees)
        self.dossier_fiches = Path(dossier_fiches) if dossier_fiches else self.donnees / fiches.DOSSIER
        self.jeton = secrets.token_urlsafe(32)
        self.maintenant = maintenant or datetime.now
        self.verrou = threading.Lock()
        super().__init__(("127.0.0.1", port), Gestionnaire)

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        socketserver.TCPServer.server_bind(self)  # sans la résolution de nom de HTTPServer.server_bind
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


def creer_serveur(donnees, port, maintenant=None, fiches=None):
    """Crée le dossier de données (jamais celui des fiches), ouvre le port (OSError s'il est occupé), puis purge les
    travaux interrompus. `fiches` : dossier des fiches de correction, <données>/fiches par défaut."""
    donnees = Path(donnees)
    donnees.mkdir(parents=True, exist_ok=True)
    srv = Serveur(donnees, port, maintenant, fiches)
    stockage.purger_travaux(donnees)
    return srv


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "shopify-consent"
    sys_version = ""

    def log_message(self, *args):  # rien sur la console : pas d'URL avec jeton, sortie déterministe
        pass

    # ----- réponses

    def _envoyer(self, statut, page, entetes=None, octets=None):
        octets = page.encode("utf-8") if octets is None else octets
        self.send_response(statut)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(octets)))
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")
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
        if entree.rapport is None or entree.analyse is None:  # illisible, ou sans source statique : rien à annoter
            return pages.rapport(entree, self.server.jeton)
        ann, raison = annotations.lire(dossier)
        etat = fiches.lire_dossier(self.server.dossier_fiches)  # relues à chaque affichage
        return pages.rapport(entree, self.server.jeton, ann, raison, exports.lister(dossier), etat,
                             self.server.maintenant().date())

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
            return self._envoyer(200, pages.accueil(stockage.lister(self.server.donnees), jeton))
        if chemin == "/nouveau":
            return self._envoyer(200, pages.formulaire(jeton))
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
                if segments[2] == "export" and len(segments) == 4:
                    octets = exports.lire(dossier, segments[3])
                    if octets is not None:
                        return self._envoyer(200, "", octets=octets)
        self._erreur(404, "Page introuvable", "Cette page n'existe pas.")

    def _apercu(self, dossier):
        entree = stockage.lire_rapport(dossier)
        if entree.rapport is None:
            return self._envoyer(200, pages.rapport(entree, self.server.jeton))
        if entree.analyse is None:
            return self._erreur(409, "Rien à annoter", RIEN_A_ANNOTER)
        ann, raison = annotations.lire(dossier)
        self._envoyer(200, client.document_client(entree, ann, avertissement=raison))

    # ----- POST

    def do_POST(self):
        if not self._hote_autorise():
            return self._erreur(400, "Requête refusée", "hôte non autorisé")
        url = urlsplit(self.path)
        segments = self._decouper(url.path)
        if url.path == "/analyser":
            limite, action = LIMITE_REQUETE, None
        elif segments and len(segments) == 3 and segments[2] in ACTIONS:
            limite, action = LIMITE_FORMULAIRE, segments[2]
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
        self._annotation(dossier, action, corps)

    def _analyser(self, corps):
        try:
            champs, fichier_zip = formulaire.decoder(corps, self.headers.get("Content-Type", ""))
        except formulaire.FormulaireInvalide as e:
            return self._erreur(400, "Requête refusée", str(e))
        try:
            client_dir, nom = stockage.analyser_et_stocker(
                self.server.donnees, self.server.verrou, self.server.maintenant,
                champs["client"], champs["boutique"], champs["chemin"], fichier_zip)
        except Refus as e:
            return self._envoyer(400, pages.formulaire(self.server.jeton, str(e), champs))
        except Exception as e:  # une analyse ne doit jamais faire tomber le serveur
            return self._erreur(500, "Erreur interne", f"{type(e).__name__} : {e}")
        self._envoyer(303, "", {"Location": pages.url_rapport(client_dir, nom, self.server.jeton)})

    def _annotation(self, dossier, action, corps):
        entree = stockage.lire_rapport(dossier)
        if entree.rapport is None:
            return self._erreur(409, "Rapport illisible", f"illisible : {entree.raison}")
        if entree.analyse is None:
            return self._erreur(409, "Rien à annoter", RIEN_A_ANNOTER)
        try:
            champs = {k: v[0] for k, v in parse_qs(corps.decode("utf-8"), keep_blank_values=True).items()}
        except UnicodeDecodeError:
            return self._erreur(400, "Requête refusée", "formulaire illisible : UTF-8 attendu")
        try:
            with self.server.verrou:  # lecture, modification et écriture d'un seul tenant
                ann, raison = annotations.lire(dossier)
                if raison:
                    return self._erreur(409, "Annotations illisibles", f"annotations illisibles : {raison}")
                if action == "exporter":
                    document = client.document_client(entree, ann, navigation=False)
                    exports.exporter(dossier, document, self.server.maintenant(), threading.Lock())
                else:
                    if action == "annoter":
                        nouveau = annotations.annoter(ann, entree.analyse, champs)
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
        self._envoyer(303, "", {"Location": pages.url_rapport(dossier.parent.name, dossier.name, self.server.jeton)})
