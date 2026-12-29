"""Interface web locale de shopify-consent : lancer un diagnostic (thème, visite de la boutique), stocker les rapports,
les relire.

Lancement : python -m shopify_consent.web [--donnees <dossier>] [--fiches <dossier>] [--scanner <commande>] [--port <n>]
            [--sans-navigateur]
"""
import argparse
import os
import sys
import tomllib
import webbrowser
from pathlib import Path

from .scanner import COMMANDE
from .serveur import creer_serveur

PORT_DEFAUT = 8765
MESSAGE_OUTIL = "erreur : le dossier de données ne doit pas être dans le dossier de l'outil"
MESSAGE_FICHES = "erreur : le dossier des fiches ne doit pas être dans le dossier de l'outil"


def dossier_defaut():
    return Path.home() / "Documents" / "diagnostics-rgpd"


def _est_l_outil(dossier):
    """Vrai si `dossier` contient le pyproject.toml de shopify-consent."""
    try:
        data = tomllib.loads((dossier / "pyproject.toml").read_text(encoding="utf-8"))
        return str(data.get("project", {}).get("name", "")).lower().replace("_", "-") == "shopify-consent"
    except (OSError, ValueError):
        return False


def dans_l_outil(donnees):
    """Le dossier de données est-il dans le dossier de l'outil ? (dépôt cloné, ou paquet installé par pip)"""
    donnees = Path(os.path.abspath(donnees)).resolve()
    paquet = Path(__file__).resolve().parent.parent  # .../shopify_consent
    if donnees.is_relative_to(paquet):
        return True
    for dossier in (paquet, *paquet.parents):  # dépôt de l'outil, quand on le lance depuis ses sources
        if _est_l_outil(dossier) and donnees.is_relative_to(dossier):
            return True
    return any(_est_l_outil(d) for d in (donnees, *donnees.parents))  # un clone de l'outil, même sans l'avoir importé


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="python -m shopify_consent.web",
        description="Interface web locale : lancer une analyse, stocker et relire les rapports.")
    ap.add_argument("--donnees", metavar="DOSSIER",
                    help="dossier des rapports (défaut : <dossier personnel>/Documents/diagnostics-rgpd, "
                         "créé s'il n'existe pas)")
    ap.add_argument("--fiches", metavar="DOSSIER",
                    help="dossier des fiches de correction (défaut : <dossier de données>/fiches, jamais créé) ; "
                         "comme les données, il doit rester hors du dossier de l'outil")
    ap.add_argument("--scanner", metavar="COMMANDE", default=COMMANDE,
                    help="commande qui lance le scanner de boutique, installé à part (défaut : %(default)s)")
    ap.add_argument("--port", type=int, default=PORT_DEFAUT, help="port local (défaut : %(default)s ; 0 : au hasard)")
    ap.add_argument("--sans-navigateur", action="store_true", help="n'ouvre pas le navigateur")
    args = ap.parse_args(argv)

    donnees = Path(args.donnees) if args.donnees else dossier_defaut()
    if dans_l_outil(donnees):
        print(MESSAGE_OUTIL, file=sys.stderr)
        return 2
    if args.fiches and dans_l_outil(Path(args.fiches)):
        print(MESSAGE_FICHES, file=sys.stderr)
        return 2
    if not 0 <= args.port <= 65535:
        print(f"erreur : port invalide : {args.port} (0 à 65535)", file=sys.stderr)
        return 2
    try:
        donnees.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"erreur : dossier de données inutilisable : {donnees} ({e.strerror or e})", file=sys.stderr)
        return 2
    try:
        srv = creer_serveur(donnees, args.port, fiches=args.fiches, scanner=args.scanner)
    except OSError as e:
        print(f"erreur : le port {args.port} est indisponible ({e.strerror or e}) ; "
              f"choisissez-en un autre avec --port <n>", file=sys.stderr)
        return 2

    url = f"http://127.0.0.1:{srv.server_address[1]}/?jeton={srv.jeton}"
    print(f"Interface : {url}", flush=True)
    try:
        if not args.sans_navigateur:
            try:
                webbrowser.open(url)
            except Exception:  # pas de navigateur : l'URL est affichée
                pass
        srv.serve_forever()
    except KeyboardInterrupt:
        print("interface arrêtée", flush=True)
    finally:
        srv.server_close()
    return 0
