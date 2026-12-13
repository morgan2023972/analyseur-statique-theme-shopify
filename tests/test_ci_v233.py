"""Critères V2.3.3 : documentation développeur avant « bloqué » (HA), provenance dans la PR (HB1), nom exact du
fichier de tests (HC1), nettoyage (HD1 : doublon Reddit, HD2 : pas de nombre de traceurs en dur dans le README).

Tests de texte sur le prompt de factory.yml, le skill ajouter-traceur (§0, §1, §6) et CLAUDE.md (section usine).
HC1 confronte les exemples écrits au VRAI hook (scripts/hook_tests_ajouter.py), lancé en sous-processus.
Rien de propre à un éditeur : la méthode est générique.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FACTORY = ROOT / ".github" / "workflows" / "factory.yml"
SKILL = ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md"
HOOK = ROOT / "scripts" / "hook_tests_ajouter.py"
EDITEURS = ("reddit", "taboola", "twitter", "tiktok", "klaviyo", "snapchat", "pinterest")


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


def textes():
    return {
        "prompt": prompt(),
        "skill": skill_entre("## 1.", "## 2."),
        "CLAUDE.md": section(lire(ROOT / "CLAUDE.md"), "Agent dans la CI (usine)"),
    }


OU = ["prompt", "skill", "CLAUDE.md"]


# ---------- HA : documentation développeur avant « bloqué » ----------

@pytest.mark.parametrize("ou", OU)
def test_HA1_doc_developpeur_obligatoire_pour_un_traceur_reel(ou):
    t = textes()[ou]
    assert "traceur réel" in t
    assert "au moins une page de documentation développeur" in t
    assert "provenance" in t and "raison du rejet" in t


@pytest.mark.parametrize("ou", OU)
def test_HA2_toutes_les_pages_refusees_on_essaie_la_doc_developpeur(ou):
    t = textes()[ou]
    assert "toutes les pages lues sont refusées (401/403)" in t
    assert "documentation développeur ou d'API" in t
    assert re.search(r"(suis|suivre) ses liens", t)
    assert "lisible" in t


@pytest.mark.parametrize("ou", OU)
def test_HA2_le_commentaire_distingue_refusees_et_sans_snippet(ou):
    t = textes()[ou]
    assert "refusées (401/403)" in t
    assert "lues sans snippet" in t


@pytest.mark.parametrize("ou", OU)
def test_HA2_les_prefixes_de_domaine_ne_sont_que_des_exemples(ou):
    t = textes()[ou]
    assert "par exemple" in t
    assert "autre domaine" in t  # la doc peut être sur un autre domaine...
    assert "chemin" in t  # ... ou sous un chemin
    # aucun préfixe n'est imposé comme seul possible
    assert not re.search(r"(seulement|uniquement|exclusivement)[^.\n]{0,40}(developers|docs|api)\.", t)


@pytest.mark.parametrize("ou", OU)
def test_HA3_aucun_nom_d_editeur(ou):
    t = textes()[ou].lower()
    for nom in EDITEURS:
        assert nom not in t, (ou, nom)


# ---------- HB1 : l'URL source et sa provenance dans le corps de la PR ----------

def test_HB1_prompt_corps_de_la_pr_source_et_provenance():
    p = prompt()
    corps = p[p.index("gh pr create"):p.index("gh pr merge")]
    for attendu in ("URL", "provenance", "recherche", "lien depuis"):
        assert attendu in corps, attendu


def test_HB1_skill_compte_rendu_source_et_provenance():
    fin = skill_entre("## 6.")
    for attendu in ("provenance", "lien depuis", "recherche"):
        assert attendu in fin, attendu


# ---------- HC1 : le nom du fichier de tests, avant toute écriture, identique à celui du hook ----------

EXEMPLE = re.compile(r"«\s*([^»]+?)\s*»\s*→\s*`tests/test_traceur_([A-Za-z0-9_]+)\.py`")


def exigence_du_hook(tmp_path, nom):
    """Fichier exigé par le vrai hook pour « tests: ajouter <nom> » (dossier vide : le hook refuse en le citant)."""
    message = tmp_path / "message.txt"
    message.write_bytes(f"tests: ajouter {nom}\n".encode("utf-8"))
    r = subprocess.run([sys.executable, str(HOOK), str(message)], cwd=str(tmp_path), capture_output=True)
    assert r.returncode == 1
    m = re.search(r"tests/test_traceur_([A-Za-z0-9_]+)\.py introuvable", r.stderr.decode("utf-8", "replace"))
    assert m, r.stderr
    return m.group(1)


@pytest.mark.parametrize("ou", ["prompt", "skill"])
def test_HC1_regle_de_nommage_exacte(ou):
    t = prompt() if ou == "prompt" else skill_entre("## 0.", "## 1.")
    for attendu in ("test_traceur_<nom>.py", "nom d'affichage complet", "minuscules", "sans espaces",
                    "tests: ajouter", "git mv"):
        assert attendu in t, (ou, attendu)


@pytest.mark.parametrize("ou", ["prompt", "skill"])
def test_HC1_les_exemples_ecrits_sont_ceux_du_hook(tmp_path, ou):
    t = prompt() if ou == "prompt" else skill_entre("## 0.", "## 1.")
    exemples = EXEMPLE.findall(t)
    assert exemples, f"{ou} : aucun exemple « Nom » → `tests/test_traceur_<nom>.py`"
    assert any(re.search(r"\s", nom) for nom, _ in exemples), "un exemple doit avoir un nom en plusieurs mots"
    for nom, ecrit in exemples:
        assert exigence_du_hook(tmp_path, nom) == ecrit, nom


def test_HC1_la_regle_precede_toute_ecriture():
    p = prompt()
    assert "test_traceur_" in p and p.index("test_traceur_") < p.index("outil Write")
    s = lire(SKILL)
    assert "test_traceur_" in s and s.index("test_traceur_") < s.index("## 1.")


def test_HC1_le_hook_applique_bien_la_regle_decrite(tmp_path):
    # garde : minuscules et suppression de TOUS les espaces, nom complet (pas seulement le premier mot)
    assert exigence_du_hook(tmp_path, "Mon  Super   Pixel") == "monsuperpixel"


# ---------- HD : nettoyage ----------

def test_HD1_doublon_reddit_supprime_le_bon_fichier_reste():
    assert not (ROOT / "tests" / "test_traceur_reddit.py").exists()
    assert (ROOT / "tests" / "test_traceur_redditpixel.py").is_file()


NOMBRES = r"(?:\d+|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize)"


def test_HD2_le_readme_n_ecrit_aucun_nombre_de_traceurs_en_dur():
    readme = lire(ROOT / "README.md")
    trouves = re.findall(rf"\b{NOMBRES}\s+traceurs\b", readme, re.I)
    assert trouves == [], trouves


def test_HD2_les_traceurs_du_code_sont_tous_nommes_dans_le_readme():
    code = lire(ROOT / "src" / "shopify_consent" / "detect.py")
    bloc = code.split("SIGNATURES = (", 1)[1].split("\n)\n", 1)[0]
    noms = re.findall(r'\(\s*"([^"]+)"\s*,', bloc)
    assert len(noms) >= 11, noms
    ligne = next(l for l in lire(ROOT / "README.md").splitlines() if l.startswith("Traceurs nommés"))
    for nom in noms:
        assert nom in ligne, nom


# ---------- documentation (verte au commit feat) ----------

def test_V233_readme_usine():
    usine = section(lire(ROOT / "README.md"), "Usine (issue → PR)")
    for attendu in ("documentation développeur", "401/403", "provenance", "test_traceur_"):
        assert attendu in usine, attendu


def test_V233_readme_limites_connues():
    limites = section(lire(ROOT / "README.md"), "Limites connues")
    assert "documentation développeur" in limites and "non imposé" in limites


def test_V233_claude_md_usine():
    s = textes()["CLAUDE.md"]
    for attendu in ("test_traceur_<nom>.py", "corps de la PR", "provenance", "documentation développeur"):
        assert attendu in s, attendu
