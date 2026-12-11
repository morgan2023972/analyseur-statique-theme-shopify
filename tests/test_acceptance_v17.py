"""Critères d'acceptation V1.7, partie X : GA4 ou GTM quand le chargement passe par gtm.js.

X2 et X3 sont des tests de non-régression : ils sont verts dès le commit de tests (le comportement
actuel donne déjà « GTM » ; ils interdisent une implémentation qui chercherait « G- » n'importe où).
Tous les autres tests de ce fichier sont rouges avant l'implémentation.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GTM = "https://www.googletagmanager.com/gtm.js"
NON_IDENTIFIE = "Google (balise non identifiée)"


def _une_trouvaille(res):
    f = res.json()["trouvailles"]
    assert len(f) == 1, f
    assert f[0]["statut"] == "non_conditionne"
    return f[0]


@pytest.mark.parametrize("name, url", [
    ("x1_gtm_ga4", f"{GTM}?id=G-ABC123"),
    ("x1_gtm_ga4_id_second", f"{GTM}?l=dataLayer&id=G-ABC123"),
])
def test_X1_gtm_js_avec_id_g_donne_ga4(run, fx, name, url):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["traceur"] == "GA4"
    assert f["url_ou_signature"] == url  # l'URL telle qu'écrite


@pytest.mark.parametrize("name, traceur, url", [
    ("x2_gtm_gtm", "GTM", f"{GTM}?id=GTM-ABC123"),
    ("x2_gtag_ga4", "GA4", "https://www.googletagmanager.com/gtag/js?id=G-ABC123"),
])
def test_X2_non_regression(run, fx, name, traceur, url):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["traceur"] == traceur
    assert f["url_ou_signature"] == url


def test_X3_seul_le_parametre_id_compte(run, fx):
    res = run(fx("x3_gtm_autre_param"), "--json")
    assert res.code == 1, res.stdout
    f = _une_trouvaille(res)
    assert f["traceur"] == "GTM"
    assert f["url_ou_signature"] == f"{GTM}?id=GTM-X&x=G-1"


@pytest.mark.parametrize("name, url, traceur", [
    ("x4_gtm_liquid", f"{GTM}?id={{{{ settings.gtm_id }}}}", NON_IDENTIFIE),
    ("x4_gtm_liquid_prefixe", f"{GTM}?id=G-{{{{ settings.ga_id }}}}", NON_IDENTIFIE),
    ("x4_gtm_gt", f"{GTM}?id=GT-ABC123", NON_IDENTIFIE),
    ("x4_gtm_aw", f"{GTM}?id=AW-123456789", "Google Ads"),  # V2.2 (DA2) : AW- est nommé Google Ads
    ("x4_gtm_dc", f"{GTM}?id=DC-1234567", NON_IDENTIFIE),
])
def test_X4_id_dynamique_ou_autre_prefixe(run, fx, name, url, traceur):
    res = run(fx(name), "--json")
    assert res.code == 1, res.stdout  # aucun nouveau code de sortie
    f = _une_trouvaille(res)
    assert f["traceur"] == traceur
    assert f["url_ou_signature"] == url


# --- X5 : README ---------------------------------------------------------------------------

def _readme():
    return (ROOT / "README.md").read_bytes().decode("utf-8")


def test_X5_ligne_ga4_cite_la_page_google_avec_sa_date():
    lignes = [l for l in _readme().split("\n") if l.startswith("| GA4 |")]
    assert len(lignes) == 1, lignes
    assert "https://developers.google.com/tag-platform/gtagjs/install" in lignes[0]
    assert "06/11/2026" in lignes[0]
    assert "date non affichée" not in lignes[0]


def test_X5_limite_ga4_et_gtm_reecrite():
    t = _readme()
    puces = [p for p in re.split(r"\n(?=- )", t) if p.startswith("- **GA4 et GTM")]
    assert len(puces) == 1, "puce « GA4 et GTM » introuvable"
    puce = puces[0]
    assert "quelle que soit la balise Google réellement configurée" not in t
    assert "`id`" in puce  # la balise est décidée par le paramètre id
    assert NON_IDENTIFIE in puce


def test_X5_libelle_non_identifie_dans_les_traceurs_nommes():
    assert NON_IDENTIFIE in _readme().split("### Sources officielles des traceurs")[0]
