"""Critères V2.3 (EB1) : Playwright + Chromium installés uniquement dans factory.yml et verifier.yml (et en
dépendance optionnelle), marqueur « navigateur » déclaré, consigne --navigateur dans le skill et le prompt.

Le bloc run: de l'étape d'installation de chaque workflow est extrait et exécuté sous le shell de GitHub
(bash --noprofile --norc -eo pipefail) avec de faux pip et python en tête du PATH, qui notent leurs appels.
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
NOM_ETAPE = "Installer Playwright et Chromium"
CHROMIUM = "python -m playwright install --with-deps chromium"


def texte(chemin):
    return Path(chemin).read_bytes().decode("utf-8")


def etapes(nom_fichier):
    t = texte(WORKFLOWS / nom_fichier)
    return [e for e in re.split(r"\n(?=      - )", t)[1:]]


def etape_installation(nom_fichier):
    trouvees = [e for e in etapes(nom_fichier) if e.startswith(f"      - name: {NOM_ETAPE}")]
    assert len(trouvees) == 1, f"{nom_fichier} : une étape « {NOM_ETAPE} » attendue"
    return trouvees[0]


def bloc_run(nom_fichier):
    etape = etape_installation(nom_fichier)
    assert etape.count("        run: |\n") == 1
    return textwrap.dedent(etape.split("        run: |\n", 1)[1])


def trouver_bash():
    if os.name == "nt":
        r = subprocess.run(["git", "--exec-path"], capture_output=True, text=True)
        racine = Path(r.stdout.strip()).parents[2]
        bash = racine / "usr" / "bin" / "bash.exe"
        if not bash.is_file():
            pytest.fail(f"bash de Git introuvable : {bash}")
        return str(bash), str(bash.parent)
    bash = shutil.which("bash")
    if bash is None:
        pytest.fail("bash introuvable")
    return bash, None


def executer(tmp_path, nom_fichier, echec=None):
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
        env["FAUX_ECHEC"] = echec
    r = subprocess.run([bash, "--noprofile", "--norc", "-eo", "pipefail", script.as_posix()],
                       env=env, cwd=str(tmp_path), capture_output=True, timeout=60)
    lignes = []
    if journal.is_file():
        lignes = [l.rstrip("\r") for l in journal.read_bytes().decode("utf-8").splitlines() if l.strip()]
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace"), lignes


# ---------- EB1 : installation dans factory.yml et verifier.yml ----------

@pytest.mark.parametrize("fichier", ["factory.yml", "verifier.yml"])
def test_EB1_etape_installation_sous_le_shell_de_github(tmp_path, fichier):
    code, sortie, lignes = executer(tmp_path, fichier)
    assert code == 0, sortie
    assert len(lignes) == 2, lignes
    assert lignes[0].startswith("pip install ") and "playwright" in lignes[0].split()
    assert lignes[1] == CHROMIUM


@pytest.mark.parametrize("fichier", ["factory.yml", "verifier.yml"])
@pytest.mark.parametrize("echec", ["pip", "python"])
def test_EB1_un_echec_d_installation_fait_echouer_l_etape(tmp_path, fichier, echec):
    code, sortie, lignes = executer(tmp_path, fichier, echec=echec)
    assert code != 0, sortie
    if echec == "pip":
        assert len(lignes) == 1 and lignes[0].startswith("pip install ")  # rien après l'échec de pip


@pytest.mark.parametrize("fichier", ["factory.yml", "verifier.yml"])
def test_EB1_etape_sans_shell_particulier(fichier):
    assert "shell:" not in etape_installation(fichier)


def test_EB1_factory_installe_avant_l_agent():
    es = etapes("factory.yml")
    i = next(i for i, e in enumerate(es) if e.startswith(f"      - name: {NOM_ETAPE}"))
    agent = next(i for i, e in enumerate(es) if "anthropics/claude-code-action" in e)
    assert i < agent


def test_EB1_verifier_installe_avant_les_tests():
    es = etapes("verifier.yml")
    i = next(i for i, e in enumerate(es) if e.startswith(f"      - name: {NOM_ETAPE}"))
    premier_test = next(i for i, e in enumerate(es) if "scripts/verifier.py" in e or "verifier_base.py" in e)
    assert i < premier_test


def test_EB1_playwright_nulle_part_ailleurs():
    for f in sorted(WORKFLOWS.glob("*.yml")):
        if f.name in ("factory.yml", "verifier.yml"):
            continue
        assert "playwright" not in texte(f).lower(), f.name
    for f in (ROOT / "src").rglob("*.py"):
        assert "playwright" not in texte(f).lower(), str(f)


def test_EB1_pyproject_dependance_optionnelle():
    p = tomllib.loads(texte(ROOT / "pyproject.toml"))
    assert p["project"]["dependencies"] == []  # l'outil reste en bibliothèque standard
    extras = p["project"]["optional-dependencies"]
    assert any(d.lower().startswith("playwright") for d in extras["navigateur"])
    assert any(d.lower().startswith("playwright") for d in extras["dev"])
    assert any(d.startswith("pytest") for d in extras["dev"])


def test_EB1_marqueur_navigateur_declare():
    # Sortie du sous-processus en UTF-8 (comme run_cli de conftest.py) : sous Windows, il écrirait sinon en cp1252.
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-m", "pytest", "--markers"], cwd=str(ROOT), capture_output=True,
                       encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, f"pytest --markers : code {r.returncode}\nstderr : {r.stderr}"
    assert r.stdout, f"pytest --markers : sortie absente\nstderr : {r.stderr}"
    assert re.search(r"^@pytest\.mark\.navigateur:", r.stdout, re.M), r.stdout


# ---------- EB1 : consigne « réessayer avec --navigateur » ----------

def test_EB1_skill_ajouter_traceur_consigne_navigateur():
    skill = texte(ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md")
    assert "--navigateur" in skill
    assert re.search(r"vide|chargement", skill) and "réessayer" in skill


def test_EB1_prompt_de_l_agent_consigne_navigateur():
    prompt = texte(WORKFLOWS / "factory.yml")
    assert "--navigateur" in prompt and "réessayer" in prompt and "chargement" in prompt
    assert "Bash(python scripts/lire_page.py:*)" in prompt  # l'option passe par la commande déjà autorisée


# ---------- README et CLAUDE.md (verts au commit feat) ----------

def section(t, titre):
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def test_V23_readme_usine_et_limites():
    readme = texte(ROOT / "README.md")
    usine = section(readme, "Usine (issue → PR)")
    assert "--navigateur" in usine and "Playwright" in usine and "Chromium" in usine
    limites = section(readme, "Limites connues")
    assert "--navigateur" in limites and "LIRE_PAGE_HOTE_TEST" in limites
    assert "127.0.0.1" in limites and "anti-robot" in limites
    assert "ne lit que du HTML statique" not in limites  # limite remplacée


def test_V23_claude_md_regle_navigateur():
    claude = texte(ROOT / "CLAUDE.md")
    assert "--navigateur" in claude and "marqueur" in claude
