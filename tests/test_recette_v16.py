"""Critères V1.6 : T1 (tableau des sources officielles), T2 (hook « tests: ajouter <X> »)."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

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


# Traceurs sans documentation publique : la mention exacte remplace l'URL (liste fermée).
EXCEPTIONS_SOURCE = {"Hotjar"}
MENTION = "non publique (compte requis)"


def erreurs_sources(lignes, noms):
    """lignes : {traceur: texte de la colonne source} ; retourne la liste des erreurs."""
    erreurs = []
    for nom in sorted(noms):
        if nom not in lignes:
            erreurs.append(f"{nom} absent du tableau")
            continue
        texte = lignes[nom]
        if re.search(r"https://\S+", texte):
            continue
        if nom in EXCEPTIONS_SOURCE and MENTION in texte:
            continue
        erreurs.append(f"{nom} : ni URL https ni exception autorisée")
    return erreurs


def test_T1_chaque_traceur_a_une_source_https():
    from shopify_consent.detect import SIGNATURES
    rows = {r[0]: " ".join(r[1:]) for r in _lignes_tableau_sources()}
    noms = {nom for nom, _, _ in SIGNATURES}
    assert noms, "SIGNATURES vide"
    assert erreurs_sources(rows, noms) == []


def test_T1_exception_hotjar_avec_mention_exacte():
    assert erreurs_sources({"Hotjar": MENTION}, {"Hotjar"}) == []


def test_T1_hotjar_avec_url_reste_valide():
    assert erreurs_sources({"Hotjar": "https://help.hotjar.com/x"}, {"Hotjar"}) == []


def test_T1_hotjar_sans_rien_ou_mention_alteree_echoue():
    assert erreurs_sources({"Hotjar": ""}, {"Hotjar"})
    assert erreurs_sources({"Hotjar": "Non publique (compte requis)"}, {"Hotjar"})
    assert erreurs_sources({"Hotjar": "non publique"}, {"Hotjar"})


def test_T1_autre_traceur_avec_la_mention_echoue():
    assert erreurs_sources({"GA4": MENTION}, {"GA4"})
    assert erreurs_sources({"Pinterest": MENTION, "Hotjar": MENTION}, {"Pinterest", "Hotjar"}) == [
        "Pinterest : ni URL https ni exception autorisée"]


def test_T1_exceptions_limitees_a_hotjar():
    assert EXCEPTIONS_SOURCE == {"Hotjar"}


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


@pytest.mark.lent
def test_T2_test_rouge_accepte_et_sortie_ajoutee(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_foo.py", ROUGE)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode == 0, sortie(p)
    m = message(repo)
    assert m.startswith("tests: ajouter Foo")
    assert "test_traceur_foo.py" in m and "assert 1 == 2" in m and "1 failed" in m


@pytest.mark.lent
def test_T2_slug_minuscules_sans_espace(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_metapixel.py", ROUGE)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Meta Pixel")
    assert p.returncode == 0, sortie(p)
    assert "1 failed" in message(repo)


@pytest.mark.lent
def test_T2_test_vert_refuse(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_traceur_foo.py", VERT)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert "refusé" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
def test_T2_un_seul_test_vert_suffit_a_refuser(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_traceur_foo.py", ROUGE + "\n" + VERT)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
def test_T2_fichier_absent_refuse(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_autre.py", ROUGE)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert "tests/test_traceur_foo.py" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
def test_T2_erreur_d_import_refusee(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_traceur_foo.py", "import module_inexistant\n\ndef test_x():\n    assert False\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode != 0, sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
def test_T2_autres_commits_tests_inchanges(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_foo.py", VERT)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: outillage")
    assert p.returncode == 0, sortie(p)
    assert message(repo) == "tests: outillage"
