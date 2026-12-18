"""Critères V2.3.4 : PDF (IA : installation de pypdf, texte de consigne), corps de PR par fichier (IB), fixtures
adaptées (IC).

- L'étape « Installer pypdf » de factory.yml et de verifier.yml est exécutée sous le shell de GitHub
  (bash --noprofile --norc -eo pipefail) avec un faux pip en tête du PATH : la commande exacte, avec une version
  épinglée, et un échec d'installation fait échouer l'étape.
- IB : l'allowlist n'autorise qu'UNE forme exacte de `gh pr create` (sans joker) ; le corps de la PR s'écrit avec
  l'outil Write dans pr-body.md puis passe par --body-file ; pr-body.md n'est jamais ajouté à un commit.
- IC : la fixture 1 est le snippet officiel recopié tel quel ; une fixture adaptée est marquée « adaptée » avec sa
  raison, dans un commentaire de la fixture ET dans le corps de la PR.
Tests de texte sur le prompt de factory.yml, le skill ajouter-traceur et CLAUDE.md (section usine). Rien de propre
à un éditeur.
"""
import os
import re
import shutil
import subprocess
import sys
import textwrap
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
FACTORY = WORKFLOWS / "factory.yml"
SKILL = ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md"
NOM_ETAPE = "Installer pypdf"
EDITEURS = ("reddit", "taboola", "twitter", "tiktok", "klaviyo", "snapchat", "pinterest", "quora", "criteo")
NUM = "${{ github.event.issue.number }}"
# Sans --base : gh prend la branche par défaut du dépôt (master). test_ci_v19 interdit le mot « master » dans l'allowlist.
REGLE_PR = f"Bash(gh pr create --head factory/issue-{NUM} --fill-first --body-file pr-body.md)"
COMMANDE_PR = f"gh pr create --head factory/issue-{NUM} --fill-first --body-file pr-body.md"


def lire(chemin):
    return Path(chemin).read_bytes().decode("utf-8")


def section(t, titre):
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def prompt():
    return lire(FACTORY).split("prompt: |", 1)[1].split("claude_args:", 1)[0]


def skill_entre(debut, fin=None):
    t = lire(SKILL).split(debut, 1)[1]
    return t.split(fin, 1)[0] if fin else t


def allowed_tools():
    m = re.search(r'--allowedTools "([^"]*)"', lire(FACTORY))
    assert m, "--allowedTools introuvable dans factory.yml"
    return m.group(1)


# ---------- étape « Installer pypdf » sous le shell de GitHub ----------

def etapes(nom_fichier):
    return re.split(r"\n(?=      - )", lire(WORKFLOWS / nom_fichier))[1:]


def etape_installation(nom_fichier):
    trouvees = [e for e in etapes(nom_fichier) if e.startswith(f"      - name: {NOM_ETAPE}")]
    assert len(trouvees) == 1, f"{nom_fichier} : une étape « {NOM_ETAPE} » attendue"
    return trouvees[0]


def bloc_run(nom_fichier):
    etape = etape_installation(nom_fichier)
    if "        run: |\n" in etape:
        return textwrap.dedent(etape.split("        run: |\n", 1)[1])
    m = re.search(r"^        run: (.+)$", etape, re.M)
    assert m, f"{nom_fichier} : pas de run: dans l'étape"
    return m.group(1) + "\n"


def trouver_bash():
    if os.name == "nt":
        r = subprocess.run(["git", "--exec-path"], capture_output=True, text=True)
        bash = Path(r.stdout.strip()).parents[2] / "usr" / "bin" / "bash.exe"
        if not bash.is_file():
            pytest.fail(f"bash de Git introuvable : {bash}")
        return str(bash), str(bash.parent)
    bash = shutil.which("bash")
    if bash is None:
        pytest.fail("bash introuvable")
    return bash, None


def executer(tmp_path, nom_fichier, echec=False):
    binaires = tmp_path / "bin"
    binaires.mkdir()
    journal = tmp_path / "journal.txt"
    for nom in ("pip", "python"):
        f = binaires / nom
        f.write_bytes((
            "#!/bin/sh\n"
            'echo "' + nom + ' $*" >> "$FAUX_JOURNAL"\n'
            '[ "$FAUX_ECHEC" = "' + nom + '" ] && exit 1\n'
            "exit 0\n").encode("utf-8"))
        f.chmod(0o755)
    script = tmp_path / "installer.sh"
    script.write_bytes(bloc_run(nom_fichier).encode("utf-8"))
    bash, outils = trouver_bash()
    chemins = [str(binaires)] + ([outils] if outils else []) + [os.environ.get("PATH", "")]
    env = {k: v for k, v in os.environ.items() if k != "FAUX_ECHEC"}
    env.update(PATH=os.pathsep.join(chemins), FAUX_JOURNAL=journal.as_posix())
    if echec:
        env["FAUX_ECHEC"] = "pip"
    r = subprocess.run([bash, "--noprofile", "--norc", "-eo", "pipefail", script.as_posix()],
                       env=env, cwd=str(tmp_path), capture_output=True, timeout=60)
    lignes = []
    if journal.is_file():
        lignes = [l.rstrip("\r") for l in journal.read_bytes().decode("utf-8").splitlines() if l.strip()]
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace"), lignes


VERSION = re.compile(r"pip install pypdf==(\d+(?:\.\d+)+)")


@pytest.mark.parametrize("fichier", ["factory.yml", "verifier.yml"])
def test_IA3_etape_pypdf_commande_exacte_version_epinglee(tmp_path, fichier):
    code, sortie, lignes = executer(tmp_path, fichier)
    assert code == 0, sortie
    assert len(lignes) == 1, lignes
    assert VERSION.fullmatch(lignes[0]), lignes[0]  # « pip install pypdf==X.Y.Z » : rien d'autre, pas de >=, ~=, ni option


def test_IA3_meme_version_dans_les_deux_workflows(tmp_path):
    versions = []
    for i, fichier in enumerate(("factory.yml", "verifier.yml")):
        sous = tmp_path / str(i)
        sous.mkdir()
        _, _, lignes = executer(sous, fichier)
        versions.append(VERSION.fullmatch(lignes[0]).group(1))
    assert versions[0] == versions[1], versions


@pytest.mark.parametrize("fichier", ["factory.yml", "verifier.yml"])
def test_IA3_un_echec_de_pip_fait_echouer_l_etape(tmp_path, fichier):
    code, sortie, lignes = executer(tmp_path, fichier, echec=True)
    assert code != 0, sortie
    assert len(lignes) == 1 and lignes[0].startswith("pip install ")


@pytest.mark.parametrize("fichier", ["factory.yml", "verifier.yml"])
def test_IA3_etape_sans_shell_particulier(fichier):
    assert "shell:" not in etape_installation(fichier)


def test_IA3_factory_installe_pypdf_avant_l_agent():
    es = etapes("factory.yml")
    i = next(i for i, e in enumerate(es) if e.startswith(f"      - name: {NOM_ETAPE}"))
    agent = next(i for i, e in enumerate(es) if "anthropics/claude-code-action" in e)
    assert i < agent


def test_IA3_verifier_installe_pypdf_avant_les_tests():
    es = etapes("verifier.yml")
    i = next(i for i, e in enumerate(es) if e.startswith(f"      - name: {NOM_ETAPE}"))
    premier_test = next(i for i, e in enumerate(es) if "scripts/verifier.py" in e or "verifier_base.py" in e)
    assert i < premier_test


def test_IA3_pypdf_nulle_part_ailleurs():
    for f in sorted(WORKFLOWS.glob("*.yml")):
        if f.name in ("factory.yml", "verifier.yml"):
            continue
        assert "pypdf" not in lire(f).lower(), f.name
    for f in (ROOT / "src").rglob("*.py"):
        assert "pypdf" not in lire(f).lower(), str(f)
    p = tomllib.loads(lire(ROOT / "pyproject.toml"))
    assert p["project"]["dependencies"] == []  # l'outil reste en bibliothèque standard
    assert "pypdf" not in lire(ROOT / "pyproject.toml").lower()  # outillage, pas dépendance de l'outil


def test_IA3_marqueur_pdf_declare():
    # Sortie du sous-processus en UTF-8 (comme run_cli de conftest.py) : sous Windows, il écrirait sinon en cp1252.
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-m", "pytest", "--markers"], cwd=str(ROOT), capture_output=True,
                       encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, f"pytest --markers : code {r.returncode}\nstderr : {r.stderr}"
    assert r.stdout, f"pytest --markers : sortie absente\nstderr : {r.stderr}"
    assert re.search(r"^@pytest\.mark\.pdf:", r.stdout, re.M), r.stdout


# ---------- IB : corps de la PR dans un fichier, allowlist exacte ----------

def regles_gh_pr_create():
    return [r for r in re.findall(r"Bash\([^)]*\)", allowed_tools()) if r.startswith("Bash(gh pr create")]


def autorise(regle, commande):
    """Règle d'allowlist de Claude Code : sans « :* » final, la commande doit être identique à la règle."""
    interieur = regle[len("Bash("):-1]
    if interieur.endswith(":*"):
        return commande.startswith(interieur[:-2])
    return commande == interieur


def test_IB2_une_seule_regle_gh_pr_create_et_elle_est_exacte():
    assert regles_gh_pr_create() == [REGLE_PR]
    assert ":*" not in REGLE_PR
    assert "gh pr create:*" not in lire(FACTORY)


def test_IB2_aucun_joker_plus_large_que_necessaire():
    regle = regles_gh_pr_create()[0]
    base = "gh pr create --head factory/issue-18 --fill-first --body-file pr-body.md"
    regle18 = regle.replace(NUM, "18")
    assert autorise(regle18, base)
    refusees = [
        'gh pr create --head factory/issue-18 --title "t" --body "Closes #99999"',
        'gh pr create --head factory/issue-18 --fill-first --body "Closes #99999"',
        "gh pr create --head factory/issue-18 --fill-first --body-file autre.md",
        "gh pr create --head factory/issue-18 --fill-first --body-file /tmp/pr-body.md",
        "gh pr create --head factory/issue-18 --fill-first --body-file pr-body.md --draft",
        "gh pr create --head factory/issue-19 --fill-first --body-file pr-body.md",
        "gh pr create --head master --fill-first --body-file pr-body.md",
        "gh pr create --base develop --head factory/issue-18 --fill-first --body-file pr-body.md",
        "gh pr create --base master --head factory/issue-18 --fill-first --body-file pr-body.md",
        "gh pr create --head factory/issue-18 --body-file pr-body.md",
        "gh pr create",
        "gh pr create --fill",
        base + " ; gh pr merge --admin",
    ]
    for commande in refusees:
        assert not autorise(regle18, commande), commande


def test_IB2_la_commande_du_prompt_est_celle_de_l_allowlist():
    p = prompt()
    m = re.search(r"`(gh pr create [^`]*)`", p)
    assert m, "commande gh pr create entre accents graves introuvable dans le prompt"
    assert m.group(1) == COMMANDE_PR
    assert autorise(regles_gh_pr_create()[0].replace(NUM, "18"), m.group(1).replace(NUM, "18"))


def test_IB1_le_prompt_n_a_plus_de_corps_en_ligne_de_commande():
    p = prompt()
    for m in re.finditer(r"gh pr create[^\n`]*", p):
        assert not re.search(r"--(?:body(?!-file)|title)\b", m.group(0)), m.group(0)
    assert not re.search(r"gh pr create[^\n]*--body(?!-file)", lire(SKILL))


def test_IB1_le_prompt_ecrit_le_corps_avec_write_dans_un_fichier():
    p = prompt()
    assert "pr-body.md" in p and "--body-file" in p and "--fill-first" in p
    i = p.index("pr-body.md")
    assert "outil Write" in p[max(0, i - 400):i + 400]
    assert "en ligne de commande" in p
    # la commande précède la fusion (V2.0 BB1) ; le contenu du corps vient après elle (V2.3.3 HB1)
    assert p.index("gh pr create") < p.index("gh pr merge")


def test_IB1_le_prompt_interdit_d_ajouter_pr_body_a_un_commit():
    p = prompt()
    assert re.search(r"(ne jamais ajouter|n'ajoute jamais)[^.\n]{0,20}pr-body\.md[^.\n]{0,20}commit", p, re.I), \
        "le prompt doit dire de ne jamais ajouter pr-body.md à un commit"


def test_IB2_le_skill_ecrit_le_corps_dans_un_fichier():
    s = skill_entre("## 6.")
    for attendu in ("pr-body.md", "--body-file", "--fill-first", "outil Write"):
        assert attendu in s, attendu
    assert re.search(r"(ne jamais ajouter|n'ajoute jamais|jamais ajouté)[^.\n]{0,40}pr-body\.md|pr-body\.md[^.\n]{0,60}"
                     r"(jamais|pas)[^.\n]{0,30}commit", s, re.I)


def test_IB2_claude_md_corps_de_pr_par_fichier():
    s = section(lire(ROOT / "CLAUDE.md"), "Agent dans la CI (usine)")
    for attendu in ("pr-body.md", "--body-file", "outil Write"):
        assert attendu in s, attendu
    assert "gh pr create" in s


# ---------- IC : fixtures adaptées ----------

def textes_ic():
    return {
        "prompt": prompt(),
        "skill": skill_entre("## 3.", "## 4."),
        "CLAUDE.md": section(lire(ROOT / "CLAUDE.md"), "Agent dans la CI (usine)"),
    }


OU = ["prompt", "skill", "CLAUDE.md"]


@pytest.mark.parametrize("ou", OU)
def test_IC1_fixture_1_toujours_le_snippet_officiel_tel_quel(ou):
    t = textes_ic()[ou]
    assert re.search(r"fixture 1[^.\n]{0,160}tel quel", t, re.I), t
    assert re.search(r"fixture 1[^.\n]{0,60}toujours|toujours[^.\n]{0,60}fixture 1", t, re.I), t


@pytest.mark.parametrize("ou", OU)
def test_IC1_fixture_adaptee_permise_marquee_avec_sa_raison(ou):
    t = textes_ic()[ou]
    assert "adaptée" in t
    assert "raison" in t
    assert "commentaire de la fixture" in t
    assert "corps de la PR" in t


@pytest.mark.parametrize("ou", OU)
def test_IC1_aucun_nom_d_editeur(ou):
    t = textes_ic()[ou].lower()
    for nom in EDITEURS:
        assert nom not in t, (ou, nom)


# ---------- IA : le PDF dans le prompt, le skill (§1) et CLAUDE.md ----------

def textes_pdf():
    return {
        "prompt": prompt(),
        "skill": skill_entre("## 1.", "## 2."),
        "CLAUDE.md": section(lire(ROOT / "CLAUDE.md"), "Agent dans la CI (usine)"),
    }


@pytest.mark.parametrize("ou", OU)
def test_IA_consigne_pdf(ou):
    t = textes_pdf()[ou]
    assert "PDF" in t
    assert "scanné" in t
    assert re.search(r"PDF[^\n]{0,200}code 2|code 2[^\n]{0,200}PDF", t)
    assert re.search(r"PDF[^\n]{0,250}--navigateur|--navigateur[^\n]{0,250}PDF", t)


@pytest.mark.parametrize("ou", OU)
def test_IA_pas_de_nom_d_editeur_dans_la_consigne_pdf(ou):
    t = textes_pdf()[ou].lower()
    for nom in EDITEURS:
        assert nom not in t, (ou, nom)


# ---------- documentation (verte au commit feat) ----------

def test_V234_readme_usine():
    usine = section(lire(ROOT / "README.md"), "Usine (issue → PR)")
    for attendu in ("PDF", "pypdf", "--body-file", "pr-body.md", "adaptée"):
        assert attendu in usine, attendu


def test_V234_readme_limites_connues():
    limites = section(lire(ROOT / "README.md"), "Limites connues")
    assert "PDF" in limites and "OCR" in limites
    assert re.search(r"PDF[^\n]*--navigateur|--navigateur[^\n]*PDF", limites)
    assert "pypdf" in limites


def test_V234_readme_tests_pypdf():
    readme = lire(ROOT / "README.md")
    assert "pip install pypdf" in readme


def test_V234_claude_md_usine():
    s = section(lire(ROOT / "CLAUDE.md"), "Agent dans la CI (usine)")
    for attendu in ("PDF", "pr-body.md", "--body-file", "adaptée"):
        assert attendu in s, attendu
