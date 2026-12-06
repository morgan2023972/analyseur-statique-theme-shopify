"""Critères d'acceptation V1.2 : J (scripts/verifier.py). Dépôts git temporaires uniquement."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.lent

VERIFIER = Path(__file__).resolve().parent.parent / "scripts" / "verifier.py"
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
}


def git(repo, *args):
    env = {**os.environ, **GIT_ENV}
    p = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stdout + p.stderr
    return p.stdout.strip()


def write(repo, rel, text):
    f = Path(repo) / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8", newline="\n")


def make_repo(tmp_path, test_body="def test_ok():\n    pass\n"):
    """Dépôt temporaire ; retourne (dossier, hash du commit de tests)."""
    repo = tmp_path / "depot"
    repo.mkdir()
    git(repo, "init", "-q")
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\n")
    write(repo, "pyproject.toml", "[project]\nname = 'x'\n")
    write(repo, "scripts/verifier.py", "# placeholder\n")
    write(repo, "src/x.py", "X = 1\n")
    write(repo, "tests/test_ok.py", test_body)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: base")
    return repo, git(repo, "rev-parse", "HEAD")


def verifier(cwd, *args, binary=False):
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    env.pop("PYTHONPATH", None)
    kw = {} if binary else {"text": True, "encoding": "utf-8"}
    return subprocess.run([sys.executable, str(VERIFIER), *args], cwd=str(cwd),
                          capture_output=True, env=env, **kw)


# ---------- J1 : fichiers protégés modifiés ----------

def test_J1_fichier_de_tests_modifie(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, "tests/test_ok.py", "def test_ok():\n    assert True\n")
    git(repo, "commit", "-q", "-am", "modif tests")
    p = verifier(repo, h)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "tests/test_ok.py" in p.stdout.splitlines()
    assert not (repo / "resultat-tests.txt").exists()


def test_J1_fichier_de_tests_non_suivi(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, "tests/test_nouveau.py", "def test_n():\n    pass\n")
    p = verifier(repo, h)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "tests/test_nouveau.py" in p.stdout.splitlines()


def test_J1_pyproject_modifie(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, "pyproject.toml", "[project]\nname = 'y'\n")
    git(repo, "commit", "-q", "-am", "modif pyproject")
    p = verifier(repo, h)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "pyproject.toml" in p.stdout.splitlines()


def test_J1_verifier_modifie(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, "scripts/verifier.py", "# modifié\n")
    p = verifier(repo, h)  # modification non commitée : comptée aussi
    assert p.returncode == 1, p.stdout + p.stderr
    assert "scripts/verifier.py" in p.stdout.splitlines()


def test_J1_fichier_hors_chemins_proteges_ignore(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, "src/x.py", "X = 2\n")
    git(repo, "commit", "-q", "-am", "modif src")
    p = verifier(repo, h)
    assert p.returncode == 0, p.stdout + p.stderr


# ---------- J2 : exécution de pytest ----------

def test_J2_pytest_vert(tmp_path):
    repo, h = make_repo(tmp_path)
    p = verifier(repo, h, binary=True)
    assert p.returncode == 0, p.stdout + p.stderr
    out = (repo / "resultat-tests.txt").read_bytes()
    assert b"1 passed" in out
    assert b"test_ok" in out  # sortie -v
    assert out == p.stdout  # octets affichés = octets du fichier, non retouchés


def test_J2_pytest_rouge(tmp_path):
    repo, h = make_repo(tmp_path, "def test_ko():\n    assert 1 == 2\n")
    p = verifier(repo, h)
    assert p.returncode == 1, p.stdout + p.stderr
    out = (repo / "resultat-tests.txt").read_text(encoding="utf-8")
    assert "1 failed" in out
    assert "assert 1 == 2" in out
    assert out == p.stdout


def test_J2_stderr_dans_le_fichier(tmp_path):
    body = "import sys\n\ndef test_e():\n    print('MARQUEUR_STDERR', file=sys.stderr)\n    assert False\n"
    repo, h = make_repo(tmp_path, body)
    p = verifier(repo, h)
    assert p.returncode == 1
    assert "MARQUEUR_STDERR" in (repo / "resultat-tests.txt").read_text(encoding="utf-8")


def test_J2_option_sans_reseau(tmp_path):
    body = "import pytest\n\n@pytest.mark.reseau\ndef test_net():\n    assert False\n\ndef test_ok():\n    pass\n"
    repo, h = make_repo(tmp_path, body)
    assert verifier(repo, h).returncode == 1
    p = verifier(repo, h, "--sans-reseau")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "1 deselected" in (repo / "resultat-tests.txt").read_text(encoding="utf-8")


# ---------- J3 : erreurs d'usage ----------

def test_J3_hash_inexistant(tmp_path):
    repo, _ = make_repo(tmp_path)
    p = verifier(repo, "0123456789abcdef0123456789abcdef01234567")
    assert p.returncode == 2
    assert "0123456789abcdef" in p.stdout + p.stderr
    assert not (repo / "resultat-tests.txt").exists()


def test_J3_dossier_non_git(tmp_path):
    d = tmp_path / "pas_git"
    d.mkdir()
    p = verifier(d, "HEAD")
    assert p.returncode == 2
    assert "git" in (p.stdout + p.stderr).lower()


# ---------- L1 : la référence doit être un commit « tests: » ----------

def test_L1_reference_non_tests(tmp_path):
    repo, _ = make_repo(tmp_path)
    write(repo, "src/x.py", "X = 2" + chr(10))
    git(repo, "commit", "-q", "-am", "feat: implémentation")
    impl = git(repo, "rev-parse", "HEAD")
    p = verifier(repo, impl)
    assert p.returncode == 2, p.stdout + p.stderr
    assert "tests:" in p.stdout + p.stderr
    assert "feat: implémentation" in p.stdout + p.stderr
    assert not (repo / "resultat-tests.txt").exists()  # pytest n'a pas été lancé
