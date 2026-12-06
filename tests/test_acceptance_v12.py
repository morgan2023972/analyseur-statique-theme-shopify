"""Critères d'acceptation V1.2 : H (casse des signatures)."""


def test_H1_signature_de_code_sensible_a_la_casse(run, fx):
    res = run(fx("h1_gtm_lowercase"), "--json")
    assert res.code == 0, res.stdout
    assert res.json()["trouvailles"] == []


def test_H2_domaine_src_en_majuscules(run, fx):
    res = run(fx("h2_src_uppercase"), "--json")
    assert res.code == 1
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Hotjar"
    assert f[0]["statut"] == "non_conditionne"


def test_H3_GTM_majuscule_non_regression(run, fx):
    res = run(fx("h3_gtm_uppercase"), "--json")
    assert res.code == 1
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "GTM"
    assert f[0]["url_ou_signature"] == "GTM-"
    assert f[0]["statut"] == "non_conditionne"
