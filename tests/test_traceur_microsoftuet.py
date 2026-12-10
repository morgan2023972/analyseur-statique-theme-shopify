"""Traceur Microsoft UET (issue #2)."""
import pytest

DOMAINE = "bat.bing.com/bat.js"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Microsoft UET"
    return f[0]


def test_uet_1_snippet_inline_officiel(run, fx):
    res = run(fx("uet_1_inline"), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == DOMAINE
    assert f["statut"] == "non_conditionne"


@pytest.mark.parametrize("name", ["uet_2_src", "uet_4_src_majuscules"])
def test_uet_2_4_src(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].lower() == "//bat.bing.com/bat.js"
    assert f["statut"] == "non_conditionne"


def test_uet_3_consentement_avant_snippet(run, fx):
    res = run(fx("uet_3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == DOMAINE
    assert f["statut"] == "conditionne"
