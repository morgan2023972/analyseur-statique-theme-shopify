"""Traceur Criteo OneTag : source officielle developers.criteo.com (OneTag for Retail Media Onsite, date non affichée)."""
import pytest

SIGNATURE = "dynamic.criteo.com/js/ld/ld.js"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Criteo OneTag"
    return f[0]


@pytest.mark.parametrize("name", ["criteoonetag_1_inline", "criteoonetag_2_src", "criteoonetag_4_src_majuscules"])
def test_criteo_src(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].lower().startswith("//dynamic.criteo.com/js/ld/ld.js")
    assert f["statut"] == "non_conditionne"


def test_criteo_3_consentement_avant_snippet(run, fx):
    res = run(fx("criteoonetag_3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "conditionne"
