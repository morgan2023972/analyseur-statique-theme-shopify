"""Exécute les scénarios cachés (dépôt privé séparé) contre l'analyseur.

Usage :
  python scripts/scenarios.py <chemin_du_depot>
  python scripts/scenarios.py --cloner <url> <destination>

Le dépôt contient scenarios/<nom>/theme/ et scenarios/<nom>/attendu.json :
  {"code_sortie": 0|1|2, "trouvailles": [{"fichier": ..., "traceur": ..., "statut": ...}]}
Pour chaque scénario, lance `python -m shopify_consent <theme> --json` et compare le code de sortie et les
trouvailles (multi-ensemble de (fichier, traceur, statut)). Rien du contenu d'un scénario n'est jamais affiché :
seulement « <nom> OK » ou « <nom> ÉCHEC ».

Codes : 0 tous conformes ; 1 au moins un ÉCHEC ; 2 exécution impossible ou incomplète (le 2 prime sur le 1) :
dépôt inaccessible, secret absent, aucun scénario, attendu.json manquant ou invalide.
"""
import base64
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

STATUTS = ("conditionne", "non_conditionne")
CLES_ATTENDU = {"code_sortie", "trouvailles"}
CLES_TROUVAILLE = {"fichier", "traceur", "statut"}


class AttenduInvalide(Exception):
    pass


def _charger_attendu(chemin):
    """Retourne (code, Counter) ou lève AttenduInvalide. Aucun détail du contenu n'est conservé dans l'erreur."""
    try:
        data = json.loads(chemin.read_bytes().decode("utf-8"))
    except (OSError, ValueError):  # UnicodeDecodeError et JSONDecodeError héritent de ValueError
        raise AttenduInvalide()
    if not isinstance(data, dict) or set(data) != CLES_ATTENDU:
        raise AttenduInvalide()
    code = data["code_sortie"]
    if isinstance(code, bool) or code not in (0, 1, 2):
        raise AttenduInvalide()
    liste = data["trouvailles"]
    if not isinstance(liste, list):
        raise AttenduInvalide()
    trouvailles = Counter()
    for t in liste:
        if not isinstance(t, dict) or set(t) != CLES_TROUVAILLE:
            raise AttenduInvalide()
        if not all(isinstance(t[k], str) for k in CLES_TROUVAILLE) or t["statut"] not in STATUTS:
            raise AttenduInvalide()
        trouvailles[(t["fichier"], t["traceur"], t["statut"])] += 1
    return code, trouvailles


def _obtenu(theme):
    """Lance l'analyseur ; retourne (code, Counter) ou None si la sortie est inexploitable."""
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run([sys.executable, "-m", "shopify_consent", str(theme), "--json"],
                              capture_output=True, env=env)
        data = json.loads(proc.stdout.decode("utf-8"))
        code = data["code_sortie"]
        trouvailles = Counter((t["fichier"], t["traceur"], t["statut"]) for t in data["trouvailles"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if code != proc.returncode:
        return None
    return code, trouvailles


def executer(racine):
    racine = Path(racine)
    if not racine.is_dir():
        print("dépôt de scénarios inaccessible", file=sys.stderr)
        return 2
    dossier = racine / "scenarios"
    noms = sorted(d.name for d in dossier.iterdir() if d.is_dir() and not d.name.startswith(".")) \
        if dossier.is_dir() else []
    if not noms:
        print("aucun scénario", file=sys.stderr)
        return 2
    echec = erreur = False
    for nom in noms:
        fichier = dossier / nom / "attendu.json"
        if not fichier.is_file():
            print(f"{nom} : attendu.json manquant", file=sys.stderr)
            erreur = True
            continue
        try:
            attendu = _charger_attendu(fichier)
        except AttenduInvalide:
            print(f"{nom} : attendu.json invalide", file=sys.stderr)
            erreur = True
            continue
        if _obtenu(dossier / nom / "theme") == attendu:
            print(f"{nom} OK")
        else:
            print(f"{nom} ÉCHEC")
            echec = True
    if erreur:
        return 2
    return 1 if echec else 0


def cloner(url, destination):
    token = os.environ.get("SCENARIOS_TOKEN", "")
    if not token:
        print("secret SCENARIOS_TOKEN absent", file=sys.stderr)
        return 2
    basic = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"  # jamais d'invite interactive
    # le jeton passe par l'environnement, jamais par la ligne de commande
    env["GIT_CONFIG_COUNT"] = "1"
    env["GIT_CONFIG_KEY_0"] = "http.extraHeader"
    env["GIT_CONFIG_VALUE_0"] = f"Authorization: Basic {basic}"
    try:
        proc = subprocess.run(["git", "clone", "--depth", "1", "--quiet", url, str(destination)],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError:
        print("dépôt de scénarios inaccessible (git introuvable)", file=sys.stderr)
        return 2
    if proc.returncode != 0:  # la sortie de git n'est jamais affichée
        print("dépôt de scénarios inaccessible", file=sys.stderr)
        return 2
    return 0


def main(argv):
    if len(argv) == 3 and argv[0] == "--cloner":
        return cloner(argv[1], argv[2])
    if len(argv) == 1 and not argv[0].startswith("--"):
        return executer(argv[0])
    print("usage : scenarios.py <chemin_du_depot> | --cloner <url> <destination>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stderr.reconfigure(encoding="utf-8", newline="\n")
    sys.exit(main(sys.argv[1:]))
