"""Critères d'acceptation V1.3 : K (traceur Contentsquare)."""
import pytest

SIGNATURE = "t.contentsquare.net"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["traceur"] == "Contentsquare"  # jamais « Hotjar »
    return f[0]


def test_K1_snippet_inline_officiel(run, fx):
    res = run(fx("k1_inline"), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "non_conditionne"


@pytest.mark.parametrize("name", ["k2_src_protocole_relatif", "k4_src_majuscules"])
def test_K2_K4_src_protocole_relatif(run, fx, name):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"].startswith("//")
    assert f["url_ou_signature"].lower().startswith("//t.contentsquare.net/uxa/")
    assert f["statut"] == "non_conditionne"


def test_K3_consentement_avant_snippet(run, fx):
    res = run(fx("k3_inline_consent"), "--json")
    assert res.code == 0, res.stdout
    f = _une_trouvaille(res)
    assert f["url_ou_signature"] == SIGNATURE
    assert f["statut"] == "conditionne"
