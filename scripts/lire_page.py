"""Lit une page web et affiche son texte exact (UTF-8, fins de ligne LF) : outil de lecture de l'agent de l'usine.

Usage : python scripts/lire_page.py <url https> [--chaine-json CLE] [--delai SECONDES] [--navigateur] [--liens]
Contrairement à un résumé, le texte n'est ni reformaté ni réduit : le contenu des blocs <pre> (espaces,
tabulations, lignes vides) est rendu octet pour octet. <br> donne un saut de ligne ; <script>, <style> et
les commentaires ne sont pas du texte. Par défaut, aucune exécution de JavaScript.
--navigateur : charge la page dans Chromium headless (Playwright, importé seulement avec cette option), attend la
fin du chargement (wait_until="load") puis la stabilité du texte (1 s sans changement, 5 s au plus), et lit le DOM
rendu avec les mêmes règles d'extraction. Délai par défaut 30 s. Aucun contournement anti-robot : navigateur par
défaut, ni identifiants, ni cookies, ni résolution de captcha ; un 401/403 donne le code 2. Chaque requête du
navigateur (redirections et sous-ressources comprises) est contrôlée comme l'URL de départ.
LIRE_PAGE_HOTE_TEST=127.0.0.1:<port> (réservé aux tests) : avec --navigateur seulement, autorise en plus l'URL
http://127.0.0.1:<port>/... exacte ; toute autre valeur n'autorise rien.
--chaine-json CLE : affiche, décodées, les chaînes JSON de valeur de la clé CLE trouvées dans le texte
(exemples d'API où le snippet est une chaîne échappée : \\n, \\", \\uXXXX), une par occurrence.
--liens : au lieu du texte, affiche les liens <a href> de la page (statique, ou rendue avec --navigateur), une ligne par
lien : « URL absolue<TAB>texte du lien » (espaces regroupés). Les URL sont calculées depuis l'URL finale de la page, ou
depuis <base href> ; seuls http et https sont gardés (ni mailto:, ni javascript:, ni ancre seule) ; le fragment est
retiré et les doublons aussi (le premier est gardé) ; rien n'est pris dans <script>, <style> ni <template>. Page sans
lien : sortie vide, code 0 (un message sur stderr). Incompatible avec --chaine-json (code 2). Même contrôle d'URL, mêmes
codes d'échec que la lecture du texte.
PDF : un document PDF (Content-Type application/pdf, ou contenu commençant par %PDF-) est lu avec pypdf, importé
seulement pour un PDF : le texte des pages, dans l'ordre, sort comme celui d'une page web (--chaine-json s'applique ;
--liens donne une sortie vide). Code 2 : pypdf absent (pip install pypdf), PDF corrompu, tronqué ou chiffré, PDF sans
texte (scanné : aucune reconnaissance de caractères), PDF de plus de PAGES_PDF_MAX pages. --navigateur ne lit pas les PDF.
Refus sans requête (code 2) : URL non https, adresse IP, localhost, nom sans point, identifiants dans l'URL.
Chaque redirection est contrôlée de la même façon.
Codes : 0 texte affiché ; 2 tout le reste (URL refusée, 404, 401/403, délai dépassé, page sans texte, type non
textuel, clé JSON absente, Playwright ou pypdf absent, PDF illisible ou sans texte) avec un message sur stderr.
Un code 2 compte comme une page essayée.
"""
import argparse
import codecs
import http.client
import io
import ipaddress
import json
import logging
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

DELAI = 20
DELAI_NAVIGATEUR = 30
STABLE_S = 1.0            # texte inchangé pendant 1 s : la page est jugée rendue
ATTENTE_STABLE_MAX = 5.0  # plafond de l'attente de stabilité, après le chargement
PAS_STABLE_S = 0.25
VARIABLE_HOTE_TEST = "LIRE_PAGE_HOTE_TEST"
SCHEMAS_LOCAUX_SURS = {"data", "blob", "about"}  # aucune requête réseau
TAILLE_MAX = 10 * 1024 * 1024
PAGES_PDF_MAX = 200
IGNORES = {"script", "style", "template"}
BLOCS = {"address", "article", "aside", "blockquote", "body", "caption", "dd", "details", "div", "dl", "dt",
         "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "head",
         "header", "hr", "html", "li", "main", "nav", "ol", "option", "p", "pre", "section", "summary", "table",
         "tbody", "td", "tfoot", "th", "thead", "title", "tr", "ul"}
TYPES_HTML = {"text/html", "application/xhtml+xml"}
TYPES_BRUTS = {"application/json", "application/javascript", "application/xml", "application/x-javascript"}
TYPES_PDF = {"application/pdf", "application/x-pdf"}
ENTETE_PDF = b"%PDF-"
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


def verifier_url_navigateur(url):
    """verifier_url, plus l'exception de test : http://127.0.0.1:<port> exactement égal à LIRE_PAGE_HOTE_TEST."""
    valeur = os.environ.get(VARIABLE_HOTE_TEST, "")
    m = re.fullmatch(r"127\.0\.0\.1:([0-9]{1,5})", valeur)
    if m and int(m.group(1)) <= 65535 and not any(ord(c) <= 32 or ord(c) == 127 for c in url):
        try:
            p = urllib.parse.urlsplit(url)
            exact = p.scheme == "http" and p.netloc == valeur and p.port == int(m.group(1))
        except ValueError:
            exact = False
        if exact:
            return
    verifier_url(url)


class RedirectionSure(urllib.request.HTTPRedirectHandler):
    """Chaque redirection est contrôlée comme l'URL de départ."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        verifier_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def ouvrir(url, delai):
    opener = urllib.request.build_opener(RedirectionSure())
    req = urllib.request.Request(url, headers={
        "User-Agent": "lire-page/1.0",
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.8,application/pdf;q=0.8,text/plain;q=0.5",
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


class ExtracteurLiens(HTMLParser):
    """Liens <a href> et premier <base href> d'une page, hors <script>, <style> et <template>."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.liens = []  # (href, texte du lien)
        self.base = None
        self.ignore = 0
        self.courant = None  # [href, morceaux de texte] du lien ouvert

    def fermer(self):
        if self.courant is not None:
            href, morceaux = self.courant
            self.liens.append((href, " ".join("".join(morceaux).split())))
            self.courant = None

    def handle_starttag(self, tag, attrs):
        if tag in IGNORES:
            self.ignore += 1
        elif self.ignore:
            return
        elif tag == "base":
            href = dict(attrs).get("href")
            if self.base is None and href:
                self.base = href
        elif tag == "a":
            self.fermer()
            href = dict(attrs).get("href")
            if href is not None:
                self.courant = [href, []]

    def handle_endtag(self, tag):
        if tag in IGNORES:
            self.ignore = max(0, self.ignore - 1)
        elif self.ignore:
            return
        elif tag == "a":
            self.fermer()

    def handle_data(self, data):
        if not self.ignore and self.courant is not None:
            self.courant[1].append(data)


def liens_de_html(html, url_page):
    """[(URL absolue, texte)] dans l'ordre d'apparition : http(s) seulement, sans fragment, sans doublon."""
    ex = ExtracteurLiens()
    ex.feed(html)
    ex.close()
    ex.fermer()
    try:
        racine = urllib.parse.urljoin(url_page, ex.base) if ex.base else url_page
    except ValueError:
        racine = url_page
    vus, liens = set(), []
    for href, intitule in ex.liens:
        href = re.sub(r"[\t\r\n]", "", href).strip()
        if not href or href.startswith("#"):
            continue
        try:
            absolu = urllib.parse.urldefrag(urllib.parse.urljoin(racine, href))[0].replace(" ", "%20")
            p = urllib.parse.urlsplit(absolu)
        except ValueError:
            continue
        if p.scheme.lower() not in ("http", "https") or not p.netloc:
            continue
        if any(ord(c) <= 32 or ord(c) == 127 for c in absolu) or absolu in vus:
            continue
        vus.add(absolu)
        liens.append((absolu, intitule))
    return liens


def sortie_liens(html, url_page):
    return "".join(f"{url}\t{intitule}\n" for url, intitule in liens_de_html(html, url_page))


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


def lire(url, delai, ouvreur, cle_json=None, liens=False):
    verifier_url(url)
    reponse = ouvreur(url, delai)
    final = reponse.geturl()
    verifier_url(final)  # URL finale, après les redirections
    type_ = reponse.headers.get_content_type()
    octets = lire_corps(reponse, delai)
    if type_ in TYPES_PDF or octets.startswith(ENTETE_PDF):
        return "" if liens else sortie_pdf(octets, cle_json)
    texte = decoder(octets, reponse.headers.get_content_charset())
    if type_ in TYPES_HTML:
        if liens:
            return sortie_liens(texte, final)
        texte = texte_de_html(texte)
    elif type_.startswith("text/") or type_ in TYPES_BRUTS:
        if liens:
            return ""  # ni HTML ni lien
    else:
        raise ErreurPage(f"type de contenu non textuel : {type_}")
    return finaliser(texte, cle_json)


def texte_de_pdf(octets):
    """Texte des pages d'un PDF (pypdf, importé ici seulement), pages jointes par un saut de ligne."""
    try:
        import pypdf
    except ImportError:
        raise ErreurPage("pypdf n'est pas installé : impossible de lire un PDF (pip install pypdf)")
    logging.getLogger("pypdf").setLevel(logging.ERROR)  # les avertissements de pypdf ne sont pas des erreurs de lecture
    try:
        lecteur = pypdf.PdfReader(io.BytesIO(octets))
        if lecteur.is_encrypted:
            raise ErreurPage("PDF chiffré : texte illisible")
        if len(lecteur.pages) > PAGES_PDF_MAX:
            raise ErreurPage(f"PDF de plus de {PAGES_PDF_MAX} pages : refusé")
        pages = [page.extract_text() or "" for page in lecteur.pages]
    except ErreurPage:
        raise
    except Exception as e:
        raise ErreurPage(f"PDF illisible (corrompu, tronqué ou protégé) : {type(e).__name__} : {e}")
    return "\n".join(pages).replace("\r\n", "\n").replace("\r", "\n")


def sortie_pdf(octets, cle_json):
    texte = texte_de_pdf(octets)
    if not texte.strip():
        raise ErreurPage("PDF sans texte (image scannée ? aucune reconnaissance de caractères)")
    return finaliser(texte, cle_json)


def finaliser(texte, cle_json):
    """Fin commune aux deux modes : page sans texte, chaînes JSON, saut de ligne final."""
    if not texte.strip():
        raise ErreurPage("page sans texte (contenu vide ou rendu par JavaScript)")
    if cle_json is not None:
        valeurs = chaines_json(texte, cle_json)
        if not valeurs:
            raise ErreurPage(f"aucune chaîne JSON pour la clé « {cle_json} » dans la page")
        return "".join(v + "\n" for v in valeurs)
    return texte if texte.endswith("\n") else texte + "\n"


def url_refusee(url):
    try:
        verifier_url_navigateur(url)
    except ErreurPage:
        return True
    return False


def attendre_stabilite(page, erreur_playwright):
    """HTML rendu une fois stable (STABLE_S sans changement), au plus ATTENTE_STABLE_MAX après le chargement."""
    debut = time.monotonic()
    html, depuis = None, debut
    while True:
        try:
            actuel = page.content()
        except erreur_playwright:  # navigation en cours : nouvel essai au pas suivant
            actuel = html
        maintenant = time.monotonic()
        if actuel != html:
            html, depuis = actuel, maintenant
        if html is not None and (maintenant - depuis >= STABLE_S or maintenant - debut >= ATTENTE_STABLE_MAX):
            return html
        if maintenant - debut >= ATTENTE_STABLE_MAX:
            raise ErreurPage("contenu de la page indisponible")
        page.wait_for_timeout(PAS_STABLE_S * 1000)


def lire_navigateur(url, delai, cle_json=None, liens=False):
    """Lit la page rendue par Chromium headless (Playwright). Le contrôle de l'URL précède tout import."""
    verifier_url_navigateur(url)
    try:
        from playwright.sync_api import Error as ErreurPlaywright
        from playwright.sync_api import TimeoutError as DelaiPlaywright
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise ErreurPage("Playwright n'est pas installé (pip install playwright, "
                         "puis python -m playwright install chromium)")
    refuses = []

    def garde(route):
        cible = route.request.url
        if urllib.parse.urlsplit(cible).scheme.lower() in SCHEMAS_LOCAUX_SURS:
            route.continue_()
            return
        try:
            verifier_url_navigateur(cible)
        except ErreurPage as e:
            refuses.append(f"{cible} : {e}")
            route.abort()
            return
        # Chromium suit seul une redirection, sans repasser ici : la requête part donc d'ici, sans suivre la
        # redirection, et la destination est contrôlée avant que le navigateur ne la suive.
        try:
            reponse = route.fetch(max_redirects=0, timeout=delai * 1000)
        except ErreurPlaywright:
            route.abort()
            return
        destination = reponse.headers.get("location")
        if 300 <= reponse.status < 400 and destination:
            suivante = urllib.parse.urljoin(cible, destination)
            try:
                verifier_url_navigateur(suivante)
            except ErreurPage as e:
                refuses.append(f"{suivante} : {e}")
                route.abort()
                return
        route.fulfill(response=reponse)

    with sync_playwright() as pw:
        try:
            navigateur = pw.chromium.launch(headless=True)
        except ErreurPlaywright as e:
            raise ErreurPage("Chromium introuvable ou impossible à lancer (python -m playwright install chromium) : "
                             + str(e).strip().splitlines()[0])
        try:
            contexte = navigateur.new_context(service_workers="block")
            contexte.route("**/*", garde)
            page = contexte.new_page()
            try:
                reponse = page.goto(url, wait_until="load", timeout=delai * 1000)
            except DelaiPlaywright:
                raise ErreurPage(f"délai dépassé ({delai:g} s) pour {url}")
            except ErreurPlaywright as e:
                if refuses:
                    raise ErreurPage("requête refusée par le contrôle d'URL : " + refuses[0])
                raise ErreurPage(f"échec de chargement de {url} : {str(e).strip().splitlines()[0]}")
            if reponse is not None and reponse.status >= 400:
                raise ErreurPage(f"HTTP {reponse.status} pour {url}")
            final = page.url
            if url_refusee(final):
                raise ErreurPage(f"URL finale refusée : {final}")
            html = attendre_stabilite(page, ErreurPlaywright)
        finally:
            navigateur.close()
    if liens:
        return sortie_liens(html, final)
    # Le DOM sérialisé garde les retours à la ligne de mise en page autour du contenu : lignes vides de début et de fin retirées.
    texte = texte_de_html(html).replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    return finaliser(texte, cle_json)


def main(argv=None, sortie=None, ouvreur=None):
    ap = argparse.ArgumentParser(prog="lire_page.py", description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--chaine-json", metavar="CLE", help="affiche les chaînes JSON de la clé CLE, décodées")
    ap.add_argument("--delai", type=float, default=None,
                    help=f"délai réseau en secondes (défaut {DELAI} ; {DELAI_NAVIGATEUR} avec --navigateur)")
    ap.add_argument("--navigateur", action="store_true",
                    help="exécute le JavaScript de la page (Chromium headless via Playwright)")
    ap.add_argument("--liens", action="store_true",
                    help="affiche les liens de la page (URL absolue, tabulation, texte du lien), un par ligne")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    if args.liens and args.chaine_json is not None:
        print("lire_page : --liens et --chaine-json sont incompatibles", file=sys.stderr)
        return 2
    try:
        if args.navigateur:
            delai = args.delai if args.delai is not None else DELAI_NAVIGATEUR
            texte = lire_navigateur(args.url, delai, args.chaine_json, args.liens)
        else:
            delai = args.delai if args.delai is not None else DELAI
            texte = lire(args.url, delai, ouvreur or ouvrir, args.chaine_json, args.liens)
    except ErreurPage as e:
        print(f"lire_page : {e}", file=sys.stderr)
        return 2
    except urllib.error.HTTPError as e:
        print(f"lire_page : HTTP {e.code} pour {args.url}", file=sys.stderr)
        return 2
    except (OSError, http.client.HTTPException, ValueError) as e:
        print(f"lire_page : échec de lecture de {args.url} : {type(e).__name__} : {e}", file=sys.stderr)
        return 2
    if args.liens and not texte:
        print("lire_page : aucun lien dans la page" + ("" if args.navigateur else
              " (si elle est rendue en JavaScript, réessayer avec --navigateur)"), file=sys.stderr)
    flux = sortie if sortie is not None else sys.stdout.buffer
    flux.write(texte.encode("utf-8"))
    flux.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
