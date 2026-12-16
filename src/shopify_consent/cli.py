import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from .detect import analyze
from .liquid import LiquidSyntaxError, check_blocks
from .model import APP_CMP, BIBLIOTHEQUE, CMP_AUTO, CMPS, CONDITIONNE, HORS_CODE_1, NON_CONDITIONNE, Unanalyzed
from .settings import apps_actives, apps_cmp
from .theme import ThemeError, collect, rel

LABEL = {CONDITIONNE: "conditionné", NON_CONDITIONNE: "non conditionné"}


def run(root):
    files = collect(root)
    findings, unanalyzed = [], []
    apps, erreur = apps_actives(root)
    if erreur is not None:
        unanalyzed.append(erreur)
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
    if apps_cmp(apps):  # une app de bannière cookies active vaut consentement, à vérifier
        findings = [replace(f, statut=CONDITIONNE, condition=APP_CMP)
                    if f.statut == NON_CONDITIONNE and f.traceur not in HORS_CODE_1 else f for f in findings]
    return findings, unanalyzed, apps


def compte(f):
    """Une trouvaille non conditionnée compte pour le code 1, sauf une bibliothèque sur CDN public ou un script de CMP."""
    return f.statut == NON_CONDITIONNE and f.traceur not in HORS_CODE_1


def exit_code(findings, unanalyzed):
    if unanalyzed:
        return 2
    return 1 if any(compte(f) for f in findings) else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shopify_consent",
                                 description="Signale les scripts tiers chargés sans condition de consentement.")
    ap.add_argument("theme", help="dossier racine du thème Shopify")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    args = ap.parse_args(argv)
    root = Path(args.theme)

    try:
        findings, unanalyzed, apps = run(root)
    except ThemeError as e:
        if args.json:
            print(json.dumps({"trouvailles": [], "non_analyses": [], "apps_actives": [], "erreur": str(e),
                              "code_sortie": 2},
                             ensure_ascii=False, indent=2))
        else:
            print(f"erreur : {e}", file=sys.stderr)
        return 2

    code = exit_code(findings, unanalyzed)
    if args.json:
        print(json.dumps({
            "trouvailles": [f.as_json() for f in findings],
            "non_analyses": [{"fichier": u.fichier, "raison": u.raison} for u in unanalyzed],
            "apps_actives": apps,
            "code_sortie": code,
        }, ensure_ascii=False, indent=2))
        return code

    cmp_ = ", ".join(apps_cmp(apps))
    for f in findings:
        if f.condition == CMP_AUTO:
            label = "conditionné par blocage auto Cookiebot (à vérifier)"
        elif f.condition == APP_CMP:
            label = f"conditionné par app CMP {cmp_} (à vérifier)"
        else:
            label = LABEL[f.statut]
        print(f"{f.fichier}:{f.ligne}  {f.traceur}  {f.url_ou_signature}  [{label}]")
    if apps:
        print(f"\napps actives (non analysées) : {', '.join(apps)}")
    if unanalyzed:
        print("\nNon analysés :")
        for u in unanalyzed:
            print(f"  {u.fichier} : non analysé : {u.raison}")
    if not findings and not unanalyzed:
        print("aucun script tiers détecté")
    problems = sum(f.statut == NON_CONDITIONNE for f in findings)
    libs = sum(f.statut == NON_CONDITIONNE and f.traceur == BIBLIOTHEQUE for f in findings)
    cmps = sum(f.statut == NON_CONDITIONNE and f.traceur in CMPS for f in findings)
    morceaux = ([f"{libs} bibliothèque(s) CDN"] if libs else []) + ([f"{cmps} script(s) de CMP"] if cmps else [])
    dont = f" (dont {' et '.join(morceaux)}, hors code 1)" if morceaux else ""
    print(f"\n{len(findings)} script(s) tiers, {problems} non conditionné(s){dont}, "
          f"{len(unanalyzed)} fichier(s) non analysé(s)")
    return code
