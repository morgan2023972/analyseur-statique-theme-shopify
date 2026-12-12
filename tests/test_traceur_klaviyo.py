"""Traceur Klaviyo (onsite JS) : source https://developers.klaviyo.com/en/docs/javascript_api"""
import pytest

DOMAINE = "static.klaviyo.com"


def _une(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Klaviyo"
    return f[0]


@pytest.mark.parametrize("name", ["klaviyo_1_inline", "klaviyo_2_src", "klaviyo_4_src_majuscules"])
def test_klaviyo_src_non_conditionne(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une(res)
    assert f["url_ou_signature"].lower().startswith("//static.klaviyo.com/onsite/js/")
    assert f["statut"] == "non_conditionne"


def test_klaviyo_consentement_avant_snippet(run, fx):
    res = run(fx("klaviyo_3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une(res)
    assert f["url_ou_signature"] == DOMAINE
    assert f["statut"] == "conditionne"
