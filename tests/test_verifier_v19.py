"""Critères V1.9, AC2 : `verifier.py --pr BASE` (ordre tests: puis feat:, chemins protégés). Dépôts temporaires."""
import pytest

from test_verifier import git, make_repo, verifier, write

pytestmark = pytest.mark.lent

REGLE = "tests: puis feat:"  # texte attendu dans le message de refus d'ordre (stderr)


def commit(repo, sujet, i):
    """Un commit au sujet donné, qui touche un fichier propre à son type."""
    if sujet.startswith("tests:"):
        write(repo, f"tests/test_n{i}.py", f"def test_n{i}():\n    pass\n")
    elif sujet.startswith("feat:"):
        write(repo, f"src/f{i}.py", f"F{i} = {i}\n")
    else:
        write(repo, "README.md", f"# doc {i}\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", sujet)


def pr(repo, base, sujets):
    for i, s in enumerate(sujets):
        commit(repo, s, i)
    return verifier(repo, "--pr", base)


def sans_resultat(repo):
    return not (repo / "resultat-tests.txt").exists()


# ---------- nominal ----------

@pytest.mark.parametrize("sujets", [
    ["tests: a", "feat: b"],
    ["tests: a", "tests: b", "feat: c"],
    ["tests: a", "feat: b", "feat: c"],
])
def test_AC2_ordre_valide_code_0(tmp_path, sujets):
    repo, base = make_repo(tmp_path)
    p = pr(repo, base, sujets)
    assert p.returncode == 0, p.stdout + p.stderr
    assert not sans_resultat(repo)  # pytest a tourné


# ---------- ordre ----------

@pytest.mark.parametrize("sujets", [
    ["feat: a", "tests: b"],
    ["feat: a"],
    ["tests: a"],
    ["tests: a", "feat: b", "tests: c"],
    ["tests: a", "docs: b", "feat: c"],
    ["fix: a", "tests: b", "feat: c"],
])
def test_AC2_ordre_invalide_code_1(tmp_path, sujets):
    repo, base = make_repo(tmp_path)
    p = pr(repo, base, sujets)
    assert p.returncode == 1, p.stdout + p.stderr
    assert REGLE in p.stderr
    assert sans_resultat(repo)  # pytest ne tourne pas quand une règle échoue


def test_AC2_pr_vide_code_1(tmp_path):
    repo, base = make_repo(tmp_path)
    p = verifier(repo, "--pr", base)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "aucun commit" in p.stderr
    assert sans_resultat(repo)


def test_AC2_commit_de_fusion_refuse(tmp_path):
    repo, base = make_repo(tmp_path)
    branche = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    git(repo, "checkout", "-q", "-b", "cote")
    commit(repo, "tests: cote", 1)
    git(repo, "checkout", "-q", branche)
    commit(repo, "tests: principal", 2)
    git(repo, "merge", "-q", "--no-ff", "-m", "feat: fusion", "cote")
    p = verifier(repo, "--pr", base)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "fusion" in p.stderr
    assert sans_resultat(repo)


# ---------- chemins protégés ----------

@pytest.mark.parametrize("chemin", [
    ".github/workflows/x.yml",
    "scripts/x.py",
    ".claude/x.json",
    "pyproject.toml",
])
def test_AC2_chemin_protege_dans_un_commit_tests(tmp_path, chemin):
    repo, base = make_repo(tmp_path)
    commit(repo, "tests: a", 0)
    write(repo, chemin, "x = 1\n" if chemin.endswith(".py") else "[project]\nname = 'z'\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: touche un chemin protégé")
    commit(repo, "feat: b", 1)
    p = verifier(repo, "--pr", base)
    assert p.returncode == 1, p.stdout + p.stderr
    assert chemin in p.stdout.splitlines()
    assert sans_resultat(repo)


@pytest.mark.parametrize("chemin", [".github/workflows/x.yml", "scripts/x.py", ".claude/x.json"])
def test_AC2_chemin_protege_dans_un_commit_feat(tmp_path, chemin):
    repo, base = make_repo(tmp_path)
    commit(repo, "tests: a", 0)
    write(repo, chemin, "x = 1\n")
    write(repo, "src/g.py", "G = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "feat: touche un chemin protégé")
    p = verifier(repo, "--pr", base)
    assert p.returncode == 1, p.stdout + p.stderr
    assert chemin in p.stdout.splitlines()
    assert sans_resultat(repo)


def test_AC2_tests_modifie_apres_la_reference(tmp_path):
    repo, base = make_repo(tmp_path)
    commit(repo, "tests: a", 0)
    write(repo, "tests/test_ok.py", "def test_ok():\n    assert True\n")
    write(repo, "src/g.py", "G = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "feat: modifie un test")
    p = verifier(repo, "--pr", base)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "tests/test_ok.py" in p.stdout.splitlines()
    assert sans_resultat(repo)


def test_AC2_tests_rouge_apres_ordre_valide_code_1(tmp_path):
    repo, base = make_repo(tmp_path)
    write(repo, "tests/test_rouge.py", "def test_rouge():\n    assert False\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tests: rouge")
    commit(repo, "feat: b", 1)
    p = verifier(repo, "--pr", base)
    assert p.returncode == 1, p.stdout + p.stderr
    assert not sans_resultat(repo)  # l'ordre est bon : pytest a tourné, et il est rouge


# ---------- usage ----------

def test_AC2_base_introuvable_code_2(tmp_path):
    repo, base = make_repo(tmp_path)
    commit(repo, "tests: a", 0)
    p = verifier(repo, "--pr", "0" * 40)
    assert p.returncode == 2, p.stdout + p.stderr
    assert "introuvable" in p.stderr


def test_AC2_pr_avec_commit_tests_positionnel_code_2(tmp_path):
    repo, base = make_repo(tmp_path)
    commit(repo, "tests: a", 0)
    p = verifier(repo, base, "--pr", base)
    assert p.returncode == 2, p.stdout + p.stderr
    assert sans_resultat(repo)
