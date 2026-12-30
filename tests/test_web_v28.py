"""Critères V2.8 : interface web, annotations et version client (JA ergonomie, JB regroupement en outils, JC version
client, JD annotations, JE outils ajoutés à la main, JF export, JG catalogue et non-régression).

Réutilise les outils de test_web_v27 (serveur dans un fil, port 0, horloge injectée, requêtes http.client) sans en
importer les tests. Les thèmes sont écrits dans tmp_path : « kamato » est reconstitué (9 lignes), « Horizon » est
remplacé par e1_dawn (8 vidéos en « clic pour lire », V2.10). Sortie comparée en UTF-8 et LF ; aucun ordre supposé, sauf JB5 et JC1.
"""
import ast
import html
import inspect
import json
import re
import urllib.parse
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

import pytest

from test_web_v27 import (DEBUT, GTM_NOSCRIPT, META_JS, ROOT, UC_AUTO, UUID, analyse_type, cli_json, copie, ecrire,
                          ecrire_rapport, get, poster, rapports, req, s, theme_cmp_app, txt, un_rapport, vide)  # noqa: F401

K_META = "Meta Pixel"
K_YT = "YouTube"  # V2.10 : iframe_api et player.js sont nommés
K_VIMEO = "Vimeo"
K_MP = "tiers non identifié|mercadopago.com"
K_JQ = "bibliothèque (CDN public)|code.jquery.com"
NOM_META = "Pixel Meta (Facebook, Instagram)"
EXEMPTE_MENTION = "Nécessaire au fonctionnement de la boutique : pas de consentement requis"
INVITE = "Choisissez le dossier qui contient layout, sections et snippets."

# ---------- textes du catalogue validés par Yann (recopiés à l'identique) ----------

CATEGORIES_ATTENDUES = {
    "publicite": ("Publicité et ciblage",
                  "Ce type d'outil dépose des cookies ou collecte des données de navigation pour mesurer ou cibler vos "
                  "publicités. "
                  "La loi (RGPD et directive ePrivacy, appliquées en France par la CNIL) impose d'obtenir l'accord du "
                  "visiteur avant qu'il se déclenche.",
                  "Ce type d'outil doit ==attendre que le visiteur ait cliqué sur « Accepter »== dans votre bandeau "
                  "cookies."),
    "audience": ("Mesure d'audience",
                 "Ce type d'outil mesure la fréquentation de votre boutique. Seuls certains outils, configurés de façon très "
                 "stricte, peuvent se passer de consentement ; ce n'est en général pas le cas de celui-ci.",
                 "Il doit ==attendre l'accord du visiteur==, ou être remplacé par une solution de mesure qui en est "
                 "dispensée."),
    "sessions": ("Enregistrement de sessions",
                 "Ce type d'outil enregistre ce que fait le visiteur sur la page (clics, défilement, parfois saisies). C'est une "
                 "collecte poussée qui exige le consentement préalable.",
                 "Il doit ==attendre l'accord du visiteur==, et ses réglages de confidentialité doivent être vérifiés."),
    "emailing": ("Marketing par e-mail",
                 "Ce type d'outil suit la navigation pour personnaliser vos e-mails et vos relances. Ce suivi demande le "
                 "consentement préalable.",
                 "Le suivi de navigation doit ==attendre l'accord du visiteur== ; vos inscriptions à la newsletter ne sont pas "
                 "concernées."),
    "balises": ("Gestionnaire de balises",
                "Ce type d'outil sert à charger d'autres outils (statistiques, publicité). Il n'est pas un traceur en soi, mais "
                "tout ce qu'il charge part sans attendre le consentement s'il n'est pas configuré pour l'attendre.",
                "Le gestionnaire et les outils qu'il contient doivent ==attendre l'accord du visiteur== ; son contenu doit être "
                "vérifié."),
    "inconnu": ("Services à identifier",
                "Votre boutique contacte des services extérieurs que mon outil ne sait pas nommer. Il peut s'agir de services "
                "nécessaires (paiement, sécurité) ou de traceurs.",
                "Chaque service doit ==être identifié== : selon son rôle, il devra attendre l'accord du visiteur ou pourra "
                "être conservé tel quel."),
    "technique": ("Bibliothèque technique",
                  "Fichier de code courant hébergé sur un serveur public (par exemple jQuery). Ce n'est pas un traceur.",
                  "Rien d'obligatoire. (Annexe du rapport.)"),
    "bandeau": ("Votre bandeau cookies",
                "Script de votre outil de gestion du consentement : il doit se charger d'emblée pour afficher le bandeau.",
                "Rien à faire. (Annexe du rapport.)"),
    "video": ("Vidéo intégrée",
              "Le lecteur vidéo d'un service extérieur (YouTube, Vimeo) peut déposer des cookies et suivre le visiteur "
              "dès l'affichage de la page, avant son accord.",
              "La vidéo ne doit se charger qu'après l'accord du visiteur ou lorsqu'il clique pour la lire."),
}
TRACEURS_ATTENDUS = {
    "GA4": ("Google Analytics 4", "audience", "Statistiques de visite de Google."),
    "Google Ads": ("Google Ads", "publicite", "Mesure et ciblage de vos publicités Google."),
    "GTM": ("Google Tag Manager", "balises", "Outil de Google qui charge d'autres outils de suivi."),
    "Google (balise non identifiée)": ("Balise Google", "balises",
                                       "Balise Google dont l'outil ne peut pas dire si elle sert aux statistiques ou à la "
                                       "publicité."),
    "Meta Pixel": (NOM_META, "publicite", "Mesure et ciblage de vos publicités Facebook et Instagram."),
    "TikTok": ("Pixel TikTok", "publicite", "Mesure et ciblage de vos publicités TikTok."),
    "Pinterest": ("Balise Pinterest", "publicite", "Mesure et ciblage de vos publicités Pinterest."),
    "Microsoft UET": ("Balise Microsoft Advertising", "publicite", "Mesure et ciblage de vos publicités Bing / Microsoft."),
    "Snapchat Pixel": ("Pixel Snapchat", "publicite", "Mesure et ciblage de vos publicités Snapchat."),
    "Reddit Pixel": ("Pixel Reddit", "publicite", "Mesure et ciblage de vos publicités Reddit."),
    "Taboola Pixel": ("Pixel Taboola", "publicite", "Mesure de vos campagnes de contenus sponsorisés Taboola."),
    "Criteo OneTag": ("Criteo", "publicite", "Publicités de reciblage (produits vus, affichés sur d'autres sites)."),
    "Hotjar": ("Hotjar", "sessions", "Enregistrement des visites et cartes de clics."),
    "Clarity": ("Microsoft Clarity", "sessions", "Enregistrement des visites et cartes de clics de Microsoft."),
    "Contentsquare": ("Contentsquare", "sessions", "Analyse du comportement des visiteurs (enregistrements, parcours)."),
    "Klaviyo": ("Klaviyo", "emailing", "Suivi de navigation pour vos e-mails et relances de panier."),
    "tiers non identifié": ("", "inconnu", "Service extérieur chargé par votre boutique."),
    "bibliothèque (CDN public)": ("", "technique", "Bibliothèque de code hébergée sur un serveur public."),
    "CMP (Cookiebot)": ("Cookiebot", "bandeau", "Votre outil de bandeau cookies."),
    "CMP (OneTrust)": ("OneTrust", "bandeau", "Votre outil de bandeau cookies."),
    "YouTube": ("YouTube", "video", "Lecteur vidéo YouTube intégré à vos pages."),
    "Vimeo": ("Vimeo", "video", "Lecteur vidéo Vimeo intégré à vos pages."),
    "Vidéo externe (YouTube ou Vimeo)": ("Vidéo YouTube ou Vimeo", "video",
                                         "Lecteur vidéo YouTube ou Vimeo intégré à vos pages."),
}
SITUATIONS_ATTENDUES = {
    "avant": "Se déclenche avant le consentement",
    "confirmer": "Probablement bloqué par votre bandeau, à confirmer",
    "attend": "Attend le consentement",
    "clic": "Se lance seulement quand le visiteur clique",
}
RESUME_UN = "1 outil de suivi est prévu pour se déclencher avant l'accord du visiteur."
RESUME_PLUSIEURS = "{n} outils de suivi sont prévus pour se déclencher avant l'accord du visiteur."
RESUME_ZERO = "Aucun outil de suivi ne se déclenche avant l'accord du visiteur dans le code de votre thème."
PROCHAINE_ETAPE = "Pour en parler ou demander un devis, répondez à l'e-mail qui accompagne ce rapport."
LIMITES_THEME = ("Les applications et les pixels installés dans Shopify, hors du thème, ne sont pas couverts.",
                 "Le fonctionnement réel de votre bandeau n'a pas été vérifié : il le sera pendant la visite.",
                 "Ce diagnostic est une analyse technique. Il ne constitue pas un avis juridique.")


# ---------- outils de test ----------

KAMATO_LAYOUT = (
    "<!doctype html>\n<html>\n<head>\n<script>\n" + META_JS + "</script>\n"
    '<script src="https://www.youtube.com/iframe_api"></script>\n'
    '<script src="https://player.vimeo.com/api/player.js"></script>\n'
    '<script src="https://sdk.mercadopago.com/js/v2"></script>\n'
    '<script src="https://www.mercadopago.com/v2/security.js"></script>\n'
    '<script src="https://http2.mercadopago.com/x.js"></script>\n'
    '<script src="https://ajax.googleapis.com/ajax/libs/jquery/3.6.0/jquery.min.js"></script>\n'
    '<script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>\n'
    "</head>\n<body>\n"
    '<noscript><img height="1" width="1" style="display:none" '
    'src="https://www.facebook.com/tr?id=123456&ev=PageView&noscript=1"/></noscript>\n'
    "{{ content_for_layout }}\n</body>\n</html>\n")
META_NOSCRIPT = ('<noscript><img height="1" width="1" style="display:none" '
                 'src="https://www.facebook.com/tr?id=123456&ev=PageView&noscript=1"/></noscript>')


def theme(tmp_path, layout, nom="theme", **autres):
    return ecrire(tmp_path / nom, {"layout/theme.liquid": layout, **autres})


def kamato(tmp_path):
    return theme(tmp_path, KAMATO_LAYOUT, "kamato")


def base(dossier):
    return f"/rapport/{quote(dossier.parent.name, safe='')}/{quote(dossier.name, safe='')}"


def analyser(s, theme_dir, client="Client", boutique="kamato.fr"):
    assert poster(s, client, boutique, str(theme_dir)).status == 303
    return rapports(s.donnees)[-1]


def post_form(s, dossier, action, jeton="ok", host=None, **champs):
    corps = urllib.parse.urlencode(champs).encode("utf-8")
    url = f"{base(dossier)}/{action}"
    if jeton == "ok":
        url += f"?jeton={s.jeton}"
    elif jeton is not None:
        url += f"?jeton={jeton}"
    return req(s, "POST", url, corps, {"Content-Type": "application/x-www-form-urlencoded"}, host)


def annoter(s, dossier, cible, **champs):
    return post_form(s, dossier, "annoter", cible=cible, **champs)


def page_client(s, dossier):
    r = get(s, base(dossier) + "/client")
    assert r.status == 200
    return r.texte


def page_technique(s, dossier):
    r = get(s, base(dossier))
    assert r.status == 200
    return r.texte


CLASSES = "a-corriger|a-confirmer|a-identifier|deja-en-regle|annexe"


def corps_sections(page):
    """[(classe de section, son HTML)], dans l'ordre de la page client."""
    return re.findall(rf'<section class="({CLASSES})">(.*?)</section>', page, re.S)


def noms(corps):
    return [txt(n) for n in re.findall(r'<strong class="nom">(.*?)</strong>', corps, re.S)]


def sections(page):
    """{classe de section: [noms d'outils]} de la page client."""
    return {classe: noms(corps) for classe, corps in corps_sections(page)}


def bloc_outil(page, nom):
    """Texte de la fiche (ou de la ligne « fonctionne déjà », ou de la ligne d'annexe) qui contient l'outil."""
    for _, corps in corps_sections(page):
        for bloc in re.findall(r'<article class="outil[^"]*">.*?</article>|<li>.*?</li>|<p class="technique">.*?</p>', corps, re.S):
            if nom in noms(bloc):
                return txt(bloc)
    raise AssertionError(f"outil « {nom} » absent")


def ligne(page, nom):
    """{colonne: état} de la ligne d'un outil dans le tableau de sa fiche."""
    for corps in re.findall(r"<tr>(.*?)</tr>", page, re.S):
        if nom in noms(corps):
            return {html.unescape(l): txt(re.sub(r"<small>", " · ", c))
                    for l, c in re.findall(r'<td data-l="([^"]*)"[^>]*>(.*?)</td>', corps, re.S)}
    raise AssertionError(f"ligne « {nom} » absente")


def resume(page):
    return txt(re.search(r'<p class="resume">(.*?)</p>', page, re.S).group(1))


def cles_techniques(page):
    return [html.unescape(k) for k in re.findall(r'<section class="outil[^"]*" data-cle="([^"]*)"', page)]


def sans(texte):
    return texte.replace("**", "").replace("==", "")


def trouvaille(traceur, url, statut="non_conditionne", condition=None, fichier="layout/theme.liquid", ligne=1):
    t = {"fichier": fichier, "ligne": ligne, "url_ou_signature": url, "traceur": traceur, "statut": statut}
    if condition:
        t["condition"] = condition
    return t


def rapport_main(page):
    return re.search(r"<main>.*?</main>", page, re.S).group(0)


# ---------- JA : corrections d'ergonomie ----------

def test_JA1_dossier_dans_le_dossier(s, tmp_path):
    interieur = ecrire(tmp_path / "kamato-master" / "kamato-master", {"layout/theme.liquid": KAMATO_LAYOUT})
    dossier = analyser(s, tmp_path / "kamato-master")
    assert (dossier / "analyse.json").read_bytes() == cli_json(interieur)
    src = json.loads((dossier / "rapport.json").read_bytes())["sources"][0]
    assert Path(src["theme"]).resolve() == interieur.resolve()


def test_JA1_un_dossier_avec_layout_n_est_jamais_remplace(s, tmp_path):
    racine = ecrire(tmp_path / "t", {"layout/theme.liquid": KAMATO_LAYOUT})
    ecrire(racine / "copie", {"layout/theme.liquid": "<html></html>\n"})  # un seul sous-dossier, avec layout/ aussi
    dossier = analyser(s, racine)
    assert (dossier / "analyse.json").read_bytes() == cli_json(racine)
    assert Path(json.loads((dossier / "rapport.json").read_bytes())["sources"][0]["theme"]).resolve() == racine.resolve()


def test_JA1_sous_dossier_sans_layout_non_descendu(s, tmp_path):
    ecrire(tmp_path / "pas_theme" / "sections", {"header.liquid": "x\n"})
    r = poster(s, "Client", "b.fr", str(tmp_path / "pas_theme"))
    assert r.status == 400 and "layout/theme.liquid est introuvable" in r.lisible
    vide(s.donnees)


def test_JA2_formulaire_deux_choix_explicites(s):
    page = get(s, "/nouveau").lisible
    assert "Chemin d'un dossier de thème (à coller depuis l'Explorateur)" in page
    assert "ou fichier zip du thème (bouton)" in page
    assert "contient layout, sections et snippets" in page


@pytest.mark.parametrize("chemin_fn", [lambda t: t / "nexiste_pas", lambda t: copie("c2_no_theme_liquid", t / "x")])
def test_JA3_message_suivi_de_l_invitation(s, tmp_path, chemin_fn):
    from test_web_v27 import cli
    chemin = chemin_fn(tmp_path)
    message = cli(chemin)[2].strip()
    r = poster(s, "Client", "b.fr", str(chemin))
    assert r.status == 400
    assert f"{message} {INVITE}" in r.lisible
    vide(s.donnees)


# ---------- JB : regroupement en outils ----------

def test_JB1_kamato_cinq_outils_et_annexe(s, tmp_path):
    page = page_client(s, analyser(s, kamato(tmp_path)))
    sec = sections(page)
    assert sorted(sec["a-corriger"]) == sorted([NOM_META, "YouTube", "Vimeo"])
    assert sec["a-identifier"] == ["mercadopago.com"]
    assert sorted(sec["annexe"]) == ["ajax.googleapis.com", "code.jquery.com"]
    assert "a-confirmer" not in sec and "deja-en-regle" not in sec
    assert all("Présent, n'attend pas l'accord" in bloc_outil(page, n) for n in sec["a-corriger"] + sec["a-identifier"])


def test_JB1_regroupement_dans_la_vue_technique(s, tmp_path):
    page = page_technique(s, analyser(s, kamato(tmp_path)))
    assert sorted(cles_techniques(page)) == sorted([K_META, K_YT, K_VIMEO, K_MP,
                                                    "bibliothèque (CDN public)|ajax.googleapis.com", K_JQ])


def test_JB2_app_de_banniere_a_confirmer(s, tmp_path):
    page = page_client(s, analyser(s, theme_cmp_app(tmp_path / "theme")))
    assert NOM_META in sections(page)["a-confirmer"]
    assert "Présent, déclenchement à vérifier" in bloc_outil(page, NOM_META)


CONSENT = "window.Shopify.customerPrivacy.marketingAllowed();\n"


def test_JB3_attend_le_consentement(s, tmp_path):
    layout = "<!doctype html>\n<html>\n<head>\n<script>\n" + CONSENT + META_JS + "</script>\n</head>\n<body>\n</body>\n</html>\n"
    page = page_client(s, analyser(s, theme(tmp_path, layout)))
    assert NOM_META in sections(page)["deja-en-regle"]
    assert "Présent, attend l'accord" in bloc_outil(page, NOM_META)
    assert resume(page) == RESUME_ZERO


def test_JB4_pire_cas_script_conditionne_noscript_non(s, tmp_path):
    layout = ("<!doctype html>\n<html>\n<head>\n<script>\n" + CONSENT + META_JS + "</script>\n</head>\n<body>\n"
              + META_NOSCRIPT + "\n</body>\n</html>\n")
    page = page_client(s, analyser(s, theme(tmp_path, layout)))
    assert NOM_META in sections(page)["a-corriger"]
    assert "Présent, n'attend pas l'accord" in bloc_outil(page, NOM_META)


def analyse_ordre():
    return analyse_type([
        trouvaille("Hotjar", "static.hotjar.com"),
        trouvaille("Meta Pixel", "fbq("),
        trouvaille("tiers non identifié", "https://www.zeta.com/a.js"),
        trouvaille("tiers non identifié", "https://cdn.alpha.com/a.js"),
        trouvaille("Klaviyo", "static.klaviyo.com", "conditionne", "app_cmp_a_verifier"),
        trouvaille("GA4", "gtag(", "conditionne"),
        trouvaille("bibliothèque (CDN public)", "https://code.jquery.com/j.js"),
    ])


def test_JB5_ordre_section_priorite_nom_cle(s):
    ecrire_rapport(s.donnees, "Client", "2026-12-16_100000_x", analyse_ordre())
    dossier = s.donnees / "Client" / "2026-12-16_100000_x"
    # alpha.com passe en priorité haute : devant zeta.com ; dans « À corriger », l'ordre est celui des familles
    assert annoter(s, dossier, "tiers non identifié|alpha.com", priorite="haute").status == 303
    page = page_client(s, dossier)
    sec = sections(page)
    assert sec["a-corriger"] == [NOM_META, "Hotjar"] and sec["a-identifier"] == ["alpha.com", "zeta.com"]
    assert sec["a-confirmer"] == ["Klaviyo"] and sec["deja-en-regle"] == ["Google Analytics 4"]
    assert sec["annexe"] == ["code.jquery.com"]
    ordre_sections = [classe for classe, _ in corps_sections(page)]
    assert ordre_sections == ["a-corriger", "a-confirmer", "a-identifier", "deja-en-regle", "annexe"]
    cles = cles_techniques(page_technique(s, dossier))
    assert cles == ["Hotjar", "Meta Pixel", "Klaviyo", "tiers non identifié|alpha.com", "tiers non identifié|zeta.com",
                    "GA4", "bibliothèque (CDN public)|code.jquery.com"]


# ---------- JC : version client ----------

def test_JC1_contenu_et_ordre(s, tmp_path):
    page = page_client(s, analyser(s, kamato(tmp_path), boutique="https://kamato.fr/"))
    texte = txt(page)
    attendus = [
        "kamato.fr", "16 décembre 2026", "Diagnostic cookies et traceurs", RESUME_PLUSIEURS.format(n=3),
        "Ce que j'ai examiné", "À corriger", "Publicité et ciblage", "Point 01", "Priorité haute", "[ Détection ]", NOM_META,
        "Mesure et ciblage de vos publicités Facebook et Instagram.", "Présent, n'attend pas l'accord",
        "[ Pourquoi c'est un risque ]", CATEGORIES_ATTENDUES["publicite"][1],
        "[ Solution proposée ]", sans(CATEGORIES_ATTENDUES["publicite"][2]),
        "À identifier", "Services à identifier", "Priorité moyenne", "mercadopago.com",
        "Service extérieur chargé par votre boutique.", CATEGORIES_ATTENDUES["inconnu"][1],
        sans(CATEGORIES_ATTENDUES["inconnu"][2]),
        "Prochaine étape", PROCHAINE_ETAPE, "Ce que ce diagnostic ne couvre pas", *LIMITES_THEME,
        "Annexe", "ajax.googleapis.com", "Bibliothèque de code hébergée sur un serveur public.",
    ]
    pos = -1
    for a in attendus:
        i = texte.find(a, pos + 1)
        assert i > pos, f"« {a} » absent ou hors ordre"
        pos = i
    assert "<mark>attendre que le visiteur ait cliqué sur" in page  # le surligneur du catalogue est rendu


INTERDITS = [".liquid", ".js", "layout/", "snippets/", "sections/", "assets/", "code de sortie", "conditionne",
             "non_conditionne", "noscript", "fbq(", "gtag(", "tiers non identifié", "http://", "https://", "//",
             "customerprivacy", "customer privacy", "événements clients", "consent mode", "mode consentement",
             "data-cookieconsent", 'type="text/plain"', "conseil juridique", "mise en conformité", "illégal"]


def visible(page):
    """La page sans sa feuille de style ni ses images intégrées, dont le base64 contient des « // » (RD2)."""
    return re.sub(r'src="data:[^"]*"', "", re.sub(r"<style>.*?</style>", "", page, flags=re.S)).replace("\u00a0", " ")


def verifier_sans_jargon(page, jeton):
    page = visible(page)
    bas = page.lower()
    for mot in INTERDITS:
        assert mot not in bas, mot
    assert "CDN" not in page and jeton not in page
    assert not re.search(r"\bligne\s*\d+", bas)


def theme_jargon(tmp_path):
    layout = ("<!doctype html>\n<html>\n<head>\n<script async src=\"https://www.googletagmanager.com/gtag/js?id=G-ABC123\">"
              "</script>\n<script>\ngtag('config', 'G-ABC123');\n</script>\n" + UC_AUTO + "\n<script>\n" + META_JS
              + "</script>\n</head>\n<body>\n" + GTM_NOSCRIPT + "\n" + META_NOSCRIPT + "\n</body>\n</html>\n")
    app = {"type": f"shopify://apps/hulk-gdpr-cookie-consent-bar/blocks/app-embed/{UUID}", "disabled": False}
    return theme(tmp_path, layout, "jargon", **{"config/settings_data.json": json.dumps({"current": {"blocks": {"b": app}}})})


def test_JC2_aucun_jargon_kamato(s, tmp_path):
    verifier_sans_jargon(page_client(s, analyser(s, kamato(tmp_path))), s.jeton)


def test_JC2_aucun_jargon_theme_complet(s, tmp_path):
    verifier_sans_jargon(page_client(s, analyser(s, theme_jargon(tmp_path))), s.jeton)


def test_JC2_hotes_seuls(s, tmp_path):
    page = txt(page_client(s, analyser(s, kamato(tmp_path))))
    assert "mercadopago.com" in page and "sdk.mercadopago.com" not in page and "www." not in page


def test_JC3_resume_zero(s, tmp_path):
    page = page_client(s, analyser(s, copie("e1_dawn", tmp_path / "horizon")))
    assert resume(page) == RESUME_ZERO
    assert all(phrase in txt(page) for phrase in LIMITES_THEME)
    # V2.10 : les 8 vidéos de Dawn sont en « clic pour lire » : trois outils « Déjà en règle », aucune autre section
    assert {k: sorted(v) for k, v in sections(page).items()} == {
        "deja-en-regle": sorted(["YouTube", "Vimeo", "Vidéo YouTube ou Vimeo"])}
    for nom in ("YouTube", "Vimeo", "Vidéo YouTube ou Vimeo"):
        assert "Se lance au clic du visiteur" in bloc_outil(page, nom)


def test_JC4_texte_saisi_echappe(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    r = annoter(s, dossier, "rapport", conclusion="<script>alert(1)</script> fin", realise_par="<b>Yann</b>")
    assert r.status == 303
    page = page_client(s, dossier)
    assert "<script" not in page.lower() and "<b>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page and "&lt;b&gt;Yann&lt;/b&gt;" in page


def test_JC5_impression(s, tmp_path):
    page = page_client(s, analyser(s, kamato(tmp_path)))
    assert "@media print" in page and "break-inside: avoid" in page
    assert re.search(r"@media print\s*\{[^@]*\.ecran\s*\{\s*display:\s*none", page)
    assert '<article class="outil' in page


def test_JC_apercu_sans_aucun_lien_ouvert_dans_un_nouvel_onglet(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    technique = page_technique(s, dossier)
    liens = re.findall(r"<a\b[^>]*>", technique)
    apercu = [a for a in liens if f'href="{base(dossier)}/client' in a]
    assert apercu and all('target="_blank"' in a and 'rel="noopener"' in a for a in apercu)
    client = page_client(s, dossier)
    assert "href" not in client.lower() and "<a " not in client.lower()
    assert "Fermez cet onglet pour revenir au rapport" in client


# ---------- JD : annotations ----------

def annotations(dossier):
    return json.loads((dossier / "annotations.json").read_bytes())


def test_JD1_exempte_avec_texte(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    texte = "Script anti-fraude du paiement Mercado Pago"
    assert annoter(s, dossier, K_MP, verdict="exempte", pourquoi=texte).status == 303
    assert (dossier / "annotations.json").is_file()
    page = page_client(s, dossier)
    sec = sections(page)
    assert "mercadopago.com" in sec["deja-en-regle"] and "a-identifier" not in sec
    bloc = bloc_outil(page, "mercadopago.com")
    assert texte in bloc and EXEMPTE_MENTION in bloc
    assert resume(page) == RESUME_PLUSIEURS.format(n=3)


def test_JD2_faux_positif(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    assert annoter(s, dossier, K_VIMEO, verdict="faux_positif").status == 303
    page = page_client(s, dossier)
    assert "Vimeo" not in [n for noms in sections(page).values() for n in noms]  # le texte de YouTube cite « Vimeo »
    assert resume(page) == RESUME_PLUSIEURS.format(n=2)
    technique = page_technique(s, dossier)
    barres = re.findall(r'<section class="outil[^"]*\bbarre\b[^"]*" data-cle="([^"]*)"', technique)
    assert [html.unescape(k) for k in barres] == [K_VIMEO]
    assert "faux_positif" in re.search(r'data-cle="Vimeo">(.*?)</section>', technique, re.S).group(1)


def test_JD3_note_interne_jamais_chez_le_client(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    assert annoter(s, dossier, K_META, note_interne="NOTE-INTERNE-XYZ").status == 303
    assert post_form(s, dossier, "exporter").status == 303
    assert "NOTE-INTERNE-XYZ" not in page_client(s, dossier)
    exporte = next((dossier / "exports").iterdir()).read_text(encoding="utf-8")
    assert "NOTE-INTERNE-XYZ" not in exporte
    assert "NOTE-INTERNE-XYZ" in page_technique(s, dossier)


def test_JD4_brut_intact(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    avant = ((dossier / "analyse.json").read_bytes(), (dossier / "rapport.json").read_bytes())
    annoter(s, dossier, K_MP, verdict="exempte", pourquoi="x")
    annoter(s, dossier, "rapport", conclusion="c", realise_par="r", prochaine_etape="p")
    post_form(s, dossier, "ajouter", nom="Pixel X", categorie="publicite", situation="avant")
    post_form(s, dossier, "supprimer", id=annotations(dossier)["manuelles"][0]["id"])
    post_form(s, dossier, "exporter")
    assert ((dossier / "analyse.json").read_bytes(), (dossier / "rapport.json").read_bytes()) == avant


def test_JD5_jeton_obligatoire(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    for jeton in (None, "mauvais"):
        for action, champs in (("annoter", {"cible": K_MP, "verdict": "exempte"}),
                               ("ajouter", {"nom": "X", "categorie": "publicite", "situation": "avant"}),
                               ("exporter", {})):
            assert post_form(s, dossier, action, jeton=jeton, **champs).status == 403
    assert not (dossier / "annotations.json").exists() and not (dossier / "exports").exists()


@pytest.mark.parametrize("champs, champ", [
    ({"cible": K_MP, "verdict": "peut-etre"}, "verdict"),
    ({"cible": K_MP, "priorite": "urgente"}, "priorite"),
    ({"cible": "outil inconnu", "verdict": "exempte"}, "cible"),
    ({"cible": K_MP, "pourquoi": "a" * 5001}, "pourquoi"),
    ({"cible": K_MP, "que_faire": "a" * 5001}, "que_faire"),
    ({"cible": K_MP, "note_interne": "a" * 5001}, "note_interne"),
    ({"cible": "rapport", "conclusion": "a" * 5001}, "conclusion"),
    ({"cible": "rapport", "realise_par": "a" * 5001}, "realise_par"),
    ({"cible": "rapport", "prochaine_etape": "a" * 5001}, "prochaine_etape"),
])
def test_JD6_valeurs_refusees(s, tmp_path, champs, champ):
    dossier = analyser(s, kamato(tmp_path))
    r = annoter(s, dossier, **champs)
    assert r.status == 400 and f"« {champ} »" in r.lisible
    assert not (dossier / "annotations.json").exists()
    assert annoter(s, dossier, K_MP, verdict="exempte", pourquoi="a" * 5000).status == 303  # 5 000 : accepté


def test_JD6_une_valeur_refusee_n_ecrit_rien_du_tout(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    annoter(s, dossier, K_MP, verdict="exempte")
    avant = (dossier / "annotations.json").read_bytes()
    assert annoter(s, dossier, K_MP, verdict="a_corriger", priorite="urgente").status == 400  # verdict valide, priorité non
    assert (dossier / "annotations.json").read_bytes() == avant


@pytest.mark.parametrize("contenu", [b"{pas du json", b'{"format": "autre"}', b"[]",
                                     b'{"format": "annotations-v1", "outils": {"x": {"verdict": "zzz"}}}'])
def test_JD7_annotations_illisibles(s, tmp_path, contenu):
    dossier = analyser(s, kamato(tmp_path))
    (dossier / "annotations.json").write_bytes(contenu)
    technique, client = page_technique(s, dossier), page_client(s, dossier)
    assert "annotations illisibles :" in html.unescape(technique)
    assert "annotations illisibles :" in html.unescape(client)
    assert NOM_META in sections(client)["a-corriger"]  # textes par défaut
    for action, champs in (("annoter", {"cible": K_MP, "verdict": "exempte"}),
                           ("ajouter", {"nom": "X", "categorie": "publicite", "situation": "avant"}),
                           ("supprimer", {"id": "m1"}), ("exporter", {})):
        assert post_form(s, dossier, action, **champs).status == 409, action
    assert (dossier / "annotations.json").read_bytes() == contenu
    assert not (dossier / "exports").exists()


def test_JD8_format_et_valeurs_modifiees_seulement(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    annoter(s, dossier, K_MP, verdict="exempte", pourquoi="Script anti-fraude", note_interne="NOTE-INTERNE-XYZ")
    brut = (dossier / "annotations.json").read_bytes()
    d = json.loads(brut.decode("utf-8"))
    assert brut == (json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode("utf-8") and b"\r" not in brut
    assert d == {"format": "annotations-v1", "rapport": {},
                 "outils": {K_MP: {"verdict": "exempte", "pourquoi": "Script anti-fraude",
                                   "note_interne": "NOTE-INTERNE-XYZ"}}, "manuelles": []}


def test_JD8_formulaire_envoye_tel_quel_ne_stocke_rien(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    cat = CATEGORIES_ATTENDUES["inconnu"]
    r = annoter(s, dossier, K_MP, verdict="a_identifier", priorite="moyenne", nom="mercadopago.com",
                pourquoi=cat[1], que_faire=cat[2], note_interne="")
    assert r.status == 303
    assert annotations(dossier)["outils"] == {}
    annoter(s, dossier, K_MP, pourquoi="Autre texte")
    annoter(s, dossier, K_MP, pourquoi="")  # vide : retour au texte du catalogue
    assert annotations(dossier)["outils"] == {}


def test_JD8_ecriture_atomique(s, tmp_path, monkeypatch):
    from shopify_consent.web import annotations as module
    dossier = analyser(s, kamato(tmp_path))
    annoter(s, dossier, K_MP, verdict="exempte")
    avant = (dossier / "annotations.json").read_bytes()

    def echec(*a, **k):
        raise OSError("arrêt brutal simulé")

    monkeypatch.setattr(module.os, "replace", echec)
    assert annoter(s, dossier, K_MP, verdict="faux_positif").status >= 400
    monkeypatch.undo()
    assert (dossier / "annotations.json").read_bytes() == avant  # l'ancien fichier, jamais un fichier tronqué
    assert sorted(p.name for p in dossier.iterdir()) == ["analyse.json", "annotations.json", "rapport.json"]
    assert "os.replace" in inspect.getsource(module)


def test_JD9_rapport_v27_sans_annotations(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    assert not (dossier / "annotations.json").exists()
    assert get(s, base(dossier)).status == 200 and get(s, base(dossier) + "/client").status == 200
    assert post_form(s, dossier, "exporter").status == 303
    assert annoter(s, dossier, K_META, verdict="conforme").status == 303


def test_JD_rapport_conclusion_realise_par_prochaine_etape(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    annoter(s, dossier, "rapport", conclusion="Trois points à traiter.", realise_par="Yann Morgan", prochaine_etape="Appelez-moi.")
    texte = txt(page_client(s, dossier))
    assert texte.index("kamato.fr") < texte.index("sont prévus pour se déclencher") < texte.index("Trois points à traiter.")
    assert texte.index("Trois points à traiter.") < texte.index("Réalisé par Yann Morgan") < texte.index("À corriger")
    assert "Appelez-moi." in texte and PROCHAINE_ETAPE not in texte


def test_JD_texte_et_nom_personnalises(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    annoter(s, dossier, K_META, nom="Pixel publicitaire", que_faire="Texte de correction à moi.", priorite="basse")
    bloc = bloc_outil(page_client(s, dossier), "Pixel publicitaire")
    assert "Texte de correction à moi." in bloc and "Priorité basse" in bloc


def test_JD_routes_protegees(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    for chemin in ("/rapport/..%2Fx/y/client", "/rapport/%2e%2e/%2e%2e/client", "/rapport/Client/inconnu/client",
                   f"{base(dossier)}/export/analyse.json", f"{base(dossier)}/export/..%2Fanalyse.json",
                   f"{base(dossier)}/inconnu", f"{base(dossier)}/export/client-2026-12-16_100000.html"):
        assert get(s, chemin).status == 404, chemin
    assert req(s, "POST", f"/rapport/Client/inconnu/annoter?jeton={s.jeton}", b"cible=x",
               {"Content-Type": "application/x-www-form-urlencoded"}).status == 404
    assert get(s, base(dossier) + "/client", host="evil.example").status == 400
    assert post_form(s, dossier, "annoter", host="evil.example", cible=K_MP).status == 400


def test_JD_corps_trop_gros(s, tmp_path):
    import http.client
    dossier = analyser(s, kamato(tmp_path))
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=30)
    try:
        c.putrequest("POST", f"{base(dossier)}/annoter?jeton={s.jeton}")
        c.putheader("Content-Type", "application/x-www-form-urlencoded")
        c.putheader("Content-Length", str(1024 * 1024 + 1))
        c.endheaders()
        assert c.getresponse().status == 413
    finally:
        c.close()


# ---------- JE : outils ajoutés à la main ----------

def ajouter(s, dossier, **champs):
    return post_form(s, dossier, "ajouter", **champs)


def test_JE1_outil_manuel(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    assert ajouter(s, dossier, nom="Pixel LinkedIn", categorie="publicite", situation="avant", pourquoi="", que_faire="",
                   note_interne="NOTE-MANUELLE-ABC").status == 303
    page = page_client(s, dossier)
    assert "Pixel LinkedIn" in sections(page)["a-corriger"]
    bloc = bloc_outil(page, "Pixel LinkedIn")
    assert CATEGORIES_ATTENDUES["publicite"][1] in bloc and sans(CATEGORIES_ATTENDUES["publicite"][2]) in bloc
    assert "constaté manuellement" in bloc and "NOTE-MANUELLE-ABC" not in page
    assert resume(page) == RESUME_PLUSIEURS.format(n=4)
    assert "Pixel LinkedIn" in page_technique(s, dossier)


def test_JE1_textes_saisis_et_autres_situations(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    ajouter(s, dossier, nom="Outil A", categorie="audience", situation="confirmer", pourquoi="Mon pourquoi.", que_faire="")
    ajouter(s, dossier, nom="Outil B", categorie="emailing", situation="attend", pourquoi="", que_faire="")
    sec = sections(page_client(s, dossier))
    assert "Outil A" in sec["a-confirmer"] and "Outil B" in sec["deja-en-regle"]
    assert "Mon pourquoi." in bloc_outil(page_client(s, dossier), "Outil A")


@pytest.mark.parametrize("champs", [
    {"nom": "", "categorie": "publicite", "situation": "avant"},
    {"nom": "   ", "categorie": "publicite", "situation": "avant"},
    {"nom": "X", "categorie": "technique", "situation": "avant"},
    {"nom": "X", "categorie": "bandeau", "situation": "avant"},
    {"nom": "X", "categorie": "inexistante", "situation": "avant"},
    {"nom": "X", "categorie": "publicite", "situation": "jamais"},
    {"nom": "X", "categorie": "publicite", "situation": ""},
])
def test_JE2_refus(s, tmp_path, champs):
    dossier = analyser(s, kamato(tmp_path))
    r = ajouter(s, dossier, **champs)
    assert r.status == 400
    assert re.search(r"« (nom|categorie|situation) »", r.lisible)
    assert not (dossier / "annotations.json").exists()


def test_JE3_suppression(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    brut = (dossier / "analyse.json").read_bytes()
    ajouter(s, dossier, nom="Pixel LinkedIn", categorie="publicite", situation="avant")
    ident = annotations(dossier)["manuelles"][0]["id"]
    assert post_form(s, dossier, "supprimer", id=ident).status == 303
    assert annotations(dossier)["manuelles"] == []
    assert "Pixel LinkedIn" not in page_client(s, dossier) and "Pixel LinkedIn" not in page_technique(s, dossier)
    assert (dossier / "analyse.json").read_bytes() == brut
    assert post_form(s, dossier, "supprimer", id="m999").status == 400


# ---------- JF : export ----------

def test_JF1_export_autonome(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    annoter(s, dossier, "rapport", conclusion="Conclusion.")
    assert post_form(s, dossier, "exporter").status == 303
    fichiers = list((dossier / "exports").iterdir())
    assert [f.name for f in fichiers] == ["client-2026-12-16_100000.html"]
    contenu = fichiers[0].read_bytes()
    assert b"\r" not in contenu
    exporte = contenu.decode("utf-8")
    assert "<nav" not in exporte and "jeton" not in exporte.lower() and s.jeton not in exporte
    assert not re.search(r"(?:href|action)\s*=", exporte, re.I)
    assert all(v.startswith("data:") for v in re.findall(r'src="([^"]*)"|url\(([^)]*)\)', exporte) for v in v if v)
    assert "http://" not in exporte and "https://" not in exporte and "//" not in visible(exporte)
    assert "<style" in exporte and "Diagnostic cookies et traceurs" in exporte
    assert rapport_main(exporte) == rapport_main(page_client(s, dossier))
    technique = page_technique(s, dossier)
    lien = f'{base(dossier)}/export/client-2026-12-16_100000.html'
    assert f'href="{lien}"' in technique
    ouvert = get(s, lien)
    assert ouvert.status == 200 and ouvert.octets == contenu


def test_JF2_export_fige_et_nouveaux_fichiers(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    post_form(s, dossier, "exporter")
    premier = dossier / "exports" / "client-2026-12-16_100000.html"
    avant = premier.read_bytes()
    annoter(s, dossier, K_VIMEO, verdict="faux_positif")
    assert premier.read_bytes() == avant
    post_form(s, dossier, "exporter")  # même seconde : suffixe -2
    assert sorted(p.name for p in (dossier / "exports").iterdir()) == ["client-2026-12-16_100000-2.html",
                                                                       "client-2026-12-16_100000.html"]
    assert premier.read_bytes() == avant
    assert '<strong class="nom">Vimeo</strong>' in avant.decode("utf-8")
    assert '<strong class="nom">Vimeo</strong>' not in (dossier / "exports" / "client-2026-12-16_100000-2.html").read_text(encoding="utf-8")
    s.horloge["t"] += timedelta(seconds=5)
    post_form(s, dossier, "exporter")
    assert (dossier / "exports" / "client-2026-12-16_100005.html").is_file()


def test_JF4_annotations_illisibles_aucun_export(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    (dossier / "annotations.json").write_bytes(b"pas du json")
    assert post_form(s, dossier, "exporter").status == 409
    assert not (dossier / "exports").exists()


# ---------- JG : catalogue et non-régression ----------

def noms_nommables():
    from shopify_consent import detect, model
    noms = {n for n, *_ in detect.SIGNATURES}
    noms |= {model.GOOGLE_ADS, model.GOOGLE_NON_IDENTIFIE, model.INCONNU, model.BIBLIOTHEQUE} | set(model.CMPS)
    for fonction in (detect.tracker_for_url, detect._nom_noscript, detect._google_tag):  # un traceur ajouté ici sans SIGNATURES est vu aussi
        for noeud in ast.walk(ast.parse(inspect.getsource(fonction).lstrip())):
            if isinstance(noeud, ast.Return) and isinstance(noeud.value, ast.Constant) and isinstance(noeud.value.value, str):
                noms.add(noeud.value.value)
    return noms


def test_JG1_chaque_traceur_nommable_a_une_entree():
    from shopify_consent.web import catalogue
    manquants = sorted(n for n in noms_nommables() if n not in catalogue.TRACEURS)
    assert not manquants, f"entrée de catalogue manquante dans catalogue.TRACEURS : {manquants}"
    for nom, entree in catalogue.TRACEURS.items():
        assert entree.categorie in catalogue.CATEGORIES, nom
        assert entree.description.strip(), nom
    for cle, categorie in catalogue.CATEGORIES.items():
        assert categorie.libelle.strip() and categorie.pourquoi.strip() and categorie.que_faire.strip(), cle


def test_JG1_skill_et_claude_md_mentionnent_le_catalogue():
    skill = (ROOT / ".claude" / "skills" / "ajouter-traceur" / "SKILL.md").read_bytes().decode("utf-8")
    assert "web/catalogue.py" in skill and "TRACEURS" in skill and "CATEGORIES" in skill
    claude = (ROOT / "CLAUDE.md").read_bytes().decode("utf-8")
    assert "web/catalogue.py" in claude


def test_JG2_textes_du_catalogue_a_l_identique():
    from shopify_consent.web import catalogue
    assert set(catalogue.CATEGORIES) == set(CATEGORIES_ATTENDUES)
    for cle, (libelle, pourquoi, que_faire) in CATEGORIES_ATTENDUES.items():
        c = catalogue.CATEGORIES[cle]
        assert (c.libelle, c.pourquoi, c.que_faire) == (libelle, pourquoi, que_faire), cle
    assert set(catalogue.TRACEURS) == set(TRACEURS_ATTENDUS)
    for cle, (nom, categorie, description) in TRACEURS_ATTENDUS.items():
        t = catalogue.TRACEURS[cle]
        assert (t.nom, t.categorie, t.description) == (nom, categorie, description), cle
    assert dict(catalogue.SITUATIONS) == SITUATIONS_ATTENDUES
    assert catalogue.RESUME_ZERO == RESUME_ZERO


def test_JG4_readme():
    readme = (ROOT / "README.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    web = re.search(r"^## Interface web\n(.*?)(?=^## )", readme, re.S | re.M).group(1)
    for mot in ("annotations.json", "exports/", "version client", "aperçu", "nouvel onglet"):
        assert mot in web, mot
    limites = re.search(r"^## Limites connues\n(.*?)(?=^## )", readme, re.S | re.M).group(1)
    for mot in ("avis juridique", "domaine", "V2.9", "PDF", "navigateur"):
        assert mot in limites, mot
