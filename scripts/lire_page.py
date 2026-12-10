"""Lit une page web statique et affiche son texte exact (UTF-8, fins de ligne LF) : outil de lecture de l'agent de l'usine.

Usage : python scripts/lire_page.py <url https> [--chaine-json CLE] [--delai SECONDES]
Contrairement à un résumé, le texte n'est ni reformaté ni réduit : le contenu des blocs <pre> (espaces,
tabulations, lignes vides) est rendu octet pour octet. <br> donne un saut de ligne ; <script>, <style> et
les commentaires ne sont pas du texte. Aucune exécution de JavaScript.
--chaine-json CLE : affiche, décodées, les chaînes JSON de valeur de la clé CLE trouvées dans le texte
(exemples d'API où le snippet est une chaîne échappée : \\n, \\", \\uXXXX), une par occurrence.
Refus sans requête (code 2) : URL non https, adresse IP, localhost, nom sans point, identifiants dans l'URL.
Chaque redirection est contrôlée de la même façon.
Codes : 0 texte affiché ; 2 tout le reste (URL refusée, 404, délai dépassé, page sans texte, type non textuel,
clé JSON absente) avec un message sur stderr. Un code 2 compte comme une page essayée.
"""
import argparse
import codecs
import http.client
import ipaddress
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

DELAI = 20
TAILLE_MAX = 10 * 1024 * 1024
IGNORES = {"script", "style", "template"}
BLOCS = {"address", "article", "aside", "blockquote", "body", "caption", "dd", "details", "div", "dl", "dt",
         "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "head",
         "header", "hr", "html", "li", "main", "nav", "ol", "option", "p", "pre", "section", "summary", "table",
         "tbody", "td", "tfoot", "th", "thead", "title", "tr", "ul"}
TYPES_HTML = {"text/html", "application/xhtml+xml"}
TYPES_BRUTS = {"application/json", "application/javascript", "application/xml", "application/x-javascript"}
ETIQUETTE_HEX = re.compile(r"0x[0-9a-f]*")


class ErreurPage(Exception):
    """Page illisible ou URL refusée : code 2, message sur stderr."""


def verifier_url(url):
    """Lève ErreurPage sauf pour une URL https vers un nom de domaine public."""
    if not isinstance(url, str) or not url:
        raise ErreurPage("URL manquante")
    if any(ord(c) <= 32 or ord(c) == 127 for c in url):
        raise ErreurPage("URL refusée : espace ou caractère de contrôle")
    try:
        p = urllib.parse.urlsplit(url)
        hote, _ = p.hostname, p.port
    except ValueError:
        raise ErreurPage("URL refusée : adresse invalide")
    if p.scheme.lower() != "https":
        raise ErreurPage(f"URL refusée : schéma « {p.scheme or 'aucun'} », https seulement")
    if p.username is not None or p.password is not None or "@" in p.netloc:
        raise ErreurPage("URL refusée : identifiants dans l'URL")
    if not hote:
        raise ErreurPage("URL refusée : pas de nom de domaine")
    h = hote.rstrip(".").lower()
    if h == "localhost" or h.endswith(".localhost"):
        raise ErreurPage("URL refusée : localhost")
    try:
        ipaddress.ip_address(h)
    except ValueError:
        pass
    else:
        raise ErreurPage("URL refusée : adresse IP")
    etiquettes = h.split(".")
    if len(etiquettes) < 2:
        raise ErreurPage("URL refusée : nom sans point (réseau interne ?)")
    if all(e.isdigit() or ETIQUETTE_HEX.fullmatch(e) for e in etiquettes):
        raise ErreurPage("URL refusée : adresse IP écrite sous forme numérique")


class RedirectionSure(urllib.request.HTTPRedirectHandler):
    """Chaque redirection est contrôlée comme l'URL de départ."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        verifier_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def ouvrir(url, delai):
    opener = urllib.request.build_opener(RedirectionSure())
    req = urllib.request.Request(url, headers={
        "User-Agent": "lire-page/1.0",
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.8,text/plain;q=0.5",
        "Accept-Language": "en,fr;q=0.8",
    })
    return opener.open(req, timeout=delai)


def lire_corps(reponse, delai):
    fin = time.monotonic() + max(delai, 1) * 3
    morceaux, total = [], 0
    while True:
        if time.monotonic() > fin:
            raise TimeoutError("délai dépassé pendant la lecture")
        bloc = reponse.read(65536)
        if not bloc:
            break
        total += len(bloc)
        if total > TAILLE_MAX:
            raise ErreurPage(f"page trop grande (plus de {TAILLE_MAX} octets)")
        morceaux.append(bloc)
    return b"".join(morceaux)


def decoder(octets, charset):
    if charset is None:
        m = re.search(rb"<meta[^>]+charset\s*=\s*[\"']?\s*([A-Za-z0-9_.:-]+)", octets[:4096], re.I)
        charset = m.group(1).decode("ascii") if m else "utf-8"
    try:
        codecs.lookup(charset)
    except LookupError:
        charset = "utf-8"
    texte = octets.decode(charset, errors="replace")
    return texte.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")


class Extracteur(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.morceaux = []
        self.ignore = 0
        self.pre = 0

    def saut(self):
        if self.morceaux and not self.morceaux[-1].endswith("\n"):
            self.morceaux.append("\n")

    def handle_starttag(self, tag, attrs):
        if tag in IGNORES:
            self.ignore += 1
        elif self.ignore:
            return
        elif tag == "br":
            self.morceaux.append("\n")
        elif tag == "pre":
            self.saut()
            self.pre += 1
        elif tag in BLOCS and not self.pre:
            self.saut()

    def handle_endtag(self, tag):
        if tag in IGNORES:
            self.ignore = max(0, self.ignore - 1)
        elif self.ignore:
            return
        elif tag == "pre":
            self.pre = max(0, self.pre - 1)
            self.saut()
        elif tag in BLOCS and not self.pre:
            self.saut()

    def handle_data(self, data):
        if not self.ignore:
            self.morceaux.append(data)


def texte_de_html(texte):
    ex = Extracteur()
    ex.feed(texte)
    ex.close()
    return "".join(ex.morceaux)


def chaines_json(texte, cle):
    """Valeurs décodées des chaînes JSON `"cle": "..."` du texte, dans l'ordre."""
    motif = re.compile(r'"' + re.escape(cle) + r'"\s*:\s*"((?:[^"\\]|\\.)*)"', re.S)
    valeurs = []
    for m in motif.finditer(texte):
        try:
            valeurs.append(json.loads('"' + m.group(1) + '"'))
        except ValueError as e:
            raise ErreurPage(f"chaîne JSON invalide pour la clé « {cle} » : {e}")
    return valeurs


def lire(url, delai, ouvreur, cle_json=None):
    verifier_url(url)
    reponse = ouvreur(url, delai)
    verifier_url(reponse.geturl())  # URL finale, après les redirections
    type_ = reponse.headers.get_content_type()
    octets = lire_corps(reponse, delai)
    texte = decoder(octets, reponse.headers.get_content_charset())
    if type_ in TYPES_HTML:
        texte = texte_de_html(texte)
    elif type_.startswith("text/") or type_ in TYPES_BRUTS:
        pass
    else:
        raise ErreurPage(f"type de contenu non textuel : {type_}")
    if not texte.strip():
        raise ErreurPage("page sans texte (contenu vide ou rendu par JavaScript)")
    if cle_json is not None:
        valeurs = chaines_json(texte, cle_json)
        if not valeurs:
            raise ErreurPage(f"aucune chaîne JSON pour la clé « {cle_json} » dans la page")
        return "".join(v + "\n" for v in valeurs)
    return texte if texte.endswith("\n") else texte + "\n"


def main(argv=None, sortie=None, ouvreur=None):
    ap = argparse.ArgumentParser(prog="lire_page.py", description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--chaine-json", metavar="CLE", help="affiche les chaînes JSON de la clé CLE, décodées")
    ap.add_argument("--delai", type=float, default=DELAI, help=f"délai réseau en secondes (défaut {DELAI})")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    try:
        texte = lire(args.url, args.delai, ouvreur or ouvrir, args.chaine_json)
    except ErreurPage as e:
        print(f"lire_page : {e}", file=sys.stderr)
        return 2
    except urllib.error.HTTPError as e:
        print(f"lire_page : HTTP {e.code} pour {args.url}", file=sys.stderr)
        return 2
    except (OSError, http.client.HTTPException, ValueError) as e:
        print(f"lire_page : échec de lecture de {args.url} : {type(e).__name__} : {e}", file=sys.stderr)
        return 2
    flux = sortie if sortie is not None else sys.stdout.buffer
    flux.write(texte.encode("utf-8"))
    flux.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
