"""V2.10, décision : les blocs <script type="application/ld+json"> sont exclus de la lecture des vidéos (LA2).
Une URL vidéo dans de la donnée structurée (« embedUrl ») ne charge rien : aucune trouvaille. Un script inline ordinaire
du même fichier reste lu. La règle est dans « Ce qui est détecté » du README, plus dans « Limites connues ».

Chaque test écrit un mini-thème dans tmp_path (UTF-8, LF), lit la sortie du CLI en JSON ; aucun ordre n'est supposé.
"""
import re
from collections import Counter

import pytest

from test_acceptance_v210 import LAYOUT, NC, VIMEO, YT, analyser, detail, layout, numero, readme, theme

URL_YT = "https://www.youtube.com/embed/abc"
URL_NOCOOKIE = "https://www.youtube-nocookie.com/embed/abc"
URL_VIMEO = "https://player.vimeo.com/video/123"


def json_ld(url, ouvrante='<script type="application/ld+json">'):
    return ouvrante + '\n{"@type": "VideoObject", "embedUrl": "' + url + '"}\n</script>'


@pytest.mark.parametrize("ouvrante", [
    '<script type="application/ld+json">',
    "<script type='application/ld+json'>",
    "<script type=application/ld+json>",
    '<script type="Application/LD+JSON">',
    '<script TYPE="APPLICATION/LD+JSON">',
    '<script id="seo" type="application/ld+json">',
    '<script class="a" id="seo" type="application/ld+json" data-x="1">',
    '<script data-x="1" type="application/ld+json" async>',
    '<script\n  id="seo"\n  type="application/ld+json"\n>',
])
@pytest.mark.parametrize("url", [URL_YT, URL_NOCOOKIE, URL_VIMEO])
def test_ldjson_url_video_aucune_trouvaille(tmp_path, url, ouvrante):
    code, data = analyser(theme(tmp_path, layout(json_ld(url, ouvrante))))
    assert code == 0
    assert data["trouvailles"] == []
    assert data["non_analyses"] == []


def test_ldjson_plusieurs_blocs_et_deux_urls_dans_un_bloc(tmp_path):
    corps = (json_ld(URL_YT) + "\n"
             + '<script type="application/ld+json">\n{"a": "' + URL_VIMEO + '", "b": "' + URL_NOCOOKIE + '"}\n</script>')
    code, data = analyser(theme(tmp_path, layout(corps)))
    assert code == 0
    assert data["trouvailles"] == []


def test_ldjson_dans_un_fichier_de_section(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"sections/seo.liquid": json_ld(URL_YT) + "\n"}))
    assert code == 0
    assert data["trouvailles"] == []


def test_ldjson_exclu_script_inline_ordinaire_du_meme_fichier_reste_detecte(tmp_path):
    texte = layout(json_ld(URL_YT) + "\n"
                   '<script>\nvar a = "' + URL_VIMEO + '";\n</script>\n'
                   + json_ld(URL_VIMEO))
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "var a ="), URL_VIMEO, VIMEO, NC, None): 1})


@pytest.mark.parametrize("ouvrante", ['<script>', '<script type="text/javascript">', '<script type="module">'])
def test_ldjson_exclu_autre_type_de_script_reste_detecte(tmp_path, ouvrante):
    texte = layout(json_ld(URL_NOCOOKIE) + "\n" + ouvrante + '\nvar a = "' + URL_YT + '";\n</script>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "var a ="), URL_YT, YT, NC, None): 1})


def test_ldjson_exclu_iframe_voisine_reste_detectee(tmp_path):
    iframe = f'<iframe src="{URL_YT}" width="560"></iframe>'
    texte = layout(json_ld(URL_YT) + "\n" + iframe)
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_YT, YT, NC, None): 1})


def test_ldjson_exclu_la_meme_url_hors_bloc_sur_une_autre_ligne_reste_detectee(tmp_path):
    texte = layout(json_ld(URL_VIMEO) + "\n{% assign v = '" + URL_VIMEO + "' %}")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "assign v"), URL_VIMEO, VIMEO, NC, None): 1})


# ---------- README : la règle est dans les règles, plus dans les limites ----------

def _section(titre):
    return re.search(rf"^## {titre}\n(.*?)(?=^## )", readme(), re.S | re.M).group(1)


def test_ldjson_readme_la_regle_est_dans_ce_qui_est_detecte():
    detecte = _section("Ce qui est détecté")
    assert "ld+json" in detecte
    assert "application/ld+json" in detecte


def test_ldjson_readme_plus_dans_les_limites_connues():
    limites = _section("Limites connues").lower()
    assert "ld+json" not in limites
    assert "json-ld" not in limites
    assert "embedurl" not in limites
