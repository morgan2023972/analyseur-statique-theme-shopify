"""Rendu Markdown limité du corps d'une fiche. Tout texte est échappé avant d'être mis en forme : aucun HTML venu de la
fiche n'arrive tel quel dans la page.

Grammaire : titres « # », « ## », « ### » (à la première colonne, suivis d'une espace) ; listes « - » et « 1. »
(l'indentation est ignorée : pas de sous-listes) ; blocs de code entre lignes « ``` » ; paragraphes séparés par une ligne
vide. En ligne : `code`, **gras**, [À VÉRIFIER …] et les URL https://. Rien d'autre (ni italique, ni lien Markdown)."""
import html
import re

TITRE_RE = re.compile(r"(#{1,3}) +(\S.*)")
PUCE_RE = re.compile(r"\s*- +(\S.*)")
NUMERO_RE = re.compile(r"\s*(\d+)\. +(\S.*)")
CODE_RE = re.compile(r"`([^`\n]+)`")
MARQUEUR_RE = re.compile(r"\[À VÉRIFIER[^\]]*\]")
URL_RE = re.compile(r"https://[^\s<>\"'\])]+")
GRAS_RE = re.compile(r"\*\*(.+?)\*\*")
FIN_URL = ".,;:!?*"
CLOTURE = "```"


def _gras(texte):
    sortie, pos = [], 0
    for m in GRAS_RE.finditer(texte):
        sortie.append(html.escape(texte[pos:m.start()]))
        sortie.append(f"<strong>{html.escape(m.group(1))}</strong>")
        pos = m.end()
    sortie.append(html.escape(texte[pos:]))
    return "".join(sortie)


def _liens(texte):
    """Texte sans code ni marqueur : liens https:// (jamais de gras dedans), le reste en gras possible."""
    sortie, pos = [], 0
    for m in URL_RE.finditer(texte):
        url = m.group(0).rstrip(FIN_URL)
        if len(url) <= len("https://") or m.start() < pos:
            continue
        sortie.append(_gras(texte[pos:m.start()]))
        sortie.append(f'<a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">{html.escape(url)}</a>')
        pos = m.start() + len(url)
    sortie.append(_gras(texte[pos:]))
    return "".join(sortie)


def _hors_code(texte):
    sortie, pos = [], 0
    for m in MARQUEUR_RE.finditer(texte):
        sortie.append(_liens(texte[pos:m.start()]))
        sortie.append(f'<mark class="a-verifier">{_liens(m.group(0))}</mark>')
        pos = m.end()
    sortie.append(_liens(texte[pos:]))
    return "".join(sortie)


def ligne(texte):
    """Mise en forme d'un texte brut : `code` d'abord (contenu seulement échappé), puis marqueurs, liens et gras."""
    sortie, pos = [], 0
    for m in CODE_RE.finditer(texte):
        sortie.append(_hors_code(texte[pos:m.start()]))
        sortie.append(f"<code>{html.escape(m.group(1))}</code>")
        pos = m.end()
    sortie.append(_hors_code(texte[pos:]))
    return "".join(sortie)


def rendu(corps):
    sortie = []
    paragraphe = []
    liste = None  # (balise, numéro de départ, éléments)
    code = None  # lignes du bloc de code ouvert

    def fermer():
        nonlocal paragraphe, liste
        if paragraphe:
            sortie.append("<p>" + ligne("\n".join(paragraphe)) + "</p>")
            paragraphe = []
        if liste:
            balise, debut, items = liste
            ouvrant = f'<ol start="{debut}">' if balise == "ol" and debut != 1 else f"<{balise}>"
            sortie.append(ouvrant + "\n" + "\n".join(f"<li>{ligne(i)}</li>" for i in items) + f"\n</{balise}>")
            liste = None

    def bloc_code():
        sortie.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")

    for brut in corps.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if code is not None:
            if brut.startswith(CLOTURE):
                bloc_code()
                code = None
            else:
                code.append(brut)
            continue
        if brut.startswith(CLOTURE):
            fermer()
            code = []
            continue
        if not brut.strip():
            fermer()
            continue
        titre = TITRE_RE.fullmatch(brut)
        if titre:
            fermer()
            niveau = len(titre.group(1)) + 1  # le titre de la fiche est le <h1> de la page
            sortie.append(f"<h{niveau}>{ligne(titre.group(2).strip())}</h{niveau}>")
            continue
        puce, numero = PUCE_RE.fullmatch(brut), NUMERO_RE.fullmatch(brut)
        if puce or numero:
            balise, depart, texte = ("ul", None, puce.group(1)) if puce else ("ol", int(numero.group(1)), numero.group(2))
            if not (liste and liste[0] == balise):
                fermer()
                liste = (balise, depart, [])  # une liste numérotée garde le numéro écrit de son premier élément
            liste[2].append(texte.strip())
            continue
        if liste:
            fermer()
        paragraphe.append(brut.strip())
    if code is not None:  # bloc non fermé : jusqu'à la fin
        bloc_code()
    fermer()
    return "\n".join(sortie)
