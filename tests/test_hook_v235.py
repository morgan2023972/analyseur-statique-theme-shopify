"""Critères V2.3.5 (JB2, JB2bis) : le hook et les mots-clés de fermeture GitHub.

JB2 : la sortie pytest que « tests: ajouter <Traceur> » recopie dans le message est neutralisée : le « # » qui suit un
mot-clé de fermeture devient « ＃ » (U+FF03). JB2bis : le hook commit-msg refuse TOUT message (quel que soit le
préfixe) qui contient un mot-clé de fermeture suivi de #n ou propriétaire/dépôt#n (n différent de 0 et de 99999).

Les tests lancent le VRAI hook (dépôt temporaire, scripts/ copié, hook installé), comme test_recette_v16 (T2).
Aucune chaîne « mot-clé + dièse + numéro » n'est écrite en clair ici (JB1) : elles sont construites à l'exécution.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

from test_recette_v16 import ROUGE, make_t2_repo
from test_verifier import git, write
from test_verifier_v14 import git_raw, sortie

DIESE = chr(35)
PLEINE = chr(0xFF03)  # dièse pleine chasse
MOTS = ["close", "closes", "closed", "fix", "fixes", "fixed", "resolve", "resolves", "resolved"]
MOT_CLE = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b[ \t]*:?[ \t]*(?:[\w.-]+/[\w.-]+)?" + DIESE + r"\d",
                     re.I)


def message(repo):
    """Message du dernier commit, lu en UTF-8 (le « ＃ » pleine chasse ne passe pas par l'encodage local)."""
    return git_raw(repo, "log", "-1", "--format=%B").stdout


def ref(mot, n="18", sep=" "):
    return f"{mot}{sep}{DIESE}{n}"


def variantes():
    """Chaque forme que GitHub reconnaît comme fermeture, avec un vrai numéro."""
    formes = [ref(m) for m in MOTS] + [ref(m.capitalize()) for m in MOTS] + [ref(m.upper()) for m in MOTS]
    formes += [ref("Fixes", sep=": "), ref("Closes", sep=":"), ref("Resolves", sep="   "), ref("closes", sep="\t"),
               f"Closes owner/repo{DIESE}18", f"fixes some-org/some.repo{DIESE}7"]
    return formes


# ---------- JB2 : la sortie recopiée par « tests: ajouter » est neutralisée ----------

def test_JB2_helper_variantes_construites_a_l_execution():
    assert all(MOT_CLE.search(v) for v in variantes())
    assert not MOT_CLE.search(f"issue {DIESE}18")


@pytest.mark.lent
def test_JB2_la_sortie_pytest_recopiee_est_neutralisee(tmp_path):
    repo = make_t2_repo(tmp_path)
    lignes = variantes() + [f"voir l'issue {DIESE}18", f"PR {DIESE}7 et {DIESE}12"]
    test = (f"LIGNES = {lignes!r}\n\n\n"
            "def test_ko():\n"
            '    assert False, "\\n".join(LIGNES)\n')
    write(repo, "tests/test_traceur_foo.py", test)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode == 0, sortie(p)
    m = message(repo)
    assert m.startswith("tests: ajouter Foo")
    assert "1 failed" in m and "AssertionError" in m
    assert not MOT_CLE.search(m), [l for l in m.splitlines() if MOT_CLE.search(l)]
    assert f"Closes {PLEINE}18" in m and f"closes {PLEINE}18" in m and f"fixes some-org/some.repo{PLEINE}7" in m
    assert m.count(PLEINE) >= len(lignes) - 2  # une neutralisation par variante (au moins)
    assert f"voir l'issue {DIESE}18" in m  # un numéro sans mot-clé reste intact
    assert f"PR {DIESE}7 et {DIESE}12" in m


@pytest.mark.lent
def test_JB2_le_message_est_ecrit_en_utf_8(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_foo.py", f"def test_ko():\n    raise AssertionError({ref('Closes')!r})\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode == 0, sortie(p)
    brut = subprocess.run(["git", "log", "-1", "--format=%B"], cwd=str(repo), capture_output=True).stdout
    assert f"Closes {PLEINE}18".encode("utf-8") in brut  # octets UTF-8 de U+FF03 : EF BC 83
    assert b"\xef\xbc\x83" in brut


@pytest.mark.lent
def test_JB2_un_traceur_deja_rouge_sans_mot_cle_est_inchange(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_foo.py", ROUGE)
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode == 0, sortie(p)
    m = message(repo)
    assert "assert 1 == 2" in m and "1 failed" in m and PLEINE not in m


# ---------- JB2bis : le hook commit-msg refuse un message avec mot-clé de fermeture ----------

def commit(repo, *messages):
    args = []
    for m in messages:
        args += ["-m", m]
    return git_raw(repo, "commit", *args)


@pytest.mark.lent
def test_JB2bis_commit_tests_ecrit_a_la_main_avec_vrai_numero_refuse(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_autre.py", "def test_x():\n    pass\n")
    git(repo, "add", "-A")
    p = commit(repo, "tests: critères Z", f"Sortie : --body \"{ref('Closes')}\"")
    assert p.returncode != 0, sortie(p)
    assert "refusé" in sortie(p) and "mot-clé de fermeture" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
@pytest.mark.parametrize("numero", ["99999", "0"])
def test_JB2bis_numeros_de_test_99999_et_0_passent(tmp_path, numero):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_autre.py", "def test_x():\n    pass\n")
    git(repo, "add", "-A")
    p = commit(repo, "tests: critères Z", f"Sortie : --body \"{ref('Closes', numero)}\"")
    assert p.returncode == 0, sortie(p)
    assert ref("Closes", numero) in message(repo)


@pytest.mark.lent
@pytest.mark.parametrize("sujet", [
    "feat: V9 {ref}",
    "fix: {ref}",
    "chore: nettoyage {ref}",
    "autre chose sans préfixe {ref}",
    "tests: outillage V9 {ref}",
])
def test_JB2bis_quel_que_soit_le_prefixe(tmp_path, sujet):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "src/x.py", "X = 2\n")
    git(repo, "add", "-A")
    p = commit(repo, sujet.format(ref=ref("Closes")))
    assert p.returncode != 0, sortie(p)
    assert "mot-clé de fermeture" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
@pytest.mark.parametrize("forme", [
    ref("fixes", sep=": "), ref("RESOLVED"), ref("closed", sep="  "), f"Resolves owner/repo{DIESE}7",
    "corrige, " + ref("Fixes"),
])
def test_JB2bis_toutes_les_formes_de_github_sont_refusees(tmp_path, forme):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_autre.py", "def test_x():\n    pass\n")
    git(repo, "add", "-A")
    p = commit(repo, "tests: critères Z", f"corps : {forme}")
    assert p.returncode != 0, (forme, sortie(p))
    assert git(repo, "rev-parse", "HEAD") == avant


@pytest.mark.lent
def test_JB2bis_numero_sans_mot_cle_ou_mot_proche_passent(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_autre.py", "def test_x():\n    pass\n")
    git(repo, "add", "-A")
    corps = f"voir l'issue {DIESE}18, prefix {DIESE}3, suffixes {DIESE}4, fixed-width {DIESE}5"
    p = commit(repo, "tests: critères Z", corps)
    assert p.returncode == 0, sortie(p)
    assert corps in message(repo)


@pytest.mark.lent
def test_JB2bis_le_refus_cite_la_ligne_fautive(tmp_path):
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_autre.py", "def test_x():\n    pass\n")
    git(repo, "add", "-A")
    p = commit(repo, "tests: critères Z", "ligne sans souci", f"ligne fautive {ref('Closes')} ici")
    assert p.returncode != 0
    assert ref("Closes") in sortie(p)  # le message de refus montre la chaîne à corriger


@pytest.mark.lent
def test_JB2bis_apres_neutralisation_un_traceur_rouge_passe_encore(tmp_path):
    # la neutralisation s'applique avant le contrôle : « tests: ajouter » avec un « Closes #n » dans la sortie n'est pas refusé
    repo = make_t2_repo(tmp_path)
    write(repo, "tests/test_traceur_foo.py", f"def test_ko():\n    raise AssertionError({ref('Closes')!r})\n")
    git(repo, "add", "-A")
    p = git_raw(repo, "commit", "-m", "tests: ajouter Foo")
    assert p.returncode == 0, sortie(p)
    assert not MOT_CLE.search(message(repo))


@pytest.mark.lent
def test_JB2bis_message_ecrit_a_la_main_pour_tests_ajouter_refuse(tmp_path):
    repo = make_t2_repo(tmp_path)
    avant = git(repo, "rev-parse", "HEAD")
    write(repo, "tests/test_traceur_foo.py", ROUGE)
    git(repo, "add", "-A")
    p = commit(repo, "tests: ajouter Foo", f"note : {ref('Closes')}")
    assert p.returncode != 0, sortie(p)
    assert "mot-clé de fermeture" in sortie(p)
    assert git(repo, "rev-parse", "HEAD") == avant
