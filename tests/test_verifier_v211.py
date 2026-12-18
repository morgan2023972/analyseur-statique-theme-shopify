"""Critères V2.11 : HA (hook allégé, `verifier.py --hook`), HB (durée affichée), HC (workflow Windows), HD (règles, README).

Le hook ne lance que les tests de la version (fichiers tests/test_*.py ajoutés ou modifiés par la série de commits
« tests: » consécutifs qui se termine à la référence) et le noyau (tests/test_acceptance.py). Dépôts temporaires, vrais scripts.
"""
import re
import shutil
import sys
from pathlib import Path

import pytest

from test_verifier import VERIFIER, git, write
from test_verifier_v14 import git_raw, installer, sortie
from test_verifier_v16 import lancer

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ("verifier.py", "installer_hook.py", "controle_message.py", "hook_tests_ajouter.py")
VERT = "def test_ok():\n    pass\n"
ROUGE = "def test_rouge():\n    assert False\n"
TRACE = "from pathlib import Path\n\ndef test_trace():\n    Path('trace-{n}.txt').write_text('x')\n"
DUREE = re.compile(r"durée totale du hook : (\d+ min )?\d+ s")
SERIE = re.compile(r"(\d+) fichiers de tests sur (\d+) ; la suite complète tourne en CI")


def depot(tmp_path, ancien=VERT, version=None, installe=False):
    """Historique : « tests: ancien » (noyau + test_ancien), « feat: ancien », « tests: version » (fichiers de `version`).

    `version` : {chemin: contenu}. Le hook n'est installé qu'à la fin : l'historique se fait sans lui.
    """
    repo = tmp_path / "depot"
    repo.mkdir(parents=True)
    git(repo, "init", "-q")
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\ntrace-*.txt\n")
    write(repo, "pyproject.toml", "[project]\nname = 'x'\n")
    write(repo, "README.md", "# x\n")
    write(repo, "src/x.py", "X = 1\n")
    (repo / "scripts").mkdir()
    for nom in SCRIPTS:
        shutil.copy(ROOT / "scripts" / nom, repo / "scripts" / nom)
    write(repo, "tests/test_acceptance.py", VERT)
    write(repo, "tests/test_ancien.py", ancien)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: ancien")
    write(repo, "src/x.py", "X = 2\n")
    git(repo, "commit", "-q", "-am", "feat: ancien")
    for chemin, contenu in (version or {"tests/test_version.py": VERT}).items():
        write(repo, chemin, contenu)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: version")
    if installe:
        p = installer(repo)
        assert p.returncode == 0, sortie(p)
    return repo


def hook(repo, *args):
    return lancer(repo, *args, "--hook")


def texte(p):
    return (p.stdout + p.stderr).decode("utf-8", "replace")


def commit_feat(repo, msg="feat: suite"):
    write(repo, "src/x.py", "X = 3\n")
    git_raw(repo, "add", "src/x.py")
    return git_raw(repo, "commit", "-m", msg)


# ---------- HA1 : sélection = tests de la version + noyau ----------

@pytest.mark.lent
def test_HA1_lance_la_version_et_le_noyau_seulement(tmp_path):
    version = {"tests/test_version.py": VERT + "\nimport pytest\n\n@pytest.mark.reseau\ndef test_net():\n    assert False\n"
               "\n@pytest.mark.lent\ndef test_lent():\n    assert False\n"}
    repo = depot(tmp_path, ancien=TRACE.format(n="ancien"), version=version)
    p = hook(repo)
    out = texte(p)
    assert p.returncode == 0, out
    assert "tests/test_version.py" in out and "tests/test_acceptance.py" in out
    assert not (repo / "trace-ancien.txt").exists()  # test_ancien n'est pas lancé
    m = SERIE.search(out)
    assert m and (m.group(1), m.group(2)) == ("2", "3"), out
    res = (repo / "resultat-tests.txt").read_text(encoding="utf-8")
    assert "test_ancien" not in res
    assert "2 deselected" in res  # reseau et lent toujours exclus
    assert "2 passed" in res


@pytest.mark.lent
def test_HA1_par_le_hook_installe(tmp_path):
    repo = depot(tmp_path, installe=True)
    p = commit_feat(repo)
    assert p.returncode == 0, sortie(p)
    assert SERIE.search(sortie(p)), sortie(p)


# ---------- HA2 : test de la version rouge ----------

@pytest.mark.lent
def test_HA2_test_de_la_version_rouge_refuse_le_commit(tmp_path):
    repo = depot(tmp_path, version={"tests/test_version.py": ROUGE}, installe=True)
    p = commit_feat(repo)
    assert p.returncode == 1, sortie(p)
    assert "commit refusé par scripts/verifier.py" in sortie(p)
    res = (repo / "resultat-tests.txt").read_text(encoding="utf-8")
    assert "1 failed" in res and "assert False" in res
    assert git(repo, "log", "-1", "--format=%s") == "tests: version"  # rien de commité


# ---------- HA3 : la CI reste juge ----------

@pytest.mark.lent
def test_HA3_test_hors_selection_rouge_accepte_par_le_hook_refuse_par_verifier(tmp_path):
    repo = depot(tmp_path, ancien=ROUGE, installe=True)
    p = commit_feat(repo)
    assert p.returncode == 0, sortie(p)  # le hook ne regarde pas test_ancien
    assert git(repo, "log", "-1", "--format=%s") == "feat: suite"
    q = lancer(repo)  # commande de la CI : verifier.py sans option
    assert q.returncode == 1, texte(q)
    assert "test_rouge" in (repo / "resultat-tests.txt").read_text(encoding="utf-8")


# ---------- HA4 : intégrité avant tout pytest ----------

CHEMINS = ["tests/test_nouveau.py", "scripts/outil.py", ".claude/settings.json", ".github/workflows/x.yml", "pyproject.toml"]


@pytest.mark.parametrize("mode", ["commite", "indexe", "non_suivi"])
@pytest.mark.parametrize("chemin", CHEMINS)
@pytest.mark.lent
def test_HA4_chemin_protege_modifie_apres_la_reference(tmp_path, chemin, mode):
    repo = depot(tmp_path)
    write(repo, chemin, "# modifié\n")
    if mode == "commite":
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "feat: hors perimetre")
    elif mode == "indexe":
        git(repo, "add", "-A")
    p = hook(repo)
    assert p.returncode == 1, texte(p)
    assert chemin in p.stdout.decode("utf-8").splitlines()
    assert "Périmètre violé depuis" in texte(p)
    assert not (repo / "resultat-tests.txt").exists()  # pytest non lancé


# ---------- HA5 : sélection vide ----------

@pytest.mark.lent
def test_HA5_serie_sans_fichier_de_tests_lance_le_noyau_seul(tmp_path):
    version = {"tests/conftest.py": "# conftest\n", "tests/fixtures/a.html": "<p>a</p>\n"}
    repo = depot(tmp_path, ancien=ROUGE, version=version)
    p = hook(repo)
    out = texte(p)
    assert p.returncode == 0, out  # test_ancien (rouge) n'est pas lancé
    assert "aucun fichier de tests de la version" in out
    assert "tests/test_acceptance.py" in out
    m = SERIE.search(out)
    assert m and m.group(1) == "1", out


@pytest.mark.lent
def test_HA5_fichier_de_la_serie_supprime_depuis_est_ignore(tmp_path):
    repo = depot(tmp_path, ancien=ROUGE, version={"tests/test_version.py": ROUGE})
    git(repo, "rm", "-q", "tests/test_version.py")
    write(repo, "tests/test_autre.py", VERT)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: remplace")
    p = hook(repo)
    out = texte(p)
    assert p.returncode == 0, out
    assert "tests/test_autre.py" in out and "test_version" not in out


@pytest.mark.lent
def test_HA5_la_serie_atteint_le_premier_commit(tmp_path):
    repo = tmp_path / "depot"
    repo.mkdir()
    git(repo, "init", "-q")
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\n")
    write(repo, "pyproject.toml", "[project]\nname = 'x'\n")
    (repo / "scripts").mkdir()
    shutil.copy(VERIFIER, repo / "scripts" / "verifier.py")
    write(repo, "tests/test_acceptance.py", VERT)
    write(repo, "tests/test_seul.py", VERT)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: unique")
    p = hook(repo)
    out = texte(p)
    assert p.returncode == 0, out
    assert "tests/test_seul.py" in out and "tests/test_acceptance.py" in out


# ---------- HA6 : non-régression ----------

@pytest.mark.parametrize("options", [(), ("--sans-reseau",), ("--rapide",), ("--sans-reseau", "--rapide")])
@pytest.mark.lent
def test_HA6_sans_le_mode_hook_tout_est_lance(tmp_path, options):
    repo = depot(tmp_path, ancien=ROUGE)
    p = lancer(repo, *options)
    assert p.returncode == 1, texte(p)
    assert "test_rouge" in (repo / "resultat-tests.txt").read_text(encoding="utf-8")
    assert "fichiers de tests sur" not in texte(p)


@pytest.mark.lent
def test_HA6_hook_et_pr_ne_se_combinent_pas(tmp_path):
    repo = depot(tmp_path)
    p = lancer(repo, "--hook", "--pr", "HEAD")
    assert p.returncode == 2, texte(p)
    assert not (repo / "resultat-tests.txt").exists()


@pytest.mark.lent
def test_HA6_les_commits_tests_passent_par_le_hook_sans_pytest(tmp_path):
    repo = depot(tmp_path, ancien=ROUGE, installe=True)
    write(repo, "tests/test_de_plus.py", ROUGE)
    git_raw(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: encore")
    assert p.returncode == 0, sortie(p)
    assert not (repo / "resultat-tests.txt").exists()
    q = git_raw(repo, "commit", "--allow-empty", "-m", "tests: ajouter Absent")
    assert q.returncode != 0, sortie(q)  # hook_tests_ajouter.py : fichier tests/test_traceur_absent.py absent


# ---------- HA7 : texte du hook installé ----------

@pytest.mark.lent
def test_HA7_le_hook_installe_lance_le_mode_hook(tmp_path):
    repo = depot(tmp_path, installe=True)
    h = (repo / ".git" / "hooks" / "commit-msg").read_text(encoding="utf-8")
    assert 'scripts/verifier.py --hook' in h
    assert "--sans-reseau" not in h and "--rapide" not in h


# ---------- HB1 : durée affichée ----------

@pytest.mark.lent
def test_HB1_duree_affichee_en_fin_de_hook(tmp_path):
    repo = depot(tmp_path)
    assert DUREE.search(texte(hook(repo)))
    rouge = depot(tmp_path / "r", version={"tests/test_version.py": ROUGE})
    p = hook(rouge)
    assert p.returncode == 1 and DUREE.search(texte(p))  # aussi quand pytest est rouge


# ---------- HC : workflow Windows ----------

WINDOWS = ROOT / ".github" / "workflows" / "windows.yml"


def test_HC1_workflow_windows():
    t = WINDOWS.read_text(encoding="utf-8")
    assert re.search(r"^name: windows\s*$", t, re.M)
    assert "runs-on: windows-latest" in t
    assert re.search(r"python-version:\s*[\"']?3\.11[\"']?", t)
    assert "actions/checkout@v5" in t and "actions/setup-python@v6" in t
    assert re.search(r"^\s*push\s*:", t, re.M) and "branches: [master]" in t
    assert "pull_request" not in t  # informatif : ne concerne pas les PR
    assert "timeout-minutes: 30" in t
    assert "pip install pytest pytest-xdist" in t
    assert '-m "not reseau and not navigateur and not pdf"' in t
    assert re.search(r"^permissions:\s*\n\s+contents: read", t, re.M)
    assert "playwright" not in t.lower() and "pypdf" not in t.lower()


# ---------- HD : règles et documentation ----------

def _section(texte_readme, debut, fin):
    i = texte_readme.index(debut)
    return texte_readme[i:texte_readme.index(fin, i + len(debut))]


def test_HD1_claude_md():
    t = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert ("Le hook ne lance que les tests de la version et le noyau. Après chaque push : `gh run watch` jusqu'au vert ; "
            "un push rouge se corrige par un nouveau commit, jamais par un contournement.") in t
    assert "Ne jamais lancer scripts/verifier.py complet en local" in t


def test_HD2_limites_connues():
    t = (ROOT / "README.md").read_text(encoding="utf-8")
    limites = _section(t, "## Limites connues", "\n## ")
    assert "ne garantit plus que toute la suite est verte" in limites
    assert "hors sélection" in limites and "administrateur" in limites


def test_HD3_readme_verificateur_et_hook_decrivent_le_mode_hook():
    t = (ROOT / "README.md").read_text(encoding="utf-8")
    titre = next(l for l in t.splitlines() if l.startswith("### Vérificateur"))
    assert "[--hook]" in titre
    hook_ = _section(t, "### Hook git", "### CI GitHub")
    assert "scripts/verifier.py --hook" in hook_
    assert "verifier.py --sans-reseau --rapide" not in hook_
    assert "durée totale du hook" in t
    assert "windows.yml" in t
