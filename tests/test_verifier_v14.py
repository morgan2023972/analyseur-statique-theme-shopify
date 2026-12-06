"""Critères d'acceptation V1.4 : N (périmètre), O (référence automatique, hook git), P (.claude).

Tout se passe dans des dépôts git temporaires (tmp_path) ; le dépôt réel n'est lu que pour P1.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from test_verifier import GIT_ENV, VERIFIER, git, make_repo, verifier, write

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "scripts" / "installer_hook.py"

TEST_OK_GIT = (
    "import os\n"
    "from pathlib import Path\n\n"
    "def test_ok():\n"
    "    assert 'GIT_INDEX_FILE' not in os.environ  # git l'exporte dans les hooks\n"
    "    assert 'X = 1' in Path('src/x.py').read_text()\n"
)


def git_raw(repo, *args):
    env = {**os.environ, **GIT_ENV, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True,
                          encoding="utf-8", env=env)


def sortie(p):
    return p.stdout + p.stderr


def installer(repo):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    return subprocess.run([sys.executable, str(INSTALLER)], cwd=str(repo), capture_output=True,
                          text=True, encoding="utf-8", env=env)


def make_hook_repo(tmp_path, install=True):
    """Dépôt temporaire autonome : vrais scripts copiés, test qui lit src/x.py, hook installé."""
    repo = tmp_path / "depot"
    repo.mkdir()
    git(repo, "init", "-q")
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\n")
    write(repo, "pyproject.toml", "[project]\nname = 'x'\n")
    write(repo, "README.md", "# x\n")
    write(repo, "src/x.py", "X = 1\n")
    write(repo, "tests/test_ok.py", TEST_OK_GIT)
    (repo / "scripts").mkdir()
    for nom in ("verifier.py", "installer_hook.py"):
        shutil.copy(ROOT / "scripts" / nom, repo / "scripts" / nom)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: base")
    if install:
        p = installer(repo)
        assert p.returncode == 0, sortie(p)
    return repo


# ---------- N : périmètre de l'implémentation ----------

@pytest.mark.lent
def test_N1_commit_hors_autorises(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\n*.tmp\n")
    git(repo, "commit", "-q", "-am", "feat: gitignore")
    p = verifier(repo, h)
    assert p.returncode == 1, sortie(p)
    assert ".gitignore" in p.stdout.splitlines()
    assert not (repo / "resultat-tests.txt").exists()  # pytest non lancé


@pytest.mark.lent
def test_N2_commits_src_et_readme_seulement(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, "README.md", "# titre\n")
    write(repo, "src/x.py", "X = 2\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "feat: a")
    write(repo, "README.md", "# titre 2\n")
    git(repo, "commit", "-q", "-am", "docs: b")
    p = verifier(repo, h)
    assert p.returncode == 0, sortie(p)
    assert (repo / "resultat-tests.txt").exists()  # pytest lancé


@pytest.mark.lent
def test_N3_commit_tests_apres_la_reference(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, "tests/test_autre.py", "def test_autre():\n    pass\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: autre")
    p = verifier(repo, h)
    assert p.returncode == 2, sortie(p)
    assert "la référence n'est pas le dernier commit tests:" in sortie(p)
    assert not (repo / "resultat-tests.txt").exists()


@pytest.mark.parametrize("indexe", [False, True])
@pytest.mark.lent
def test_N4_modification_non_commitee_hors_autorises(tmp_path, indexe):
    repo, h = make_repo(tmp_path)
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\n*.tmp\n")
    if indexe:
        git(repo, "add", ".gitignore")
    p = verifier(repo, h)
    assert p.returncode == 1, sortie(p)
    assert ".gitignore" in p.stdout.splitlines()
    assert not (repo / "resultat-tests.txt").exists()


@pytest.mark.parametrize("chemin,code", [(".claude/settings.json", 1), ("notes.txt", 0)])
@pytest.mark.lent
def test_N4_fichier_non_suivi(tmp_path, chemin, code):
    # un fichier non suivi ne compte que dans PROTEGES (.claude/ en fait partie)
    repo, h = make_repo(tmp_path)
    write(repo, chemin, "x\n")
    p = verifier(repo, h)
    assert p.returncode == code, sortie(p)
    if code == 1:
        assert chemin in p.stdout.splitlines()


# ---------- O : référence automatique ----------

@pytest.mark.lent
def test_O1_reference_automatique(tmp_path):
    repo, _ = make_repo(tmp_path)
    write(repo, "tests/test_autre.py", "def test_autre():\n    pass\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: deux")
    dernier = git(repo, "rev-parse", "HEAD")
    write(repo, "src/x.py", "X = 2\n")
    git(repo, "commit", "-q", "-am", "feat: x")
    p = verifier(repo)  # sans argument
    assert p.returncode == 0, sortie(p)
    assert dernier[:7] in p.stderr  # la référence retenue est annoncée sur stderr
    assert (repo / "resultat-tests.txt").exists()


@pytest.mark.lent
def test_O2_aucun_commit_tests(tmp_path):
    repo = tmp_path / "depot"
    repo.mkdir()
    git(repo, "init", "-q")
    write(repo, "src/x.py", "X = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "feat: x")
    p = verifier(repo)
    assert p.returncode == 2, sortie(p)
    assert "aucun commit « tests: »" in sortie(p)
    assert not (repo / "resultat-tests.txt").exists()


# ---------- O3 : installateur ----------

@pytest.mark.lent
def test_O3_installe_le_hook(tmp_path):
    repo = make_hook_repo(tmp_path)
    hook = repo / ".git" / "hooks" / "commit-msg"
    data = hook.read_bytes()
    assert data.startswith(b"#!/bin/sh\n")
    assert b"\r" not in data  # LF seuls : un \r casse sh
    texte = data.decode("utf-8")
    assert texte.splitlines()[1] == "# installe par scripts/installer_hook.py"
    assert "scripts/verifier.py" in texte and "--sans-reseau" in texte
    assert Path(sys.executable).as_posix() in texte  # interpréteur absolu, pas le PATH


@pytest.mark.lent
def test_O3_relance_remplace_proprement(tmp_path):
    repo = make_hook_repo(tmp_path)
    hook = repo / ".git" / "hooks" / "commit-msg"
    original = hook.read_bytes()
    hook.write_bytes(original + b"\necho corrompu\n")
    p = installer(repo)
    assert p.returncode == 0, sortie(p)
    assert hook.read_bytes() == original
    assert not (repo / ".git" / "hooks" / "commit-msg.avant-installation").exists()


@pytest.mark.lent
def test_O3_hook_etranger_sauvegarde(tmp_path):
    repo = make_hook_repo(tmp_path, install=False)
    hook = repo / ".git" / "hooks" / "commit-msg"
    hook.write_bytes(b"#!/bin/sh\necho etranger\n")
    p = installer(repo)
    assert p.returncode == 0, sortie(p)
    assert b"etranger" in (repo / ".git" / "hooks" / "commit-msg.avant-installation").read_bytes()
    assert b"etranger" not in hook.read_bytes()


@pytest.mark.lent
def test_O3_hors_depot_git(tmp_path):
    d = tmp_path / "pas_git"
    d.mkdir()
    p = installer(d)
    assert p.returncode == 2
    assert "git" in sortie(p).lower()


# ---------- O4 : le hook en situation ----------

@pytest.mark.lent
def test_O4_feat_qui_casse_un_test_est_refuse(tmp_path):
    repo = make_hook_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "src/x.py", "X = 2\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "feat: casse")
    assert p.returncode != 0, sortie(p)
    assert "failed" in sortie(p).lower()  # la sortie de pytest est affichée
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
def test_O4_feat_correct_est_accepte(tmp_path):
    repo = make_hook_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "src/x.py", "X = 1\nY = 2\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "feat: ok")
    assert p.returncode == 0, sortie(p)
    assert git(repo, "rev-parse", "HEAD") != avant


@pytest.mark.lent
def test_O4_feat_touchant_gitignore_est_refuse(tmp_path):
    repo = make_hook_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\n*.tmp\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "feat: gitignore")
    assert p.returncode != 0, sortie(p)
    assert ".gitignore" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
def test_O4_commit_tests_rouge_est_accepte(tmp_path):
    repo = make_hook_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_ok.py", "def test_ko():\n    assert False\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: rouge")
    assert p.returncode == 0, sortie(p)
    assert git(repo, "rev-parse", "HEAD") != avant


# ---------- O6 : modifications non indexées ----------

@pytest.mark.lent
def test_O6_feat_correct_avec_modification_non_indexee_est_refuse(tmp_path):
    repo = make_hook_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "src/x.py", "X = 1\nY = 2\n")
    git(repo, "add", "src/x.py")  # le commit lui-même est correct
    write(repo, "README.md", "# modifié, non indexé\n")  # fichier suivi, dans AUTORISES
    p = git_raw(repo, "commit", "-m", "feat: ok")
    assert p.returncode != 0, sortie(p)
    assert "indexe ou git stash" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


# ---------- P : .claude/ ----------

def test_P1_settings_interdit_no_verify():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    deny = settings["permissions"]["deny"]
    assert "Bash(git commit --no-verify:*)" in deny
    assert "Bash(git commit -n:*)" in deny
