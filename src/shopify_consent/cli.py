import argparse
import json
import sys
from pathlib import Path

from .detect import analyze
from .liquid import LiquidSyntaxError, check_blocks
from .model import CONDITIONNE, NON_CONDITIONNE, Unanalyzed
from .theme import ThemeError, collect, rel

LABEL = {CONDITIONNE: "conditionné", NON_CONDITIONNE: "non conditionné"}


def run(root):
    files = collect(root)
    findings, unanalyzed = [], []
    for path in files:
        name = rel(root, path)
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as e:
            unanalyzed.append(Unanalyzed(name, f"encodage invalide (UTF-8 attendu) : {e.reason} à l'octet {e.start}"))
            continue
        except OSError as e:
            unanalyzed.append(Unanalyzed(name, f"lecture impossible : {e.strerror or e}"))
            continue
        try:
            check_blocks(text)
        except LiquidSyntaxError as e:
            unanalyzed.append(Unanalyzed(name, f"Liquid invalide : {e}"))
            continue
        findings.extend(analyze(text, name))
    return findings, unanalyzed


def exit_code(findings, unanalyzed):
    if unanalyzed:
        return 2
    return 1 if any(f.statut == NON_CONDITIONNE for f in findings) else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shopify_consent",
                                 description="Signale les scripts tiers chargés sans condition de consentement.")
    ap.add_argument("theme", help="dossier racine du thème Shopify")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    args = ap.parse_args(argv)
    root = Path(args.theme)

    try:
        findings, unanalyzed = run(root)
    except ThemeError as e:
        if args.json:
            print(json.dumps({"trouvailles": [], "non_analyses": [], "erreur": str(e), "code_sortie": 2},
                             ensure_ascii=False, indent=2))
        else:
            print(f"erreur : {e}", file=sys.stderr)
        return 2

    code = exit_code(findings, unanalyzed)
    if args.json:
        print(json.dumps({
            "trouvailles": [f.__dict__ for f in findings],
            "non_analyses": [{"fichier": u.fichier, "raison": u.raison} for u in unanalyzed],
            "code_sortie": code,
        }, ensure_ascii=False, indent=2))
        return code

    for f in findings:
        print(f"{f.fichier}:{f.ligne}  {f.traceur}  {f.url_ou_signature}  [{LABEL[f.statut]}]")
    if unanalyzed:
        print("\nNon analysés :")
        for u in unanalyzed:
            print(f"  {u.fichier} : non analysé : {u.raison}")
    if not findings and not unanalyzed:
        print("aucun script tiers détecté")
    problems = sum(f.statut == NON_CONDITIONNE for f in findings)
    print(f"\n{len(findings)} script(s) tiers, {problems} non conditionné(s), {len(unanalyzed)} fichier(s) non analysé(s)")
    return code
