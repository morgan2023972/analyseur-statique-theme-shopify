"""Traceur Reddit Pixel : source officielle business.reddithelp.com (Manual Conversion Events with the Reddit Pixel)."""
import pytest

SIGNATURE = "redditstatic.com/ads/pixel.js"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Reddit Pixel"
    return f[0]


def test_reddit_1_snippet_inline_officiel(run, fx):
    res = run(fx("reddit_1_inline"), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "non_conditionne"


@pytest.mark.parametrize("name", ["reddit_2_src", "reddit_4_src_majuscules"])
def test_reddit_2_4_src(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].lower().startswith("https://www.redditstatic.com/ads/pixel.js")
    assert f["statut"] == "non_conditionne"


def test_reddit_3_consentement_avant_snippet(run, fx):
    res = run(fx("reddit_3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "conditionne"
