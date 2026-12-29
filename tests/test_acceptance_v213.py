"""Critères V2.13 : NA1 à NA5, lecture du JSON que Shopify accepte (virgules finales, commentaires // et /* */).

Chaque test écrit un mini-thème dans tmp_path (octets UTF-8) et lit la sortie du CLI (UTF-8, CRLF ramenés à LF).
Le texte anglais du module json change selon la version de Python : seuls le début de la raison (« JSON invalide »)
et le numéro de ligne (« line N ») sont comparés.
"""
import json
import re

import pytest

from test_acceptance_v26 import (FIXTURES, UUID, _readme, _section, analyser, app, lancer, modele, page, reglages, theme)

REGLAGES = "config/settings_data.json"
FBQ = page("<script>\nfbq('init', '1');\n</script>")

# Même forme que le fichier de la répétition du 29/12 : « ], » suivi de « } ».
HEADER_GROUP = """{
  "type": "header",
  "name": "Header group",
  "sections": {
    "header": {
      "type": "header",
      "settings": {}
    }
  },
  "order": [
    "header"
  ],
}
"""


def avec_app(handle, gabarit):
    return gabarit.replace("@APP@", f"shopify://apps/{handle}/blocks/embed/{UUID}")


GABARITS = {
    "virgules finales": '{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@", "settings": {},},},},}, "order": ["s",],}\n',
    "virgule finale puis espaces et lignes": '{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@"} , \n\n }}}}\n',
    "commentaire de ligne en tête": '// tête\n{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@"}}}}}\n',
    "commentaires de ligne partout": ('{ // a\n"sections": // b\n{"s": {"type": "x", // c\n"blocks": {"b": {"type": "@APP@" // d\n}}}}\n'
                                      '} // e'),
    "commentaires de bloc partout": ('/* a *//* b */{/**/"sections"/* c */:/* d\n * e\n */{"s": {"type": "x", "blocks": {"b": '
                                     '{"type": /***/"@APP@"/* f */}}}}}/* fin */\n'),
    "commentaires entre la virgule et la fermeture": ('{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@", // a\n'
                                                      '/* b */ }, /* c */ }}}, "order": ["s", // d\n]}\n'),
    "guillemets et accolades dans les commentaires": ('{ // l\'"app" } ,}\n/* "non fermé { [ // */ "sections": {"s": {"type": "x", '
                                                      '"blocks": {"b": {"type": "@APP@"}}}}}\n'),
    "élément désactivé en commentaire": ('{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@"},\n'
                                         '// "c": {"type": "shopify://apps/fantome/blocks/embed/1"}\n}}}}\n'),
    "fins de ligne CRLF": '{ // a\r\n"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@"},},},},\r\n}\r\n',
    "BOM": '\ufeff// a\n{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@"},}}}}\n',
}


# ---------- NA1 : nominal ----------

def test_NA1_groupe_de_sections_de_la_repetition(tmp_path):
    code, data = analyser(theme(tmp_path, FBQ, {"sections/header-group.json": HEADER_GROUP}))
    assert data["non_analyses"] == []
    assert code == 1


@pytest.mark.parametrize("chemin", ["templates/product.json", "templates/customers/login.json", "sections/header-group.json"])
@pytest.mark.parametrize("cas", GABARITS)
def test_NA1_templates_et_sections(tmp_path, cas, chemin):
    code, data = analyser(theme(tmp_path, fichiers={chemin: avec_app("mon-app", GABARITS[cas])}))
    assert data["non_analyses"] == []
    assert data["apps_blocs"] == ["mon-app"]
    assert code == 0


@pytest.mark.parametrize("cas", GABARITS)
def test_NA1_settings_data(tmp_path, cas):
    """Le même contenu sert de `current` : app en bloc (sections) ; un app embed est ajouté dans blocks."""
    corps = avec_app("mon-app", GABARITS[cas]).removeprefix("\ufeff")
    embed = avec_app("mon-embed", '{"e": {"type": "@APP@", "disabled": false,},}')
    texte = '{"current": /* x */ "P", "presets": {"P": ' + corps.replace(
        '"sections"', f'"blocks": {embed}, "sections"', 1) + "\n,}, // fin\n}\n"
    if "\ufeff" in GABARITS[cas]:
        texte = "\ufeff" + texte
    code, data = analyser(theme(tmp_path, fichiers={REGLAGES: texte}))
    assert data["non_analyses"] == []
    assert data["apps_actives"] == ["mon-embed"]
    assert data["apps_blocs"] == ["mon-app"]
    assert code == 0


def test_NA1_app_de_banniere_lue_malgre_une_virgule_finale(tmp_path):
    """Avant la V2.13, l'app de bannière était manquée : la règle (c) ne s'appliquait pas."""
    texte = avec_app("cookie-bar", '{"current": {"blocks": {"b": {"type": "@APP@", "disabled": false,},},},}\n')
    code, data = analyser(theme(tmp_path, FBQ, {REGLAGES: texte}))
    assert data["apps_actives"] == ["cookie-bar"]
    assert [t.get("condition") for t in data["trouvailles"]] == ["app_cmp_a_verifier"]
    assert code == 0


# ---------- NA2 : négatif, chaînes intactes ----------

@pytest.mark.parametrize("piege", [
    "https://exemple.com/a", "// pas un commentaire", "/* pas un commentaire */", "/* non fermé", "*/", "a,}", "a,]", "a, }",
    'guillemet " // échappé', 'fin \\', '\\" ,} // /*',
])
def test_NA2_chaine_piege_sans_effet(tmp_path, piege):
    """La chaîne piège est posée comme valeur ET comme clé, juste avant l'app ; une virgule finale suit."""
    p = json.dumps(piege, ensure_ascii=False)
    texte = avec_app("mon-app", '{"sections": {"s": {"type": "x", "settings": {"t": ' + p + ", " + p + ': [' + p
                     + ',]}, "blocks": {"b": {"type": "@APP@"},}}}}\n')
    code, data = analyser(theme(tmp_path, fichiers={"templates/index.json": texte}))
    assert data["non_analyses"] == []
    assert data["apps_blocs"] == ["mon-app"]
    assert code == 0


@pytest.mark.parametrize("handle", ["a,}b", "a,]b", "a, }b", "a*b", "a /* x */ b"])
def test_NA2_contenu_des_chaines_non_modifie(tmp_path, handle):
    """Le handle affiché vient de la chaîne : il prouve qu'elle n'a pas été touchée."""
    handle = handle.replace("/", "\\u002f")  # « / » séparerait le handle : échappé, il doit rester sans effet sur le reste
    texte = avec_app(handle, '{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@",},}}}}\n')
    strict = avec_app(handle, '{"sections": {"s": {"type": "x", "blocks": {"b": {"type": "@APP@"}}}}}\n')
    attendu = analyser(theme(tmp_path / "strict", fichiers={"templates/index.json": strict}))
    assert analyser(theme(tmp_path / "tolerant", fichiers={"templates/index.json": texte})) == attendu


# ---------- NA3 : échec, JSON vraiment cassé ----------

CASSES = {
    "accolade manquante": ('{\n"sections": {\n"a": {}\n', None),
    "deux virgules dans un objet": ('{\n"sections": {\n"a": {},,\n"b": {}}}\n', 3),
    "deux virgules finales dans un objet": ('{\n"sections": {\n"a": {},,\n}}\n', 3),
    "deux virgules dans une liste": ('{\n"sections": {},\n"order": ["a",, "b"]}\n', 3),
    "deux virgules finales dans une liste": ('{\n"sections": {},\n"order": ["a",,]}\n', 3),
    "virgules séparées par un commentaire": ('{\n"sections": {},\n"order": ["a", /* x */ ,]}\n', 3),
    "virgule seule dans une liste": ('{\n"sections": {},\n"order": [,]}\n', 3),
    "virgule seule dans un objet": ('{\n"order": [],\n"sections": {,}}\n', 3),
    "valeur absente avant la virgule finale": ('{\n"order": [],\n"sections": ,}\n', 3),
    "commentaire non fermé": ('{\n"order": [],\n/* jamais fermé\n"sections": {}\n}\n', 3),
    "commentaire de tête non fermé": ('\n/* jamais fermé\n{}\n', 2),
    "commentaire /*/ non fermé": ('{\n"order": [],\n/*/\n"sections": {}\n}\n', 3),
    "commentaire dans un mot": ('{\n"order": [],\n"sections": nu/* x */ll}\n', 3),
    "barre seule": ('{\n"order": [], /\n"sections": {}}\n', 2),
    "virgule manquante": ('{\n"order": []\n"sections": {}}\n', 3),
    "chaîne non fermée": ('{\n"order": [],\n"sections: {}}\n', 3),
    "texte après la racine": ('{\n"sections": {}\n}\n{}\n', 4),
    "ligne juste après un commentaire de tête": ('/*\n * auto\n */\n{\n"order": [],,\n"sections": {}}\n', 5),
    "ligne juste après des commentaires et virgules": ('// a\n/* b\n c */ {\n"order": ["x",\n],\n"sections": {},,\n}\n', 6),
}


@pytest.mark.parametrize("chemin", ["templates/index.json", "sections/header-group.json", REGLAGES])
@pytest.mark.parametrize("cas", CASSES)
def test_NA3_json_casse_non_analyse_avec_la_ligne_d_origine(tmp_path, cas, chemin):
    texte, ligne = CASSES[cas]
    code, data = analyser(theme(tmp_path, FBQ, {chemin: texte}))
    assert code == 2
    assert [u["fichier"] for u in data["non_analyses"]] == [chemin]
    raison = data["non_analyses"][0]["raison"]
    assert raison.startswith("JSON invalide : ")
    trouve = re.search(r"\bline (\d+) column \d+", raison)
    assert trouve, raison
    if ligne is not None:
        assert int(trouve.group(1)) == ligne, raison
    assert [t["traceur"] for t in data["trouvailles"]] == ["Meta Pixel"]


def test_NA3_commentaire_non_ferme_nomme_dans_la_raison(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"templates/index.json": '{}\n/* x\n'}))
    assert code == 2
    assert "commentaire non fermé" in data["non_analyses"][0]["raison"]


# ---------- NA4 : non-régression ----------

def test_NA4_json_strict_meme_sortie_que_sa_forme_toleree(tmp_path):
    sections = {"s": {"type": "x", "blocks": {"b": app("mon-app"), "c": {**app("coupee"), "disabled": True}}}}
    reglage = reglages(blocks={"e": app("klaviyo")})
    stricte = theme(tmp_path / "a", FBQ, {"templates/index.json": modele(sections), REGLAGES: reglage})
    toleree = theme(tmp_path / "b", FBQ, {
        "templates/index.json": "// x\n" + modele(sections).rstrip()[:-1] + ", /* y */ }\n",
        REGLAGES: "/* x */ " + reglage.rstrip()[:-1] + ",}\n"})
    assert lancer(stricte, "--json") == lancer(toleree, "--json")
    assert lancer(stricte) == lancer(toleree)


def test_NA4_dawn_inchange():
    code, data = analyser(FIXTURES / "e1_dawn")
    assert (code, data["non_analyses"]) == (0, [])


# ---------- README ----------

def test_README_v213():
    readme = _readme()
    for paragraphe in ("**Apps posées en bloc de section (HB).**", "**Apps actives (app embed).**"):
        texte = readme.split(paragraphe, 1)[1].split("\n", 1)[0]
        assert "virgules finales" in texte and "`//`" in texte and "`/* … */`" in texte, paragraphe
        assert "de tête toléré" not in texte, paragraphe
    assert "https://shopify.dev/changelog/json-is-better-on-liquid-themes-now" in readme
    assert "virgules finales" in _section("Limites connues")
