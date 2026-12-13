"""Critères V2.3.5 : rejeu sans mémoire (JA), aucun vrai numéro d'issue avec un mot-clé de fermeture (JB1, JB3).

JA : tests de texte sur le prompt de factory.yml, le skill ajouter-traceur (§1) et CLAUDE.md (section usine).
JB1 : aucun fichier de tests/ ne contient un mot-clé de fermeture GitHub suivi d'un numéro autre que 0 ou 99999.
JB3 : la PR de l'usine garde son « Closes #n » réel dans pr-body.md ; aucun message de commit n'en porte.
Rien de propre à un éditeur. Aucune chaîne « mot-clé + dièse + numéro » en clair dans ce fichier : le dièse est
une constante, pour que JB1 passe sur ce fichier lui-même.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
FACTORY = ROOT / ".github" / "workflows" / "factory.yml"
SKILL = ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md"
EDITEURS = ("reddit", "taboola", "twitter", "tiktok", "klaviyo", "snapchat", "pinterest", "quora", "criteo")
DIESE = chr(35)
AUTORISES = {"0", "99999"}
FERMETURE = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b[ \t]*:?[ \t]*" + DIESE + r"[ \t]*(\d+)", re.I)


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


def textes_usine():
    return {
        "prompt": prompt(),
        "skill": skill_entre("## 1.", "## 2."),
        "CLAUDE.md": section(lire(ROOT / "CLAUDE.md"), "Agent dans la CI (usine)"),
    }


OU = ["prompt", "skill", "CLAUDE.md"]


# ---------- JA : rejeu sans mémoire ----------

@pytest.mark.parametrize("ou", OU)
def test_JA1_un_commentaire_bloque_precedent_n_est_pas_une_preuve(ou):
    t = textes_usine()[ou]
    assert "commentaire précédent" in t
    assert "n'est pas une preuve" in t
    assert "toute la méthode de recherche" in t
    assert "bloqué" in t


@pytest.mark.parametrize("ou", OU)
def test_JA2_relire_chaque_url_en_echec_avec_l_outil_actuel(ou):
    t = textes_usine()[ou]
    assert re.search(r"\b[Rr]el(?:is|ire)\b", t), "consigne de relecture absente"
    assert "code ≠ 0" in t
    assert "outil actuel" in t
    assert "blocage précédent" in t
    assert "résultat de cette relecture" in t


@pytest.mark.parametrize("ou", OU)
def test_JA3_page_relue_en_echec_reste_listee_et_regle_des_8_pages(ou):
    t = textes_usine()[ou]
    assert "nouveau code" in t and "sa raison" in t
    assert "règle des 8 pages" in t


@pytest.mark.parametrize("ou", OU)
def test_JA4_aucun_nom_d_editeur(ou):
    t = textes_usine()[ou].lower()
    for nom in EDITEURS:
        assert nom not in t, (ou, nom)


# ---------- JB1 : aucun vrai numéro d'issue avec un mot-clé de fermeture dans tests/ ----------

def test_JB1_aucun_mot_cle_de_fermeture_avec_un_vrai_numero_dans_tests():
    fautes = []
    n_fichiers = 0
    for f in sorted(TESTS.rglob("*")):
        if not f.is_file() or "__pycache__" in f.parts or f.suffix == ".pyc":
            continue
        try:
            texte = f.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue  # fichier binaire
        n_fichiers += 1
        for i, ligne in enumerate(texte.splitlines(), 1):
            for m in FERMETURE.finditer(ligne):
                if m.group(1) not in AUTORISES:
                    fautes.append(f"{f.relative_to(ROOT).as_posix()}:{i} : {m.group(0)}")
    assert n_fichiers > 50, n_fichiers  # le parcours a bien lu tests/
    assert fautes == [], "\n".join(fautes)


@pytest.mark.parametrize("texte,faute", [
    ("Closes " + DIESE + "18", True), ("closes" + DIESE + "7", True), ("FIXED: " + DIESE + "3", True),
    ("Resolves  " + DIESE + " 4", True), ("fix " + DIESE + "99998", True),
    ("Closes " + DIESE + "99999", False), ("close " + DIESE + "0", False),
    ("issue " + DIESE + "18", False), ("prefix " + DIESE + "5", False), ("closes " + DIESE + "${{ n }}", False),
])
def test_JB1_le_motif_du_controle(texte, faute):
    trouve = [m for m in FERMETURE.finditer(texte) if m.group(1) not in AUTORISES]
    assert bool(trouve) is faute, texte


# ---------- JB3 : « Closes #n » seulement dans pr-body.md ----------

@pytest.mark.parametrize("ou", OU)
def test_JB3_closes_seulement_dans_pr_body_aucun_message_de_commit(ou):
    t = textes_usine()[ou]
    assert "message de commit" in t
    assert "mot-clé de fermeture" in t
    assert "pr-body.md" in t
    assert re.search(r"(?:Aucun|aucun|jamais)[^.\n]{0,80}message de commit[^.\n]{0,160}mot-clé de fermeture|"
                     r"message de commit[^.\n]{0,160}(?:jamais|aucun)[^.\n]{0,80}mot-clé de fermeture", t), t


def test_JB3_le_prompt_garde_closes_n_dans_le_corps_de_la_pr():
    p = prompt()
    assert "Closes " + DIESE + "${{ github.event.issue.number }}" in p
    assert p.index("pr-body.md") < p.index("Closes " + DIESE + "${{")
    assert p.index("gh pr create") < p.index("Closes " + DIESE + "${{") < p.index("gh pr merge")


def test_JB3_le_workflow_garde_closes_n_pour_la_pr():
    assert "Closes " + DIESE + "${{ github.event.issue.number }}" in lire(FACTORY)


def test_JB3_skill_compte_rendu_closes_dans_pr_body():
    s = skill_entre("## 6.")
    assert "pr-body.md" in s and "mot-clé de fermeture" in s and "message de commit" in s


# ---------- règle de méthode (CLAUDE.md, hors section usine) ----------

def test_JB2_claude_md_regle_de_methode_messages_de_commit():
    claude = lire(ROOT / "CLAUDE.md")
    avant_usine = claude.split("\n## Agent dans la CI (usine)\n", 1)[0]
    assert "mot-clé de fermeture" in avant_usine
    assert "message de commit" in avant_usine
    assert "ferme l'issue" in avant_usine or "fermerait l'issue" in avant_usine
    assert "hook" in avant_usine and "refuse" in avant_usine
    assert "99999" in avant_usine  # numéro de test autorisé


# ---------- documentation (verte au commit feat) ----------

def test_V235_readme_usine():
    usine = section(lire(ROOT / "README.md"), "Usine (issue → PR)")
    for attendu in ("Rejeu", "commentaire précédent", "mot-clé de fermeture", "＃", "99999", "message de commit"):
        assert attendu in usine, attendu


def test_V235_readme_limites_connues():
    limites = section(lire(ROOT / "README.md"), "Limites connues")
    assert "mot-clé de fermeture" in limites
    assert "non imposé" in limites
    assert "rejeu" in limites.lower()


def test_V235_claude_md_usine():
    s = textes_usine()["CLAUDE.md"]
    for attendu in ("commentaire précédent", "mot-clé de fermeture", "pr-body.md"):
        assert attendu in s, attendu
