"""Critères V2.3.2 (GB) : méthode de recherche de source, dans le prompt de factory.yml, le skill ajouter-traceur
(§1) et CLAUDE.md (section usine). Tests de texte, plus l'allowlist et la documentation (README, CLAUDE.md).

Rien de propre à un éditeur : la méthode est générique.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FACTORY = ROOT / ".github" / "workflows" / "factory.yml"
SKILL = ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md"
LIRE = "Bash(python scripts/lire_page.py:*)"
MOTS_CLES = ("pixel", "install", "base code", "manual", "event", "setup")


def lire(chemin):
    return Path(chemin).read_bytes().decode("utf-8")


def section(t, titre):
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def textes():
    return {
        "prompt": lire(FACTORY).split("prompt: |", 1)[1].split("claude_args:", 1)[0],
        "skill": lire(SKILL).split("## 1.", 1)[1].split("## 2.", 1)[0],
        "CLAUDE.md": section(lire(ROOT / "CLAUDE.md"), "Agent dans la CI (usine)"),
    }


OU = ["prompt", "skill", "CLAUDE.md"]


# ---------- GB1 : ordre imposé, mots-clés, seuils ----------

@pytest.mark.parametrize("ou", OU)
def test_GB1_ordre_doc_developpeur_puis_centre_d_aide_puis_liens(ou):
    t = textes()[ou]
    assert re.search(r"documentation développeur.*centre d'aide.*--liens", t, re.S), ou
    assert "ordre" in t


@pytest.mark.parametrize("ou", OU)
def test_GB1_les_six_mots_cles(ou):
    t = textes()[ou].lower()
    debuts = [m.start() for m in re.finditer("base code", t)]
    assert debuts, ou
    assert any(all(k in t[max(0, i - 400):i + 400] for k in MOTS_CLES) for i in debuts), ou


@pytest.mark.parametrize("ou", OU)
def test_GB1_mot_cle_dans_le_texte_du_lien_ou_dans_l_url(ou):
    assert re.search(r"texte du lien[^.\n]{0,60}URL", textes()[ou]), ou


@pytest.mark.parametrize("ou", OU)
def test_GB1_domaine_de_l_editeur_et_pages_officielles_deja_lues(ou):
    t = textes()[ou]
    assert "domaine de l'éditeur" in t
    assert "domaine principal" in t
    assert "pages officielles déjà lues" in t


@pytest.mark.parametrize("ou", OU)
def test_GB1_au_moins_8_pages_dont_3_par_lien(ou):
    t = textes()[ou]
    assert "au moins 8 pages" in t
    assert "au moins 3 atteintes par lien" in t
    assert "au moins 3 pages différentes" not in t and "3 pages essayées" not in t  # anciennes règles remplacées


@pytest.mark.parametrize("ou", OU)
def test_GB1_comptage_page_lue(ou):
    t = textes()[ou]
    assert "page lue" in t
    assert "une seconde fois" in t
    assert "code 2" in t and "page essayée" in t


@pytest.mark.parametrize("ou", OU)
def test_GB1_traceur_invente_bloque_apres_3_recherches(ou):
    t = textes()[ou]
    assert "au moins 3 recherches distinctes" in t
    assert "aucun domaine officiel" in t
    assert "le commentaire cite ces recherches" in t
    assert "règle des 8 pages" in t


# ---------- GB2 : le commentaire bloqué ----------

@pytest.mark.parametrize("ou", OU)
def test_GB2_commentaire_bloque_page_par_page(ou):
    t = textes()[ou]
    for attendu in ("chaque page lue", "provenance", "lien depuis", "raison du rejet", "recherche"):
        assert attendu in t, (ou, attendu)


# ---------- GB3 : --liens couvert par l'allowlist, méthode générique ----------

def test_GB3_allowlist_une_seule_regle_lire_page_qui_couvre_liens():
    t = lire(FACTORY)
    allowed = t.split("--allowedTools", 1)[1].split("--disallowedTools", 1)[0]
    assert allowed.count(LIRE) == 1
    assert allowed.count("lire_page") == 1  # aucune autre règle, aucune règle propre à --liens
    prefixe = LIRE[len("Bash("):-len(":*)")]
    for commande in ("python scripts/lire_page.py https://aide.exemple.com/ --liens",
                     "python scripts/lire_page.py https://aide.exemple.com/ --liens --navigateur",
                     "python scripts/lire_page.py https://aide.exemple.com/ --navigateur --liens"):
        assert commande.startswith(prefixe + " "), commande


@pytest.mark.parametrize("ou", OU)
def test_GB3_consigne_liens_avec_navigateur(ou):
    t = textes()[ou]
    assert "--liens" in t and "--navigateur" in t
    assert re.search(r"--liens[^\n]{0,200}--navigateur|--navigateur[^\n]{0,200}--liens", t), ou


@pytest.mark.parametrize("ou", ["prompt", "skill", "CLAUDE.md"])
def test_GB3_rien_de_propre_a_un_editeur(ou):
    assert "reddit" not in textes()[ou].lower()


def test_GB3_rien_de_propre_a_un_editeur_ailleurs():
    assert "reddit" not in lire(SKILL).lower()
    assert "reddit" not in lire(ROOT / "CLAUDE.md").lower()
    assert "reddit" not in lire(ROOT / "scripts" / "lire_page.py").lower()
    assert "reddit" not in lire(FACTORY).lower()


# ---------- README et CLAUDE.md (verts au commit feat) ----------

def test_V232_readme_usine():
    usine = section(lire(ROOT / "README.md"), "Usine (issue → PR)")
    for attendu in ("--liens", "8 pages", "provenance", "URL<TAB>texte"):
        assert attendu in usine, attendu


def test_V232_readme_limites_connues():
    limites = section(lire(ROOT / "README.md"), "Limites connues")
    for attendu in ("--liens", "mot-clé", "non imposé"):
        assert attendu in limites, attendu


def test_V232_claude_md_usine():
    s = textes()["CLAUDE.md"]
    for attendu in ("--liens", "8 pages", "provenance"):
        assert attendu in s, attendu
