"""Traceur Pinterest (source : help.pinterest.com/en/business/article/install-the-base-code)."""
import pytest

SIGNATURE = "s.pinimg.com/ct/core.js"


NOSCRIPT_HOTE = "https://ct.pinterest.com/"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Pinterest"
    return f[0]


def _script_et_noscript(res):
    """V2.6 : le snippet officiel complet donne deux trouvailles « Pinterest » : celle du script (signature
    s.pinimg.com/ct/core.js) et celle du pixel <noscript> (ct.pinterest.com), jugées séparément."""
    f = res.json()["trouvailles"]
    assert len(f) == 2, f
    assert all(t["traceur"] == "Pinterest" for t in f)
    script = [t for t in f if t["url_ou_signature"] == SIGNATURE]
    noscript = [t for t in f if t["url_ou_signature"].startswith(NOSCRIPT_HOTE)]
    assert len(script) == 1 and len(noscript) == 1, f
    assert "noscript=1" in noscript[0]["url_ou_signature"]
    assert noscript[0]["statut"] == "non_conditionne"  # toujours, quel que soit le consentement du script
    assert "condition" not in noscript[0]
    return script[0], noscript[0]


def test_pinterest_1_inline(run, fx):
    res = run(fx("pinterest_1_inline"), "--json")
    assert res.code == 1, res.stdout
    script, noscript = _script_et_noscript(res)
    assert script["statut"] == "non_conditionne"
    assert noscript["ligne"] > script["ligne"]


@pytest.mark.parametrize("name", ["pinterest_2_src", "pinterest_4_src_majuscules"])
def test_pinterest_src(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].lower() == "https://" + SIGNATURE
    assert f["statut"] == "non_conditionne"


def test_pinterest_3_consentement_avant_snippet(run, fx):
    res = run(fx("pinterest_3_inline_consent"), "--json")
    assert res.code == 1, res.stdout  # V2.6 : le pixel <noscript> compte pour le code 1
    script, noscript = _script_et_noscript(res)
    assert script["statut"] == "conditionne"  # le script reste conditionné par Customer Privacy
