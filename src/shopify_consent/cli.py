import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from .detect import analyze, analyze_asset
from .liquid import LiquidSyntaxError, check_blocks
from .model import (APP_CMP, BIBLIOTHEQUE, CHARGEMENT_DIFFERE_A_VERIFIER, CLIC_POUR_LIRE, CLIC_POUR_LIRE_A_VERIFIER, CMP_AUTO,
                    CMPS, CONDITIONNE, HORS_CODE_1, NON_CONDITIONNE, Unanalyzed)
from .settings import apps_actives, apps_blocs, apps_cmp
from .theme import ThemeError, collect, collect_assets, is_liquid_asset, rel

LABEL = {CONDITIONNE: "conditionné", NON_CONDITIONNE: "non conditionné"}
LABEL_CONDITION = {
    CLIC_POUR_LIRE: "conditionné (clic pour lire)",
    CLIC_POUR_LIRE_A_VERIFIER: "conditionné (clic pour lire, à vérifier)",
    CHARGEMENT_DIFFERE_A_VERIFIER: "conditionné (chargement différé, à vérifier)",
}


def run(root):
    """Retourne (trouvailles, non analysés, apps actives, apps en bloc)."""
    files = collect(root)
    assets = set(collect_assets(root))
    files = sorted(files + list(assets), key=lambda p: rel(root, p))  # .liquid et assets, par chemin relatif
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
        est_asset = path in assets
        if not est_asset or is_liquid_asset(path):  # un .js simple n'est pas du Liquid
            try:
                check_blocks(text)
            except LiquidSyntaxError as e:
                unanalyzed.append(Unanalyzed(name, f"Liquid invalide : {e}"))
                continue
        findings.extend(analyze_asset(text, name, is_liquid_asset(path)) if est_asset else analyze(text, name))
    blocs, erreurs_json = apps_blocs(root, erreur is None)
    unanalyzed.extend(erreurs_json)
    if apps_cmp(apps):  # une app de bannière cookies active vaut consentement, à vérifier
        findings = [replace(f, statut=CONDITIONNE, condition=APP_CMP)
                    if f.statut == NON_CONDITIONNE and f.traceur not in HORS_CODE_1 and not f.noscript else f
                    for f in findings]
    findings.sort(key=lambda f: (f.fichier, f.ligne, f.url_ou_signature))
    return findings, unanalyzed, apps, blocs


def compte(f):
    """Une trouvaille non conditionnée compte pour le code 1, sauf une bibliothèque sur CDN public ou un script de CMP."""
    return f.statut == NON_CONDITIONNE and f.traceur not in HORS_CODE_1


def exit_code(findings, unanalyzed):
    if unanalyzed:
        return 2
    return 1 if any(compte(f) for f in findings) else 0


def resultat(root):
    """Dictionnaire de la sortie --json (code 2 avec la clé « erreur » quand l'analyse est impossible)."""
    try:
        findings, unanalyzed, apps, blocs = run(root)
    except ThemeError as e:
        return {"trouvailles": [], "non_analyses": [], "apps_actives": [], "apps_blocs": [],
                "erreur": str(e), "code_sortie": 2}
    return {
        "trouvailles": [f.as_json() for f in findings],
        "non_analyses": [{"fichier": u.fichier, "raison": u.raison} for u in unanalyzed],
        "apps_actives": apps,
        "apps_blocs": blocs,
        "code_sortie": exit_code(findings, unanalyzed),
    }


def texte_json(d):
    return json.dumps(d, ensure_ascii=False, indent=2)


def compte_json(t):
    """Même règle que compte(), sur une trouvaille du dictionnaire JSON."""
    return t["statut"] == NON_CONDITIONNE and t["traceur"] not in HORS_CODE_1


def libelle(t, cmp_):
    """Libellé de statut d'une trouvaille du dictionnaire JSON ; cmp_ : handles des apps CMP actives, séparés par « , »."""
    if t.get("condition") == CMP_AUTO:
        return "conditionné par blocage auto Cookiebot (à vérifier)"
    if t.get("condition") == APP_CMP:
        return f"conditionné par app CMP {cmp_} (à vérifier)"
    if t.get("condition") in LABEL_CONDITION:
        return LABEL_CONDITION[t["condition"]]
    return LABEL[t["statut"]]


def ligne_resume(d):
    trouvailles = d["trouvailles"]
    problems = sum(t["statut"] == NON_CONDITIONNE for t in trouvailles)
    libs = sum(t["statut"] == NON_CONDITIONNE and t["traceur"] == BIBLIOTHEQUE for t in trouvailles)
    cmps = sum(t["statut"] == NON_CONDITIONNE and t["traceur"] in CMPS for t in trouvailles)
    morceaux = ([f"{libs} bibliothèque(s) CDN"] if libs else []) + ([f"{cmps} script(s) de CMP"] if cmps else [])
    dont = f" (dont {' et '.join(morceaux)}, hors code 1)" if morceaux else ""
    return (f"{len(trouvailles)} script(s) tiers, {problems} non conditionné(s){dont}, "
            f"{len(d['non_analyses'])} fichier(s) non analysé(s)")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shopify_consent",
                                 description="Signale les scripts tiers chargés sans condition de consentement.")
    ap.add_argument("theme", help="dossier racine du thème Shopify")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    args = ap.parse_args(argv)

    d = resultat(Path(args.theme))
    if args.json:
        print(texte_json(d))
        return d["code_sortie"]
    if "erreur" in d:
        print(f"erreur : {d['erreur']}", file=sys.stderr)
        return 2

    apps, blocs, unanalyzed, trouvailles = d["apps_actives"], d["apps_blocs"], d["non_analyses"], d["trouvailles"]
    cmp_ = ", ".join(apps_cmp(apps))
    for t in trouvailles:
        print(f"{t['fichier']}:{t['ligne']}  {t['traceur']}  {t['url_ou_signature']}  [{libelle(t, cmp_)}]")
    if apps:
        print(f"\napps actives (non analysées) : {', '.join(apps)}")
    if blocs:
        print(f"\napps en bloc (non analysées) : {', '.join(blocs)}")
    if unanalyzed:
        print("\nNon analysés :")
        for u in unanalyzed:
            print(f"  {u['fichier']} : non analysé : {u['raison']}")
    if not trouvailles and not unanalyzed:
        print("aucun script tiers détecté")
    print(f"\n{ligne_resume(d)}")
    return d["code_sortie"]
