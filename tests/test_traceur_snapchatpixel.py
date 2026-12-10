"""Traceur Snapchat Pixel (source : developers.snap.com/marketing-api/Ads-API/snap-pixel)."""
import pytest

SIGNATURE = "sc-static.net/scevent.min.js"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Snapchat Pixel"
    return f[0]


def test_snapchatpixel_1_inline(run, fx):
    res = run(fx("snapchatpixel_1_inline"), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "non_conditionne"


@pytest.mark.parametrize("name", ["snapchatpixel_2_src", "snapchatpixel_4_src_majuscules"])
def test_snapchatpixel_src(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].lower() == "https://" + SIGNATURE
    assert f["statut"] == "non_conditionne"


def test_snapchatpixel_3_consentement_avant_snippet(run, fx):
    res = run(fx("snapchatpixel_3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "conditionne"
