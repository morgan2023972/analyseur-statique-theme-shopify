"""Critères V1.6 : T1 (tableau des sources officielles), T2 (hook « tests: ajouter <X> »)."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from test_verifier import git, write
from test_verifier_v14 import git_raw, installer, sortie

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


# ---------- T1 ----------

def _lignes_tableau_sources():
    texte = (ROOT / "README.md").read_text(encoding="utf-8")
    lignes = texte.splitlines()
    for i, l in enumerate(lignes):
        cellules = [c.strip() for c in l.strip().strip("|").split("|")]
        if l.strip().startswith("|") and cellules[:2] == ["Traceur", "Source officielle"]:
            rows = []
            for suite in lignes[i + 2:]:  # saute la ligne de séparation
                if not suite.strip().startswith("|"):
                    break
                rows.append([c.strip() for c in suite.strip().strip("|").split("|")])
            return rows
    raise AssertionError("tableau « Traceur | Source officielle » absent du README")


def test_T1_chaque_traceur_a_une_source_https():
    from shopify_consent.detect import SIGNATURES
    rows = {r[0]: " ".join(r[1:]) for r in _lignes_tableau_sources()}
    noms = {nom for nom, _, _ in SIGNATURES}
    assert noms, "SIGNATURES vide"
    for nom in sorted(noms):
        assert nom in rows, f"{nom} absent du tableau"
        assert re.search(r"https://\S+", rows[nom]), f"{nom} : pas d'URL https"


# ---------- T2 ----------

ROUGE = "def test_ko():\n    assert 1 == 2\n"
VERT = "def test_ok():\n    pass\n"


def make_t2_repo(tmp_path):
    repo = tmp_path / "depot"
    repo.mkdir()
    git(repo, "init", "-q")
    write(repo, ".gitignore", "__pycache__/\n.pytest_cache/\nresultat-tests.txt\n")
    write(repo, "pyproject.toml", "[project]\nname = 'x'\n")
    write(repo, "README.md", "# x\n")
    write(repo, "src/x.py", "X = 1\n")
    write(repo, "tests/test_base.py", VERT)
    (repo / "scripts").mkdir()
    for f in (ROOT / "scripts").glob("*.py"):
        shutil.copy(f, repo / "scripts" / f.name)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: base")
    p = installer(repo)
    assert p.returncode == 0, sortie(p)
    return repo


def message(repo):
    return git(repo, "log", "-1", "--format=%B")


def test_T2_test_rouge_accepte_et_sortie_ajoutee(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_foo.py", ROUGE)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode == 0, sortie(p)
    m = message(repo)
    assert m.startswith("tests: ajouter Foo")
    assert "test_traceur_foo.py" in m and "assert 1 == 2" in m and "1 failed" in m


def test_T2_slug_minuscules_sans_espace(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_metapixel.py", ROUGE)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Meta Pixel")
    assert p.returncode == 0, sortie(p)
    assert "1 failed" in message(repo)


def test_T2_test_vert_refuse(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_traceur_foo.py", VERT)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert "refusé" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


def test_T2_un_seul_test_vert_suffit_a_refuser(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_traceur_foo.py", ROUGE + "\n" + VERT)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


def test_T2_fichier_absent_refuse(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_autre.py", ROUGE)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert "tests/test_traceur_foo.py" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


def test_T2_erreur_d_import_refusee(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_traceur_foo.py", "import module_inexistant\n\ndef test_x():\n    assert False\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


def test_T2_autres_commits_tests_inchanges(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_foo.py", VERT)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: outillage")
    assert p.returncode == 0, sortie(p)
    assert message(repo) == "tests: outillage"
