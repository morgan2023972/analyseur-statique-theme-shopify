"""Critères V2.1.1 : l'étape « Bilan » de factory.yml commente vraiment l'issue.

CF4 : le bloc run: de l'étape Bilan est extrait de factory.yml et exécuté avec le shell par défaut de GitHub
(bash --noprofile --norc -eo pipefail) et un faux gh placé en tête du PATH, qui note ses appels.
CF1 (fin sans résultat : commentaire + bloqué + rouge), CF2 (PR du run : vert, aucun commentaire ni label),
CF3 (gh en échec : jamais de faux vert), R1 (Python en code 1), R2 (argument « bloqué » exact), README et CLAUDE.md.
"""
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FACTORY = ROOT / ".github" / "workflows" / "factory.yml"

AVANT = "2026-12-09T09:00:00Z"
T_LABEL = "2026-12-10T10:00:00Z"
DEBUT = "2026-12-10T10:00:40Z"
APRES = "2026-12-10T10:05:00Z"
APRES2 = "2026-12-10T10:06:00Z"
F = ("labeled", "factory", T_LABEL)
CLAUDE = "claude[bot]"
PR_OK = ("factory/issue-6", "o/r", APRES, "12")
RUN_URL = "https://github.com/o/r/actions/runs/42"

FAUX_GH = r'''
import json
import os
import sys

args = sys.argv[1:]
entree = {"argv": args}
if "--body-file" in args:
    with open(args[args.index("--body-file") + 1], "rb") as f:
        entree["corps"] = f.read().decode("utf-8")
with open(os.environ["FAUX_GH_JOURNAL"], "ab") as f:
    f.write((json.dumps(entree, ensure_ascii=False) + "\n").encode("utf-8"))

sous_commande = "api" if args[:1] == ["api"] else args[1] if len(args) > 1 and args[0] == "issue" else "?"
if os.environ.get("FAUX_GH_ECHEC") == sous_commande:
    sys.stderr.write("faux gh : échec demandé\n")
    sys.exit(1)
if sous_commande == "api":
    point = next(a for a in args if a.startswith("repos/"))
    nom = "evenements" if "/events" in point else "commentaires" if "/comments" in point else "prs" if "/pulls" in point else None
    if nom is None:
        sys.exit(9)
    with open(os.path.join(os.environ["FAUX_GH_DONNEES"], nom + ".tsv"), "rb") as f:
        sys.stdout.buffer.write(f.read())
elif sous_commande not in ("comment", "edit"):
    sys.exit(9)
'''


def lire_factory():
    assert FACTORY.is_file()
    return FACTORY.read_bytes().decode("utf-8")


def etape_bilan():
    import re
    trouvees = [e for e in re.split(r"\n(?=      - )", lire_factory())[1:] if e.startswith("      - name: Bilan")]
    assert len(trouvees) == 1
    return trouvees[0]


def bloc_run():
    etape = etape_bilan()
    assert etape.count("        run: |\n") == 1
    return textwrap.dedent(etape.split("        run: |\n", 1)[1])


def trouver_bash():
    if os.name == "nt":
        r = subprocess.run(["git", "--exec-path"], capture_output=True, text=True)
        # <Git>/mingw64/libexec/git-core -> <Git>/usr/bin/bash.exe (pas le bash de WSL de System32)
        racine = Path(r.stdout.strip()).parents[2]
        bash = racine / "usr" / "bin" / "bash.exe"
        if not bash.is_file():
            pytest.fail(f"bash de Git introuvable : {bash}")
        return str(bash), str(bash.parent)
    bash = shutil.which("bash")
    if bash is None:
        pytest.fail("bash introuvable")
    return bash, None


def ecrire_tsv(chemin, lignes):
    chemin.write_bytes("".join("\t".join(l) + "\n" for l in lignes).encode("utf-8"))


def executer(tmp_path, evenements, commentaires, prs, echec=None, debut=DEBUT):
    donnees = tmp_path / "donnees"
    temp = tmp_path / "runner_temp"
    binaires = tmp_path / "bin"
    for d in (donnees, temp, binaires):
        d.mkdir()
    ecrire_tsv(donnees / "evenements.tsv", evenements)
    ecrire_tsv(donnees / "commentaires.tsv", commentaires)
    ecrire_tsv(donnees / "prs.tsv", prs)
    (binaires / "faux_gh.py").write_bytes(FAUX_GH.encode("utf-8"))
    py = Path(sys.executable).as_posix()
    for nom, cible in (("gh", f'"{py}" "{(binaires / "faux_gh.py").as_posix()}" "$@"'), ("python3", f'"{py}" "$@"')):
        f = binaires / nom
        f.write_bytes(f"#!/bin/sh\nexec {cible}\n".encode("utf-8"))
        f.chmod(0o755)
    script = tmp_path / "bilan.sh"
    script.write_bytes(bloc_run().encode("utf-8"))
    journal = tmp_path / "journal.jsonl"

    bash, outils = trouver_bash()
    chemins = [str(binaires)] + ([outils] if outils else []) + [os.environ.get("PATH", "")]
    env = {k: v for k, v in os.environ.items() if k not in ("FAUX_GH_ECHEC", "DEBUT_RUN")}
    env.update(PATH=os.pathsep.join(chemins), RUNNER_TEMP=temp.as_posix(), GH_TOKEN="jeton-factice",
               REPO="o/r", OWNER="o", ISSUE="6", RUN_URL=RUN_URL,
               FAUX_GH_JOURNAL=journal.as_posix(), FAUX_GH_DONNEES=donnees.as_posix())
    if debut is not None:
        env["DEBUT_RUN"] = debut
    if echec is not None:
        env["FAUX_GH_ECHEC"] = echec
    r = subprocess.run([bash, "--noprofile", "--norc", "-eo", "pipefail", script.as_posix()],
                       env=env, cwd=str(tmp_path), capture_output=True, timeout=120)
    sortie = (r.stdout + r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
    appels = []
    if journal.is_file():
        appels = [json.loads(l) for l in journal.read_bytes().decode("utf-8").splitlines() if l.strip()]
    return r.returncode, sortie, appels


def sous_commandes(appels):
    return [a["argv"][0] if a["argv"][:1] == ["api"] else " ".join(a["argv"][:2]) for a in appels]


def verifier_commentaire_et_bloque(code, sortie, appels):
    assert code != 0, sortie
    noms = sous_commandes(appels)
    assert "issue comment" in noms and "issue edit" in noms, (noms, sortie)
    commentaire = appels[noms.index("issue comment")]
    edition = appels[noms.index("issue edit")]
    assert noms.index("issue comment") < noms.index("issue edit")
    assert commentaire["argv"][2] == "6" and "--body-file" in commentaire["argv"]
    assert commentaire["argv"][commentaire["argv"].index("--repo") + 1] == "o/r"
    assert "fin sans résultat" in commentaire["corps"] and RUN_URL in commentaire["corps"]
    assert edition["argv"][2] == "6"
    assert edition["argv"][edition["argv"].index("--repo") + 1] == "o/r"
    # R2 : l'argument du label est exactement « bloqué », accent conservé
    assert edition["argv"][edition["argv"].index("--add-label") + 1] == "bloqué"


# ---------- CF4 : le shell exécuté est bien celui de GitHub ----------

def test_CF4_bilan_sans_shell_particulier():
    assert "shell:" not in etape_bilan()
    assert "\ndefaults:" not in lire_factory() and "\n  defaults:" not in lire_factory()
    run = bloc_run()
    assert "gh issue comment" in run and "--add-label bloqué" in run and "<<'PY'" in run


# ---------- CF1 : fin sans résultat ----------

SANS_RESULTAT = {
    "rien": ([F], [], []),
    "bloque_sans_commentaire": ([F, ("labeled", "bloqué", APRES)], [], []),
    "commentaire_sans_bloque": ([F], [(CLAUDE, APRES)], []),
    "pr_d_un_fork": ([F], [], [("factory/issue-6", "autre/r", APRES, "12")]),
}


@pytest.mark.parametrize("cas", list(SANS_RESULTAT))
def test_CF1_fin_sans_resultat_commente_pose_bloque_et_rouge(tmp_path, cas):
    verifier_commentaire_et_bloque(*executer(tmp_path, *SANS_RESULTAT[cas]))


# ---------- R1 : le Python sort en 1 (données inexploitables) ----------

R1 = {
    "aucun_label_factory": dict(evenements=[], commentaires=[], prs=[PR_OK]),
    "debut_run_absent": dict(evenements=[F], commentaires=[], prs=[PR_OK], debut=None),
}


@pytest.mark.parametrize("cas", list(R1))
def test_R1_python_en_code_1_commente_pose_bloque_et_rouge(tmp_path, cas):
    verifier_commentaire_et_bloque(*executer(tmp_path, **R1[cas]))


# ---------- CF2 : un résultat, donc vert et silencieux ----------

AVEC_RESULTAT = {
    "pr_du_run": ([F], [], [PR_OK]),
    "bloque_et_commentaire_de_claude": ([F, ("labeled", "bloqué", APRES)], [(CLAUDE, APRES2)], []),
}


@pytest.mark.parametrize("cas", list(AVEC_RESULTAT))
def test_CF2_resultat_du_run_vert_sans_commentaire_ni_label(tmp_path, cas):
    code, sortie, appels = executer(tmp_path, *AVEC_RESULTAT[cas])
    assert code == 0, sortie
    assert appels and set(sous_commandes(appels)) == {"api"}, sous_commandes(appels)


# ---------- CF3 : gh en échec, jamais de faux vert ----------

@pytest.mark.parametrize("echec", ["api", "comment", "edit"])
def test_CF3_gh_en_echec_sans_resultat_rouge(tmp_path, echec):
    code, sortie, appels = executer(tmp_path, *SANS_RESULTAT["rien"], echec=echec)
    assert code != 0, sortie
    assert appels, sortie  # le faux gh a bien été appelé (pas un vrai gh, pas un échec avant gh)


def test_CF3_api_en_echec_avec_pr_du_run_rouge(tmp_path):
    code, sortie, appels = executer(tmp_path, *AVEC_RESULTAT["pr_du_run"], echec="api")
    assert code != 0, sortie
    assert appels, sortie


# ---------- README et CLAUDE.md ----------

def texte(nom):
    return (ROOT / nom).read_bytes().decode("utf-8")


def section(t, titre):
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def test_V211_readme_usine_bilan_teste_sous_bash_e():
    usine = section(texte("README.md"), "Usine (issue → PR)")
    assert "bash -e" in usine and "faux gh" in usine


def test_V211_readme_limites_connues_jq_non_execute():
    limites = section(texte("README.md"), "Limites connues")
    assert "--jq" in limites and "faux gh" in limites


def test_V211_claude_md_regle_bloc_run_execute():
    claude = texte("CLAUDE.md")
    assert "run:" in claude and "bash -eo pipefail" in claude and "PATH" in claude
