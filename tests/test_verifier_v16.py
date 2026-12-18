"""Critères V1.6 : U1 (xdist), U2 (sortie en direct + fichier), V2 (messages). Dépôts temporaires."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_verifier import GIT_ENV, VERIFIER, git, make_repo, write
from test_verifier_v14 import git_raw, make_hook_repo, sortie

pytestmark = pytest.mark.lent

ROOT = Path(__file__).resolve().parent.parent


def lancer(cwd, *args, env_extra=None, sans=()):
    """verifier.py avec un environnement maîtrisé ; `sans` : variables retirées."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    env.pop("PYTHONPATH", None)
    for k in sans:
        env.pop(k, None)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, str(VERIFIER), *args], cwd=str(cwd),
                          capture_output=True, env=env)


# ---------- U1 : -n auto, sauf dans un worker xdist ----------

def test_U1_parallele_par_defaut(tmp_path):
    repo, h = make_repo(tmp_path)
    p = lancer(repo, h, sans=("PYTEST_XDIST_WORKER",))
    assert p.returncode == 0, p.stdout + p.stderr
    assert b"[gw" in (repo / "resultat-tests.txt").read_bytes()  # lignes -v préfixées par le worker xdist


def test_U1_pas_de_n_auto_dans_un_worker_xdist(tmp_path):
    repo, h = make_repo(tmp_path)
    p = lancer(repo, h, env_extra={"PYTEST_XDIST_WORKER": "gw0"})
    assert p.returncode == 0, p.stdout + p.stderr
    out = (repo / "resultat-tests.txt").read_bytes()
    assert b"1 passed" in out
    assert b"[gw" not in out  # exécution séquentielle : pas de workers imbriqués


# ---------- U2 : sortie en direct ET fichier identique ----------

def test_U2_octets_identiques_au_fichier(tmp_path):
    repo, h = make_repo(tmp_path)
    p = lancer(repo, h)
    assert p.returncode == 0, p.stdout + p.stderr
    assert p.stdout == (repo / "resultat-tests.txt").read_bytes()


def test_U2_sortie_en_direct(tmp_path):
    # Le test du dépôt temporaire n'avance que quand ce test a LU l'en-tête de pytest :
    # si verifier.py bufferisait jusqu'à la fin, l'en-tête n'arriverait jamais à temps (aucun seuil de durée).
    body = (
        "import time\n"
        "from pathlib import Path\n"
        "\n"
        "def test_attend():\n"
        "    for _ in range(600):\n"
        "        if Path('go').exists():\n"
        "            return\n"
        "        time.sleep(0.1)\n"
        "    raise AssertionError('la sortie de pytest n a pas ete affichee en direct')\n"
    )
    repo, h = make_repo(tmp_path, body)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"}
    env.pop("PYTHONPATH", None)
    env.pop("PYTEST_XDIST_WORKER", None)
    proc = subprocess.Popen([sys.executable, str(VERIFIER), h], cwd=str(repo), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        vu = b""
        debut = time.time()
        while b"test session starts" not in vu and time.time() - debut < 45:
            morceau = os.read(proc.stdout.fileno(), 4096)
            if not morceau:
                break
            vu += morceau
        assert b"test session starts" in vu, vu
        assert proc.poll() is None, "la sortie n'est arrivée qu'à la fin du processus"
        (repo / "go").write_text("ok", encoding="utf-8")
    finally:
        (repo / "go").write_text("ok", encoding="utf-8")
        out, _ = proc.communicate(timeout=120)
    assert proc.returncode == 0, vu + out
    assert (vu + out) == (repo / "resultat-tests.txt").read_bytes()


# ---------- V2 : messages ----------

def test_V2_refus_hors_autorises_cite_autorises(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, ".gitignore", "__pycache__/\n*.tmp\n")
    git(repo, "commit", "-q", "-am", "feat: gitignore")
    p = lancer(repo, h)
    texte = (p.stdout + p.stderr).decode("utf-8")
    assert p.returncode == 1, texte
    for autorise in ("src/", "README.md", "CLAUDE.md"):
        assert autorise in texte
    assert ".claude/" not in texte and "pyproject.toml" not in texte  # pas la liste PROTEGES
    assert "protégés" not in texte


def test_V2_dossier_github_est_protege(tmp_path):
    repo, h = make_repo(tmp_path)
    write(repo, ".github/workflows/x.yml", "name: x\n")  # non suivi
    p = lancer(repo, h)
    assert p.returncode == 1, p.stdout + p.stderr
    assert ".github/workflows/x.yml" in p.stdout.decode("utf-8").splitlines()


def test_V2_le_hook_dit_refuse_avec_accent(tmp_path):
    repo = make_hook_repo(tmp_path)
    write(repo, "src/x.py", "X = 2\n")  # casse le test de make_hook_repo
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "feat: casse")
    assert p.returncode != 0, sortie(p)
    assert "refusé" in sortie(p)
    assert "refuse " not in sortie(p).replace("refusé", "")


def test_V2_hook_arbre_sale_dit_refuse_avec_accent(tmp_path):
    repo = make_hook_repo(tmp_path)
    write(repo, "src/x.py", "X = 1\nY = 2\n")
    git(repo, "add", "src/x.py")
    write(repo, "README.md", "# modifié, non indexé\n")
    p = git_raw(repo, "commit", "-m", "feat: ok")
    assert p.returncode != 0, sortie(p)
    assert "refusé" in sortie(p) and "indexe ou git stash" in sortie(p)


# ---------- --rapide : exclut les tests « lent » ----------

TEST_LENT = (
    "import pytest\n"
    "\n"
    "@pytest.mark.lent\n"
    "def test_lent():\n"
    "    assert False\n"
    "\n"
    "@pytest.mark.reseau\n"
    "def test_net():\n"
    "    assert False\n"
    "\n"
    "def test_ok():\n"
    "    pass\n"
)
CONFTEST_MARQUEURS = (
    "def pytest_configure(config):\n"
    "    config.addinivalue_line('markers', 'lent: x')\n"
    "    config.addinivalue_line('markers', 'reseau: x')\n"
)


def _repo_marqueurs(tmp_path):
    repo, h = make_repo(tmp_path, TEST_LENT)
    write(repo, "tests/conftest.py", CONFTEST_MARQUEURS)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: marqueurs")
    return repo, git(repo, "rev-parse", "HEAD")


def test_rapide_exclut_les_tests_lent(tmp_path):
    repo, h = _repo_marqueurs(tmp_path)
    assert lancer(repo, h).returncode == 1  # sans option : tout tourne
    p = lancer(repo, h, "--rapide")
    out = (repo / "resultat-tests.txt").read_text(encoding="utf-8")
    assert "test_net" in out  # --rapide seul n'exclut pas les tests réseau, qui échouent ici
    assert "test_lent" not in out
    assert p.returncode == 1


def test_sans_reseau_et_rapide_se_combinent(tmp_path):
    repo, h = _repo_marqueurs(tmp_path)
    p = lancer(repo, h, "--sans-reseau", "--rapide")
    assert p.returncode == 0, p.stdout + p.stderr
    out = (repo / "resultat-tests.txt").read_text(encoding="utf-8")
    assert "2 deselected" in out and "1 passed" in out


def test_le_hook_lance_le_mode_hook(tmp_path):
    """HA7 (remplace test_le_hook_lance_sans_reseau_et_rapide) : texte installé, puis commits réels."""
    repo = make_hook_repo(tmp_path)
    hook = (repo / ".git" / "hooks" / "commit-msg").read_text(encoding="utf-8")
    assert "scripts/verifier.py --hook" in hook
    assert "--sans-reseau" not in hook and "--rapide" not in hook
    write(repo, "README.md", "# x modifié\n")
    git_raw(repo, "add", "README.md")
    p = git_raw(repo, "commit", "-m", "feat: accepte")
    assert p.returncode == 0, sortie(p)  # test de la série vert : commit accepté
    write(repo, "src/x.py", "X = 3\n")  # le test de la série lit « X = 1 » : rouge
    git_raw(repo, "add", "src/x.py")
    p = git_raw(repo, "commit", "-m", "feat: refuse")
    assert p.returncode == 1, sortie(p)
    assert "commit refusé par scripts/verifier.py" in sortie(p)
    assert "failed" in (repo / "resultat-tests.txt").read_text(encoding="utf-8")
