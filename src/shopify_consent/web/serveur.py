"""Serveur HTTP local : 127.0.0.1 seulement, contrôle de l'hôte (DNS rebinding), jeton pour toute écriture."""
import os
import secrets
import socket
import socketserver
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from . import formulaire, pages, stockage
from .archive import Refus

LIMITE_REQUETE = 50 * 1024 * 1024  # plafond du corps d'une requête (le zip compressé)


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # sous Windows, SO_REUSEADDR laisserait prendre un port déjà occupé
    allow_reuse_port = False

    def __init__(self, donnees, port, maintenant=None):
        self.donnees = Path(donnees)
        self.jeton = secrets.token_urlsafe(32)
        self.maintenant = maintenant or datetime.now
        self.verrou = threading.Lock()
        super().__init__(("127.0.0.1", port), Gestionnaire)

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        socketserver.TCPServer.server_bind(self)  # sans la résolution de nom de HTTPServer.server_bind
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


def creer_serveur(donnees, port, maintenant=None):
    """Crée le dossier de données, ouvre le port (OSError s'il est occupé), puis purge les travaux interrompus."""
    donnees = Path(donnees)
    donnees.mkdir(parents=True, exist_ok=True)
    srv = Serveur(donnees, port, maintenant)
    stockage.purger_travaux(donnees)
    return srv


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "shopify-consent"
    sys_version = ""

    def log_message(self, *args):  # rien sur la console : pas d'URL avec jeton, sortie déterministe
        pass

    # ----- réponses

    def _envoyer(self, statut, page, entetes=None):
        octets = page.encode("utf-8")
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
        if chemin.startswith("/rapport/"):
            segments = chemin[len("/rapport/"):].split("/")
            if len(segments) == 2:
                dossier = stockage.trouver(self.server.donnees, unquote(segments[0]), unquote(segments[1]))
                if dossier is not None:
                    return self._envoyer(200, pages.rapport(stockage.lire_rapport(dossier), jeton))
        self._erreur(404, "Page introuvable", "Cette page n'existe pas.")

    # ----- POST

    def do_POST(self):
        if not self._hote_autorise():
            return self._erreur(400, "Requête refusée", "hôte non autorisé")
        url = urlsplit(self.path)
        if url.path != "/analyser":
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
        if longueur > LIMITE_REQUETE:
            return self._erreur(413, "Requête trop grosse", "requête trop grosse : 50 Mo au plus (fichier zip compressé)")
        corps = self.rfile.read(longueur)  # lu en entier avant de répondre
        jeton = (parse_qs(url.query).get("jeton") or [""])[0]
        if not secrets.compare_digest(jeton.encode("utf-8"), self.server.jeton.encode("utf-8")):
            return self._erreur(403, "Accès refusé", "jeton absent ou incorrect")
        if len(corps) < longueur:
            return self._erreur(400, "Requête refusée", "corps de requête incomplet")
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
