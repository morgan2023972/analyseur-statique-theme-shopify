"""Traceur Taboola Pixel : source officielle developers.taboola.com (Add the base pixel manually, date non affichée)."""
import pytest

SIGNATURE = "cdn.taboola.com/libtrc/unip/"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Taboola Pixel"
    return f[0]


def test_taboola_1_snippet_inline_officiel(run, fx):
    res = run(fx("taboola_1_inline"), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "non_conditionne"


@pytest.mark.parametrize("name", ["taboola_2_src", "taboola_4_src_majuscules"])
def test_taboola_2_4_src(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].lower().startswith("//cdn.taboola.com/libtrc/unip/")
    assert f["statut"] == "non_conditionne"


def test_taboola_3_consentement_avant_snippet(run, fx):
    res = run(fx("taboola_3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "conditionne"
