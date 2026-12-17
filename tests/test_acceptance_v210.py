"""Critères V2.10 : LA lire les vidéos dans le Liquid, LB « clic pour lire » (façade), B1 chargement différé,
R1 aucune vidéo comptée deux fois, LD non-régression (Dawn, README).

Chaque test écrit un mini-thème dans tmp_path (octets UTF-8, fins de ligne LF) et lit la sortie du CLI en octets
(UTF-8, CRLF ramenés à LF). Aucun ordre de trouvailles n'est supposé : les comparaisons se font sur des Counter.
Les lignes attendues sont calculées sur le texte écrit (numero), jamais écrites en dur.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
NC, C = "non_conditionne", "conditionne"
YT, VIMEO, EXTERNE = "YouTube", "Vimeo", "Vidéo externe (YouTube ou Vimeo)"
INCONNU = "tiers non identifié"
CLIC = "clic_pour_lire"
CLIC_V = "clic_pour_lire_a_verifier"
DIFFERE = "chargement_differe_a_verifier"
APP = "app_cmp_a_verifier"
AUTO = "cmp_auto_a_verifier"
LAYOUT = "layout/theme.liquid"
URL_YT = "https://www.youtube.com/embed/abc"
URL_NOCOOKIE = "https://www.youtube-nocookie.com/embed/abc"
URL_VIMEO = "https://player.vimeo.com/video/123"
IFRAME_YT = f'<iframe src="{URL_YT}" width="560" height="315"></iframe>'
IFRAME_VIMEO = f'<iframe src="{URL_VIMEO}" width="560" height="315"></iframe>'
CMP = "hulk-gdpr-cookie-consent-bar"
UUID = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
CONSENT = "window.Shopify.customerPrivacy.marketingAllowed();"
UC_AUTO = ('<script id="Cookiebot" src="https://consent.cookiebot.com/uc.js" data-cbid="x" '
           'data-blockingmode="auto" type="text/javascript"></script>')
COOKIEBOT = "CMP (Cookiebot)"  # le script uc.js est lui-même listé (non conditionné, hors code 1)
LABEL_CLIC = "[conditionné (clic pour lire)]"
LABEL_CLIC_V = "[conditionné (clic pour lire, à vérifier)]"
LABEL_DIFFERE = "[conditionné (chargement différé, à vérifier)]"

# Reconstitution réduite de snippets/video.liquid du thème Horizon : mêmes motifs (URL littérales dans des `assign` d'un
# `{% liquid %}`, iframe à src entièrement Liquid, filtre external_video_tag dans des `capture` hors du <template>, puis
# affichage dans le <template> du <deferred-media> et aussi hors du template selon un réglage).
HORIZON = """{%- doc -%}
  Renders a video element, from a video object (<video> element) or a video URL (<iframe> element)

  @example
  {% render 'video', video: section.settings.video, video_autoplay: true, section_id: section.id %}
{%- enddoc -%}

{% liquid
  assign video_alt = video_alt | default: video.alt
  assign alt = 'blocks.load_video' | t: description: video_alt | escape
%}

{% if video_from_url %}
  {% liquid
    if video_type == 'youtube'
      assign video_src = 'https://www.youtube.com/embed/VIDEO_ID?' | replace: 'VIDEO_ID', video

      if video_autoplay
        assign video_src = video_src | append: '&autoplay=1&mute=1'
      endif
      assign class = 'js-youtube'
    else
      assign video_src = 'https://player.vimeo.com/video/VIDEO_ID?' | replace: 'VIDEO_ID', video
      assign class = 'js-vimeo'
    endif
  %}
  {% capture video_iframe %}
      <iframe
        src="{{ video_src }}"
        class="{{ class }}"
        allow="autoplay; encrypted-media"
        allowfullscreen
        title="{{ video_alt | escape }}"
      ></iframe>
  {% endcapture %}
{% else %}
  {% capture video_tag %}
    {% if video.host == 'youtube' %}
      {{
        video
        | external_video_url: autoplay: true, loop: video_loop
        | external_video_tag: data-video-type: 'youtube'
      }}
    {% elsif video.host == 'vimeo' %}
      {{
        video
        | external_video_url: autoplay: true, loop: video_loop
        | external_video_tag: data-video-type: 'vimeo'
      }}
    {% else %}
      {{ video | video_tag: image_size: '2500x', autoplay: true, loop: video_loop }}
    {% endif %}
  {% endcapture %}
{% endif %}

{% if video != blank %}
  <deferred-media
    class="{{ video_class }}"
    {% if video_autoplay %}
      autoplay
    {% endif %}
  >
    {% if video_preview_image != blank %}
      <button class="button" type="button">{{ 'accessibility.play_video' | t }}</button>
    {% endif %}

    <template>
      {% if video_from_url %}
        {{ video_iframe }}
      {% else %}
        {{ video_tag }}
      {% endif %}
    </template>

    {% if video_autoplay or video_preview_image == blank %}
      {% if video_from_url %}
        {{ video_iframe }}
      {% else %}
        {{ video_tag }}
      {% endif %}
    {% endif %}
  </deferred-media>
{% else %}
  <div class="video-placeholder-wrapper">{{ 'hero-apparel-3' | placeholder_svg_tag }}</div>
{% endif %}
"""


# ---------- outils ----------

def layout(corps="", tete=""):
    return ("<!doctype html>\n<html>\n<head>\n" + tete + "</head>\n<body>\n" + corps
            + "\n{{ content_for_layout }}\n</body>\n</html>\n")


def facade(contenu, attributs=""):
    """Motif Dawn : <deferred-media> > <template> > contenu."""
    return f"<deferred-media class=\"video\"{attributs}>\n  <template>\n    {contenu}\n  </template>\n</deferred-media>"


def ecrire(racine, chemin, contenu):
    p = racine / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(contenu if isinstance(contenu, bytes) else contenu.encode("utf-8"))


def theme(tmp_path, liquid=None, fichiers=None):
    racine = tmp_path / "theme"
    ecrire(racine, LAYOUT, layout() if liquid is None else liquid)
    for chemin, contenu in (fichiers or {}).items():
        ecrire(racine, chemin, contenu)
    return racine


def lancer(racine, *args):
    env = dict(os.environ)
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, "-m", "shopify_consent", str(racine), *args],
                       capture_output=True, env=env, cwd=str(ROOT), timeout=120)
    return p.returncode, p.stdout.decode("utf-8").replace("\r\n", "\n")


def analyser(racine):
    code, sortie = lancer(racine, "--json")
    data = json.loads(sortie)
    assert data["code_sortie"] == code
    return code, data


def detail(data):
    return Counter((t["fichier"], t["ligne"], t["url_ou_signature"], t["traceur"], t["statut"], t.get("condition"))
                   for t in data["trouvailles"])


def triplets(data):
    return Counter((t["traceur"], t["statut"], t.get("condition")) for t in data["trouvailles"])


def numero(texte, motif):
    """Numéro (à partir de 1) de la première ligne qui contient `motif`."""
    for i, ligne in enumerate(texte.split("\n"), 1):
        if motif in ligne:
            return i
    raise AssertionError(f"« {motif} » absent")


def numeros(texte, motif):
    return [i for i, ligne in enumerate(texte.split("\n"), 1) if motif in ligne]


def reglages_app(handle=CMP):
    app = {"type": f"shopify://apps/{handle}/blocks/app-embed/{UUID}", "disabled": False, "settings": {}}
    return json.dumps({"current": {"blocks": {"b0": app}}}, indent=2) + "\n"


# ---------- LA1 : iframe littérale ----------

@pytest.mark.parametrize("src, traceur", [
    (URL_YT, YT),
    (URL_NOCOOKIE, YT),
    (URL_VIMEO, VIMEO),
    ("//www.youtube.com/embed/abc", YT),
    ("https://youtube.com/embed/abc?rel=0", YT),
])
def test_LA1_iframe_litterale(tmp_path, src, traceur):
    texte = layout(f'<iframe src="{src}" width="560" height="315"></iframe>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), src, traceur, NC, None): 1})


def test_LA1_balise_sur_plusieurs_lignes_ligne_de_la_balise(tmp_path):
    texte = layout(f'<div>\n<iframe\n  width="560"\n  src="{URL_YT}"\n  allowfullscreen\n></iframe>\n</div>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_YT, YT, NC, None): 1})


def test_LA1_majuscules_et_apostrophes(tmp_path):
    texte = layout(f"<IFRAME SRC='{URL_VIMEO}'></IFRAME>")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<IFRAME"), URL_VIMEO, VIMEO, NC, None): 1})


def test_LA1_balise_avec_un_chevron_dans_du_liquid(tmp_path):
    texte = layout(f'<iframe {{% if a > b %}}class="grand"{{% endif %}} src="{URL_YT}"></iframe>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_YT, YT, NC, None): 1})


@pytest.mark.parametrize("commentee", [
    "{% comment %}" + IFRAME_YT + "{% endcomment %}",
    "<!-- " + IFRAME_YT + " -->",
    "{% liquid\n  comment\n    echo 'https://www.youtube.com/embed/abc'\n  endcomment\n%}",
])
def test_LA1_iframe_commentee_ignoree(tmp_path, commentee):
    code, data = analyser(theme(tmp_path, layout(commentee)))
    assert code == 0
    assert data["trouvailles"] == []


def test_LA1_iframe_dans_noscript_n_est_pas_une_video(tmp_path):
    texte = layout(f'<noscript>{IFRAME_YT}</noscript>')
    code, data = analyser(theme(tmp_path, texte))
    assert not [t for t in data["trouvailles"] if t["traceur"] in (YT, VIMEO, EXTERNE)]
    assert triplets(data) == Counter({(INCONNU, NC, None): 1})  # le pixel de secours <noscript> (HC) reste ce qu'il était


# ---------- LA2 : URL dans le Liquid ----------

def test_LA2_url_dans_des_assign_comme_horizon(tmp_path):
    texte = layout("{% liquid\n"
                   "  assign video_src = 'https://www.youtube.com/embed/VIDEO_ID?' | replace: 'VIDEO_ID', video\n"
                   "  assign autre = \"https://player.vimeo.com/video/VIDEO_ID?\" | replace: 'VIDEO_ID', video\n"
                   "  assign nocookie = 'https://www.youtube-nocookie.com/embed/VIDEO_ID' | append: video\n"
                   "%}")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({
        (LAYOUT, numero(texte, "www.youtube.com/embed"), "https://www.youtube.com/embed/VIDEO_ID?", YT, NC, None): 1,
        (LAYOUT, numero(texte, "player.vimeo.com"), "https://player.vimeo.com/video/VIDEO_ID?", VIMEO, NC, None): 1,
        (LAYOUT, numero(texte, "youtube-nocookie"), "https://www.youtube-nocookie.com/embed/VIDEO_ID", YT, NC, None): 1,
    })


def test_LA2_une_trouvaille_par_occurrence_et_chaine_dans_un_script(tmp_path):
    texte = layout('<script>\nvar a = "https://player.vimeo.com/video/1";\nvar b = "https://player.vimeo.com/video/2";\n</script>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({
        (LAYOUT, numero(texte, "video/1"), "https://player.vimeo.com/video/1", VIMEO, NC, None): 1,
        (LAYOUT, numero(texte, "video/2"), "https://player.vimeo.com/video/2", VIMEO, NC, None): 1,
    })


def test_LA2_sans_schema_ni_domaine_complet_rien(tmp_path):
    texte = layout("{% assign a = 'youtube.com/embed/' %}\n{% assign b = 'https://www.youtube.com/watch?v=abc' %}\n"
                   "{% assign c = 'https://vimeo.com/123' %}\n{{ settings.social_youtube_link }}")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert data["trouvailles"] == []


# ---------- LA3 : filtre external_video_tag ----------

def test_LA3_filtre_external_video_tag(tmp_path):
    texte = layout("{{ media | external_video_url: autoplay: true | external_video_tag: class: video_class }}\n"
                   "{% liquid\n  echo media | external_video_tag: loading: 'lazy'\n%}\n"
                   "{{\n  media\n  | external_video_url: loop: true\n  | external_video_tag\n}}")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    lignes = numeros(texte, "external_video_tag")
    assert len(lignes) == 3
    assert detail(data) == Counter({(LAYOUT, n, "external_video_tag", EXTERNE, NC, None): 1 for n in lignes})


def test_LA3_external_video_url_seul_ne_donne_rien(tmp_path):
    code, data = analyser(theme(tmp_path, layout("{{ media | external_video_url: autoplay: true }}")))
    assert code == 0
    assert data["trouvailles"] == []


# ---------- LA4 : assets ----------

def test_LA4_selecteur_css_et_chaine_dans_un_asset_ne_donnent_rien(tmp_path):
    js = ("const f = document.querySelector('iframe[src*=\"youtube.com/embed\"]');\n"
          "const u = 'https://www.youtube.com/embed/abc';\n")
    code, data = analyser(theme(tmp_path, fichiers={"assets/video.js": js}))
    assert code == 0
    assert data["trouvailles"] == []


# ---------- LA5 : nommage des chargements JS ----------

def test_LA5_scripts_nommes(tmp_path):
    texte = layout("", '<script src="https://www.youtube.com/iframe_api"></script>\n'
                       '<script src="https://player.vimeo.com/api/player.js"></script>\n')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({
        (LAYOUT, numero(texte, "iframe_api"), "https://www.youtube.com/iframe_api", YT, NC, None): 1,
        (LAYOUT, numero(texte, "player.js"), "https://player.vimeo.com/api/player.js", VIMEO, NC, None): 1,
    })


def test_LA5_asset_nomme(tmp_path):
    js = ("var a = document.createElement('script');\na.src = 'https://www.youtube.com/iframe_api';\n"
          "var b = document.createElement('script');\nb.src = 'https://player.vimeo.com/api/player.js';\n")
    code, data = analyser(theme(tmp_path, fichiers={"assets/video.js": js}))
    assert code == 1
    assert triplets(data) == Counter({(YT, NC, None): 1, (VIMEO, NC, None): 1})
    assert {t["url_ou_signature"] for t in data["trouvailles"]} == {"https://www.youtube.com/iframe_api",
                                                                    "https://player.vimeo.com/api/player.js"}


# ---------- LA6 : les autres iframes sont ignorées ----------

@pytest.mark.parametrize("iframe", [
    '<iframe src="https://www.google.com/maps/embed?pb=!1m18" width="600"></iframe>',
    '<iframe src="https://forms.example.com/contact" width="600"></iframe>',
    '<iframe data-src="https://www.google.com/maps/embed?pb=!1m18" width="600"></iframe>',
    '<iframe src="https://www.dailymotion.com/embed/video/x7"></iframe>',
])
def test_LA6_autres_iframes_ignorees(tmp_path, iframe):
    code, data = analyser(theme(tmp_path, layout(iframe)))
    assert code == 0
    assert data["trouvailles"] == []


# ---------- LB1 : façade sûre ----------

def test_LB1_facade_sure_clic_pour_lire(tmp_path):
    texte = layout(facade(IFRAME_YT + "\n    {{ media | external_video_tag }}"))
    racine = theme(tmp_path, texte)
    code, data = analyser(racine)
    assert code == 0
    assert detail(data) == Counter({
        (LAYOUT, numero(texte, "<iframe"), URL_YT, YT, C, CLIC): 1,
        (LAYOUT, numero(texte, "external_video_tag"), "external_video_tag", EXTERNE, C, CLIC): 1,
    })
    code, sortie = lancer(racine)
    assert code == 0
    assert sortie.count(LABEL_CLIC) == 2
    assert "2 script(s) tiers, 0 non conditionné(s), 0 fichier(s) non analysé(s)" in sortie


def test_LB1_balises_de_facade_avec_chevron_dans_du_liquid_et_imbriquees(tmp_path):
    texte = layout('<deferred-media class="a{% if x > 1 %} b{% endif %}">\n<div><template id="t-{{ id }}">\n'
                   '<div>' + IFRAME_VIMEO + '</div>\n</template></div>\n</deferred-media>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_VIMEO, VIMEO, C, CLIC): 1})


def test_LB1_un_element_dont_le_nom_commence_par_template_n_est_pas_une_facade(tmp_path):
    texte = layout("<deferred-media>\n<template-popup>\n" + IFRAME_YT + "\n</template-popup>\n</deferred-media>")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert triplets(data) == Counter({(YT, NC, None): 1})


# ---------- LB2 : façade incertaine ----------

def test_LB2a_template_hors_deferred_media(tmp_path):
    texte = layout("<template>\n" + IFRAME_YT + "\n</template>")
    racine = theme(tmp_path, texte)
    code, data = analyser(racine)
    assert code == 0
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_YT, YT, C, CLIC_V): 1})
    code, sortie = lancer(racine)
    assert code == 0 and sortie.count(LABEL_CLIC_V) == 1


def test_LB2b_hors_template_dans_un_fichier_a_facade(tmp_path):
    avec = ("{% assign src = 'https://www.youtube.com/embed/x' %}\n"
            "<deferred-media>\n<template>{{ src }}</template>\n</deferred-media>\n")
    sans = "{% assign src = 'https://www.youtube.com/embed/x' %}\n{{ src }}\n"
    code, data = analyser(theme(tmp_path, layout(), {"snippets/avec.liquid": avec, "snippets/sans.liquid": sans}))
    assert code == 1
    assert detail(data) == Counter({
        ("snippets/avec.liquid", 1, "https://www.youtube.com/embed/x", YT, C, CLIC_V): 1,
        ("snippets/sans.liquid", 1, "https://www.youtube.com/embed/x", YT, NC, None): 1,
    })


def test_LB2bis_horizon_snippet_video(tmp_path):
    racine = theme(tmp_path, layout(), {"snippets/video.liquid": HORIZON})
    code, data = analyser(racine)
    assert code == 0
    tags = numeros(HORIZON, "external_video_tag")
    assert len(tags) == 2
    assert detail(data) == Counter({
        ("snippets/video.liquid", numero(HORIZON, "youtube.com/embed"), "https://www.youtube.com/embed/VIDEO_ID?", YT, C, CLIC_V): 1,
        ("snippets/video.liquid", numero(HORIZON, "player.vimeo.com"), "https://player.vimeo.com/video/VIDEO_ID?", VIMEO, C, CLIC_V): 1,
        ("snippets/video.liquid", tags[0], "external_video_tag", EXTERNE, C, CLIC_V): 1,
        ("snippets/video.liquid", tags[1], "external_video_tag", EXTERNE, C, CLIC_V): 1,
    })
    code, sortie = lancer(racine)
    assert code == 0 and sortie.count(LABEL_CLIC_V) == 4


# ---------- LB3 : hors façade ----------

def test_LB3_iframe_nue_non_conditionnee_code_1(tmp_path):
    racine = theme(tmp_path, layout(IFRAME_YT))
    code, sortie = lancer(racine)
    assert code == 1
    assert "[non conditionné]" in sortie and "1 script(s) tiers, 1 non conditionné(s)" in sortie


def test_LB3_un_if_liquid_ne_conditionne_pas(tmp_path):
    texte = layout("{% if settings.video_enabled %}\n" + IFRAME_YT + "\n{% endif %}")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert triplets(data) == Counter({(YT, NC, None): 1})


def test_LB3_script_apres_un_appel_de_consentement_conditionne(tmp_path):
    texte = layout('<script>\n' + CONSENT + '\nvar u = "' + URL_VIMEO + '";\n</script>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert detail(data) == Counter({(LAYOUT, numero(texte, "var u"), URL_VIMEO, VIMEO, C, None): 1})


def test_LB3_script_avant_l_appel_de_consentement_non_conditionne(tmp_path):
    texte = layout('<script>\nvar u = "' + URL_VIMEO + '";\n' + CONSENT + '\n</script>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert triplets(data) == Counter({(VIMEO, NC, None): 1})


def test_LB3_iframe_ecrite_dans_une_chaine_apres_le_consentement(tmp_path):
    texte = layout("<script>\nif (" + CONSENT.rstrip(";") + ") {\n  el.innerHTML = '" + IFRAME_YT + "';\n}\n</script>")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert detail(data) == Counter({(LAYOUT, numero(texte, "innerHTML"), URL_YT, YT, C, None): 1})


def test_LB3_app_cmp_conditionne_a_verifier(tmp_path):
    racine = theme(tmp_path, layout(IFRAME_YT), {"config/settings_data.json": reglages_app()})
    code, data = analyser(racine)
    assert code == 0
    assert triplets(data) == Counter({(YT, C, APP): 1})
    code, sortie = lancer(racine)
    assert code == 0 and f"[conditionné par app CMP {CMP} (à vérifier)]" in sortie


def test_LB3_app_cmp_ne_touche_pas_la_facade(tmp_path):
    autre = IFRAME_VIMEO
    code, data = analyser(theme(tmp_path, layout(facade(IFRAME_YT)), {
        "snippets/nue.liquid": autre + "\n", "config/settings_data.json": reglages_app()}))
    assert code == 0
    assert triplets(data) == Counter({(YT, C, CLIC): 1, (VIMEO, C, APP): 1})


def test_LB3_cookiebot_auto_conditionne_ce_qui_suit(tmp_path):
    texte = "<!doctype html>\n<html>\n<head>\n" + UC_AUTO + "\n</head>\n<body>\n" + IFRAME_YT + "\n</body>\n</html>\n"
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert triplets(data) == Counter({(YT, C, AUTO): 1, (COOKIEBOT, NC, None): 1})


def test_LB3_cookiebot_auto_ne_conditionne_pas_ce_qui_precede(tmp_path):
    texte = "<!doctype html>\n<html>\n<head>\n</head>\n<body>\n" + IFRAME_YT + "\n" + UC_AUTO + "\n</body>\n</html>\n"
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert triplets(data) == Counter({(YT, NC, None): 1, (COOKIEBOT, NC, None): 1})


# ---------- LB4 : template mal fermé ----------

def test_LB4_template_non_ferme_pas_de_facade(tmp_path):
    texte = layout("<deferred-media>\n<template>\n" + IFRAME_YT + "\n</deferred-media>")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert triplets(data) == Counter({(YT, NC, None): 1})


def test_LB4_deferred_media_non_ferme_template_ferme_a_verifier(tmp_path):
    texte = layout("<deferred-media>\n<template>\n" + IFRAME_YT + "\n</template>")
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert triplets(data) == Counter({(YT, C, CLIC_V): 1})


# ---------- B1 : chargement différé (attribut data-*) ----------

def test_B1_iframe_cookiebot_data_cookieblock_src(tmp_path):
    iframe = f'<iframe data-cookieblock-src="{URL_YT}" data-cookieconsent="marketing" width="560"></iframe>'
    texte = layout(iframe)
    racine = theme(tmp_path, texte)
    code, data = analyser(racine)
    assert code == 0
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_YT, YT, C, DIFFERE): 1})
    code, sortie = lancer(racine)
    assert code == 0 and sortie.count(LABEL_DIFFERE) == 1


@pytest.mark.parametrize("attribut", ["data-src", "data-suppressedsrc", "data-lazy-src"])
def test_B1_iframe_data_src_seule(tmp_path, attribut):
    texte = layout(f'<iframe {attribut}="{URL_VIMEO}" width="560"></iframe>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_VIMEO, VIMEO, C, DIFFERE): 1})


def test_B1_la_facade_reste_prioritaire(tmp_path):
    texte = layout(facade(f'<iframe data-src="{URL_YT}"></iframe>'))
    code, data = analyser(theme(tmp_path, texte))
    assert code == 0
    assert triplets(data) == Counter({(YT, C, CLIC): 1})


def test_B1_src_video_et_data_src_une_seule_trouvaille_jugee_sur_la_src(tmp_path):
    texte = layout(f'<iframe src="{URL_YT}" data-src="{URL_YT}?autoplay=1"></iframe>')
    code, data = analyser(theme(tmp_path, texte))
    assert code == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_YT, YT, NC, None): 1})


def test_B1_app_cmp_et_cookiebot_auto_ne_la_touchent_pas(tmp_path):
    iframe = f'<iframe data-src="{URL_YT}"></iframe>'
    texte = "<!doctype html>\n<html>\n<head>\n" + UC_AUTO + "\n</head>\n<body>\n" + iframe + "\n</body>\n</html>\n"
    code, data = analyser(theme(tmp_path, texte, {"config/settings_data.json": reglages_app()}))
    assert code == 0
    assert triplets(data) == Counter({(YT, C, DIFFERE): 1, (COOKIEBOT, NC, None): 1})


# ---------- R1 : une même vidéo n'est jamais comptée deux fois ----------

def test_R1_iframe_et_chaine_de_sa_src_une_seule_trouvaille(tmp_path):
    texte = layout(IFRAME_YT)
    code, data = analyser(theme(tmp_path, texte))
    assert len(data["trouvailles"]) == 1
    assert detail(data) == Counter({(LAYOUT, numero(texte, "<iframe"), URL_YT, YT, NC, None): 1})


def test_R1_iframe_dans_une_chaine_de_script_une_seule_trouvaille(tmp_path):
    texte = layout("<script>\nel.innerHTML = '" + IFRAME_YT + "';\n</script>")
    code, data = analyser(theme(tmp_path, texte))
    assert len(data["trouvailles"]) == 1


def test_R1_meme_url_deux_fois_sur_la_meme_ligne_une_seule_trouvaille(tmp_path):
    texte = layout("{% assign a = 'https://www.youtube.com/embed/x' %}{% assign b = 'https://www.youtube.com/embed/x' %}")
    code, data = analyser(theme(tmp_path, texte))
    assert len(data["trouvailles"]) == 1


def test_R1_meme_url_sur_deux_lignes_deux_trouvailles(tmp_path):
    texte = layout(IFRAME_YT + "\n{% assign a = '" + URL_YT + "' %}")
    code, data = analyser(theme(tmp_path, texte))
    lignes = sorted(t["ligne"] for t in data["trouvailles"])
    assert lignes == [numero(texte, "<iframe"), numero(texte, "assign")]


def test_R1_aucun_doublon_sur_dawn():
    code, data = analyser(FIXTURES / "e1_dawn")
    cles = [(t["fichier"], t["ligne"], t["url_ou_signature"]) for t in data["trouvailles"]]
    assert len(cles) == len(set(cles)) == 8


# ---------- LD1 : Dawn ----------

DAWN = Counter({
    ("sections/collage.liquid", 189, "https://www.youtube.com/embed/{{ block.settings.video_url.id }}?enablejsapi=1", YT, C, CLIC): 1,
    ("sections/collage.liquid", 197, "https://player.vimeo.com/video/{{ block.settings.video_url.id }}", VIMEO, C, CLIC): 1,
    ("sections/video.liquid", 91, "https://www.youtube.com/embed/{{ video_id }}?enablejsapi=1&autoplay=1{{ loop }}", YT, C, CLIC): 1,
    ("sections/video.liquid", 99, "https://player.vimeo.com/video/{{ video_id }}?autoplay=1{{ loop }}", VIMEO, C, CLIC): 1,
    ("snippets/product-media.liquid", 81, "external_video_tag", EXTERNE, C, CLIC): 1,
    ("snippets/product-media.liquid", 87, "external_video_tag", EXTERNE, C, CLIC): 1,
    ("snippets/product-thumbnail.liquid", 133, "external_video_tag", EXTERNE, C, CLIC): 1,
    ("snippets/product-thumbnail.liquid", 135, "external_video_tag", EXTERNE, C, CLIC): 1,
})


def test_LD1_dawn_huit_videos_clic_pour_lire_code_0():
    code, data = analyser(FIXTURES / "e1_dawn")
    assert code == 0
    assert detail(data) == DAWN
    assert data["non_analyses"] == []


def test_LD1_dawn_sortie_texte():
    code, sortie = lancer(FIXTURES / "e1_dawn")
    assert code == 0
    assert sortie.count(LABEL_CLIC) == 8
    assert "[non conditionné]" not in sortie
    assert sortie.rstrip("\n").split("\n")[-1] == "8 script(s) tiers, 0 non conditionné(s), 0 fichier(s) non analysé(s)"


# ---------- LD3 : README ----------

def readme():
    return (ROOT / "README.md").read_bytes().decode("utf-8").replace("\r\n", "\n")


def test_LD3_readme_regles_et_json():
    texte = readme()
    detecte = re.search(r"^## Ce qui est détecté\n(.*?)(?=^## )", texte, re.S | re.M).group(1)
    for mot in ("external_video_tag", "<deferred-media>", "<template>", "clic pour lire", "chargement différé", "YouTube",
                "Vimeo"):
        assert mot in detecte, mot
    avant = texte.split("## Ce qui est détecté")[0]  # Usage et Installation : format de sortie
    for mot in ("clic_pour_lire", "clic_pour_lire_a_verifier", "chargement_differe_a_verifier"):
        assert mot in avant, mot


def test_LD3_readme_limites_connues():
    limites = re.search(r"^## Limites connues\n(.*?)(?=^## )", readme(), re.S | re.M).group(1)
    for mot in ("autres iframes", "façade", "`<template>`", "moment du chargement", "data-cookieconsent", "src"):
        assert mot in limites, mot
