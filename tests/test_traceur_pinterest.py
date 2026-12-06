"""Traceur Pinterest (source : help.pinterest.com/en/business/article/install-the-base-code)."""
import pytest

SIGNATURE = "s.pinimg.com/ct/core.js"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Pinterest"
    return f[0]


def test_pinterest_1_inline(run, fx):
    res = run(fx("pinterest_1_inline"), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "non_conditionne"


@pytest.mark.parametrize("name", ["pinterest_2_src", "pinterest_4_src_majuscules"])
def test_pinterest_src(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].lower() == "https://" + SIGNATURE
    assert f["statut"] == "non_conditionne"


def test_pinterest_3_consentement_avant_snippet(run, fx):
    res = run(fx("pinterest_3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "conditionne"
