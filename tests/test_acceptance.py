"""Critères d'acceptation V1. Un mini-thème par critère dans tests/fixtures/."""
import re

import pytest

KEYS = {"fichier", "ligne", "url_ou_signature", "traceur", "statut"}
NC = "[non conditionné]"
C = "[conditionné]"


def findings(res):
    return res.json()["trouvailles"]


# ---------- A : détection ----------

def test_A1_gtag_src_non_conditionne(run, fx):
    res = run(fx("a1_gtag_src"))
    assert res.code == 1
    assert re.search(r"layout/theme\.liquid:4\b.*GA4.*\[non conditionné\]", res.out), res.out


def test_A2_script_tag_url_externe(run, fx):
    res = run(fx("a2_script_tag"))
    assert res.code == 1
    assert re.search(r"snippets/vendor\.liquid:1\b.*tiers non identifié.*\[non conditionné\]", res.out), res.out
    assert "cdn.exemple.com/x.js" in res.out


A3 = [
    ("fbq", "fbq(", "Meta Pixel"),
    ("gtag", "gtag(", "GA4"),
    ("gtm", "GTM-", "GTM"),
    ("ttq", "ttq.", "TikTok"),
    ("hj", "static.hotjar.com", "Hotjar"),
    ("clarity", "clarity.ms/tag", "Clarity"),
]


@pytest.mark.parametrize("name,signature,tracker", A3)
def test_A3_signature_inline(run, fx, name, signature, tracker):
    res = run(fx(f"a3_{name}"))
    assert res.code == 1
    assert tracker in res.out and NC in res.out, res.out
    res = run(fx(f"a3_{name}"), "--json")
    f = findings(res)
    assert len(f) == 1, f
    assert f[0]["traceur"] == tracker
    assert f[0]["url_ou_signature"] == signature
    assert f[0]["statut"] == "non_conditionne"
    assert f[0]["fichier"] == "layout/theme.liquid"


def test_A4_json_valide_et_complet(run, fx):
    res = run(fx("a1_gtag_src"), "--json")
    assert res.code == 1
    data = res.json()
    assert data["code_sortie"] == 1
    assert data["non_analyses"] == []
    assert len(data["trouvailles"]) == 1
    f = data["trouvailles"][0]
    assert set(f) == KEYS
    assert f == {
        "fichier": "layout/theme.liquid",
        "ligne": 4,
        "url_ou_signature": "https://www.googletagmanager.com/gtag/js?id=G-X",
        "traceur": "GA4",
        "statut": "non_conditionne",
    }
    for name, _, _ in A3:
        for item in findings(run(fx(f"a3_{name}"), "--json")):
            assert set(item) == KEYS


# ---------- B : conditionné / rien à signaler ----------

def test_B1_appel_privacy_avant_signature(run, fx):
    res = run(fx("b1_privacy_call"))
    assert res.code == 0, res.out
    assert C in res.out and NC not in res.out
    f = findings(run(fx("b1_privacy_call"), "--json"))
    assert len(f) == 1 and f[0]["traceur"] == "GA4" and f[0]["statut"] == "conditionne"


def test_B1bis_signature_avant_appel(run, fx):
    res = run(fx("b1bis_gtag_before"))
    assert res.code == 1
    assert NC in res.out
    f = findings(run(fx("b1bis_gtag_before"), "--json"))
    assert len(f) == 1 and f[0]["traceur"] == "GA4" and f[0]["statut"] == "non_conditionne"


def test_B1ter_appel_dans_un_autre_bloc(run, fx):
    res = run(fx("b1ter_other_block"))
    assert res.code == 1
    assert NC in res.out
    f = findings(run(fx("b1ter_other_block"), "--json"))
    assert len(f) == 1 and f[0]["traceur"] == "GA4" and f[0]["statut"] == "non_conditionne"


@pytest.mark.parametrize("name", ["b2_cmp_plain", "b2_cmp_category"])
def test_B2_text_plain_avec_cmp(run, fx, name):
    res = run(fx(name))
    assert res.code == 0, res.out
    assert C in res.out and NC not in res.out
    f = findings(run(fx(name), "--json"))
    assert f and all(i["statut"] == "conditionne" for i in f)


def test_B2bis_text_plain_sans_attribut_cmp(run, fx):
    res = run(fx("b2bis_plain_no_cmp"))
    assert res.code == 1
    assert NC in res.out


def test_B3_scripts_shopify_uniquement(run, fx):
    res = run(fx("b3_shopify_only"))
    assert res.code == 0, res.out
    assert "aucun script tiers détecté" in res.out
    assert findings(run(fx("b3_shopify_only"), "--json")) == []


def test_B4_inline_sans_signature(run, fx):
    res = run(fx("b4_inline_no_sig"), "--json")
    assert res.code == 0
    assert res.json()["trouvailles"] == []


def test_B5_elsif_else_unless_if_non_conditionnes(run, fx):
    res = run(fx("b5_else_elsif_unless"), "--json")
    assert res.code == 1
    f = res.json()["trouvailles"]
    assert sorted(i["fichier"] for i in f) == [
        "snippets/in_else.liquid",
        "snippets/in_elsif.liquid",
        "snippets/in_if.liquid",
        "snippets/in_unless.liquid",
    ]
    assert all(i["traceur"] == "Meta Pixel" and i["statut"] == "non_conditionne" for i in f)


# ---------- C : analyse impossible ou incomplète ----------

def assert_never_clean(res):
    assert "aucun script tiers détecté" not in res.out


def test_C1_chemin_inexistant(run, tmp_path):
    res = run(tmp_path / "nope")
    assert res.code == 2
    assert "n'existe pas" in res.out
    assert_never_clean(res)


def test_C2_pas_de_theme_liquid(run, fx):
    res = run(fx("c2_no_theme_liquid"))
    assert res.code == 2
    assert "ce n'est pas un thème Shopify" in res.out
    assert_never_clean(res)


def test_C3_aucun_liquid(run, fx):
    res = run(fx("c3_no_liquid"))
    assert res.code == 2
    msg = "aucun fichier .liquid trouvé dans layout/, sections/, snippets/, templates/"
    assert res.stderr.strip() == f"erreur : {msg}", res.out
    assert run(fx("c3_no_liquid"), "--json").json()["erreur"] == msg
    assert_never_clean(res)


def test_C4_encodage_invalide(run, fx):
    res = run(fx("c4_bad_encoding"))
    assert res.code == 2
    assert "snippets/broken.liquid" in res.out
    assert "non analysé" in res.out.lower()
    assert re.search(r"layout/theme\.liquid:4\b.*GA4", res.out), res.out  # les autres sont analysés
    data = run(fx("c4_bad_encoding"), "--json").json()
    assert [n["fichier"] for n in data["non_analyses"]] == ["snippets/broken.liquid"]
    assert data["non_analyses"][0]["raison"]
    assert data["code_sortie"] == 2


def test_C5_if_non_ferme(run, fx):
    res = run(fx("c5_unclosed_if"))
    assert res.code == 2
    assert "snippets/unclosed.liquid" in res.out
    assert "non analysé" in res.out.lower()
    assert_never_clean(res)
    data = run(fx("c5_unclosed_if"), "--json").json()
    assert [n["fichier"] for n in data["non_analyses"]] == ["snippets/unclosed.liquid"]
    assert data["trouvailles"] == []


# ---------- L : limite assumée ----------

def test_L1_render_non_suivi_faux_positif_connu(run, fx):
    res = run(fx("l1_render_not_followed"), "--json")
    assert res.code == 1
    f = res.json()["trouvailles"]
    assert len(f) == 1
    assert f[0]["fichier"] == "snippets/tracker.liquid"
    assert f[0]["traceur"] == "Meta Pixel"
    assert f[0]["statut"] == "non_conditionne"


# ---------- Non-régression ----------

def test_le_code_2_prime_sur_le_code_1(run, fx):
    # c4 contient aussi un script non conditionné : le code 2 l'emporte, la trouvaille reste affichée
    res = run(fx("c4_bad_encoding"))
    assert res.code == 2
    assert NC in res.out


def test_sortie_deterministe(run, fx):
    for name in ("b5_else_elsif_unless", "c4_bad_encoding", "a3_gtag"):
        a = run(fx(name)); b = run(fx(name))
        assert a.code in (1, 2) and a.stdout.strip(), a.out  # pas de passage à vide
        assert (a.code, a.stdout, a.stderr) == (b.code, b.stdout, b.stderr)
        a = run(fx(name), "--json"); b = run(fx(name), "--json")
        assert a.stdout == b.stdout
