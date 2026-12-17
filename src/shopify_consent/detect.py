"""Détection des scripts tiers dans un fichier .liquid (texte statique, aucune exécution)."""
import re
from dataclasses import replace
from urllib.parse import parse_qs, urlparse

from .liquid import mask_liquid_comments
from .model import (BIBLIOTHEQUE, CHARGEMENT_DIFFERE_A_VERIFIER, CLIC_POUR_LIRE, CLIC_POUR_LIRE_A_VERIFIER, CMP_AUTO,
                    CMP_COOKIEBOT, CMP_ONETRUST, CONDITIONNE, GOOGLE_ADS, GOOGLE_NON_IDENTIFIE, HORS_CODE_1, INCONNU,
                    NON_CONDITIONNE, VIDEO_EXTERNE, Finding)

SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.S | re.I)
ATTR_RE = re.compile(r"""([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?""")
SCRIPT_TAG_RE = re.compile(r"\{\{-?\s*(['\"])(.*?)\1((?:\s*\|[^}]*?)?)-?\}\}", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
# createElement('script') puis une URL littérale : chaîne entière, non suivie d'une concaténation.
CREATE_SCRIPT_RE = re.compile(r"""createElement\(\s*(['"])script\1\s*\)""", re.I)
SRC_LITTERALE_RES = (
    re.compile(r"""\.src\s*=\s*(['"])((?:(?!\1)[^\n\\])*)\1(?!\s*\+)"""),
    re.compile(r"""\.setAttribute\(\s*(['"])src\1\s*,\s*(['"])((?:(?!\2)[^\n\\])*)\2\s*\)"""),
)

# Appels de consentement. preferencesProcessingAllowed( et .detail.preferencesAllowed n'en sont pas (mauvaise finalité).
PRIVACY_CALLS = (
    "customerPrivacy.analyticsProcessingAllowed(",
    "customerPrivacy.marketingAllowed(",
    "customerPrivacy.userCanBeTracked(",
    "customerPrivacy.saleOfDataAllowed(",
)
# Lecture de l'événement visitorConsentCollected : comptée seulement dans un bloc qui contient ce nom d'événement.
DETAIL_RE = re.compile(r"\.detail\.(?:analyticsAllowed|marketingAllowed|saleOfDataAllowed)(?![\w$])")
LIQUID_RE = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)
FUNCTION_RE = re.compile(r"(?<![\w$.])function(?:\s*\*\s*|\s+)([A-Za-z_$][\w$]*)\s*\(")
# Un « / » qui suit l'un de ces caractères ou mots ouvre un littéral regex, sinon c'est une division.
REGEX_APRES_CAR = frozenset("(,=:[!&|?{};+-*%<>~^")
REGEX_APRES_MOT = frozenset({"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do"})

NOSCRIPT_RE = re.compile(r"<noscript\b[^>]*>(.*?)</noscript\s*>", re.S | re.I)
NOSCRIPT_TAG_RE = re.compile(r"<(img|iframe)\b([^>]*)>", re.S | re.I)

# Vidéos YouTube et Vimeo dans le Liquid (V2.10). Un « > » dans une balise Liquid ({% if a > b %}) ne ferme pas la balise HTML.
LIQUID_OU_CAR = r"(?:\{\{.*?\}\}|\{%.*?%\}|[^>{]|\{(?![{%]))"
IFRAME_RE = re.compile(r"<iframe(?![\w-])(" + LIQUID_OU_CAR + r"*)>", re.S | re.I)
FACADE_RE = re.compile(r"<(/?)(template|deferred-media)(?![\w-])" + LIQUID_OU_CAR + r"*>", re.S | re.I)
# Exiger « // » écarte un sélecteur CSS (iframe[src*="youtube.com/embed"]) ou un nom nu.
VIDEO_URL_RE = re.compile(r"(?:https?:)?//(?:[\w-]+\.)?(?:youtube(?:-nocookie)?\.com/embed/|player\.vimeo\.com/video/)", re.I)
VIDEO_FILTRE_RE = re.compile(r"\|\s*(external_video_tag)(?![\w-])")
CHAINE_RE = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")

# (b) CMP en blocage manuel (liste fermée) ; valeurs comparées sans casse, classes séparées par des blancs.
ONETRUST_CLASSE_RE = re.compile(r"optanon-category-c\d")
IUBENDA_CLASSES = frozenset({"_iub_cs_activate", "_iub_cs_activate-inline"})
DIDOMI_ATTRS = ("data-vendor", "data-vendor-raw", "data-purposes")
# Attributs qui portent l'URL d'une balise : src, et l'URL suspendue par iubenda.
ATTRS_URL = ("src", "data-suppressedsrc", "suppressedsrc")

# Scripts de CMP eux-mêmes (hôte exact, casse ignorée) : nommés, hors code 1.
HOTES_CMP = {
    "consent.cookiebot.com": CMP_COOKIEBOT,
    "cdn.cookielaw.org": CMP_ONETRUST,
}

# (traceur, signature inline, ignorer_casse) dans l'ordre d'affichage.
# Casse ignorée UNIQUEMENT pour les domaines ; les signatures de code sont sensibles à la casse.
SIGNATURES = (
    ("Meta Pixel", "fbq(", False),
    ("GA4", "gtag(", False),
    ("GTM", "GTM-", False),
    ("TikTok", "ttq.", False),
    ("Hotjar", "static.hotjar.com", True),
    ("Clarity", "clarity.ms/tag", True),
    ("Contentsquare", "t.contentsquare.net", True),
    ("Pinterest", "s.pinimg.com/ct/core.js", True),
    ("Microsoft UET", "bat.bing.com/bat.js", True),
    ("Snapchat Pixel", "sc-static.net/scevent.min.js", True),
    ("Klaviyo", "static.klaviyo.com", True),
    ("Reddit Pixel", "redditstatic.com/ads/pixel.js", True),
    ("Taboola Pixel", "cdn.taboola.com/libtrc/unip/", True),
    ("Criteo OneTag", "dynamic.criteo.com/js/ld/ld.js", True),
)

SHOPIFY_HOSTS = ("cdn.shopify.com", "shopify.com")

# Bibliothèques sur CDN public (liste fermée, hôte exact, casse ignorée) : signalées, hors code 1.
CDN_PUBLICS = frozenset({
    "code.jquery.com", "cdnjs.cloudflare.com", "cdn.jsdelivr.net", "unpkg.com",
    "ajax.googleapis.com", "stackpath.bootstrapcdn.com", "kit.fontawesome.com",
})


def _google_tag(url):
    """gtm.js et gtag/js : le traceur est décidé par le seul paramètre `id` (préfixes sensibles à la casse)."""
    query = url.partition("?")[2].partition("#")[0]
    ids = parse_qs(query, keep_blank_values=True).get("id")
    tag = ids[0].strip() if ids else ""
    if "{{" in tag:
        return GOOGLE_NON_IDENTIFIE
    if tag.startswith("GTM-"):
        return "GTM"
    if tag.startswith("AW-"):
        return GOOGLE_ADS
    if tag.startswith("G-"):
        return "GA4"
    return GOOGLE_NON_IDENTIFIE


def _hote(url):
    u = url.strip()
    if u.startswith("//"):
        u = "https:" + u
    try:
        return (urlparse(u).hostname or "").lower()
    except ValueError:
        return ""


def tracker_for_url(url):
    u = url.lower()
    if "googletagmanager.com/gtag/js" in u or "googletagmanager.com/gtm.js" in u:
        return _google_tag(url)
    if "connect.facebook.net" in u:
        return "Meta Pixel"
    if "analytics.tiktok.com" in u:
        return "TikTok"
    if "youtube.com/iframe_api" in u or "youtube.com/embed/" in u or "youtube-nocookie.com/embed/" in u:
        return "YouTube"
    if "player.vimeo.com" in u:
        return "Vimeo"
    if "static.hotjar.com" in u:
        return "Hotjar"
    if "clarity.ms" in u:
        return "Clarity"
    if "t.contentsquare.net" in u:
        return "Contentsquare"
    if "s.pinimg.com/ct/core.js" in u:
        return "Pinterest"
    if "bat.bing.com/bat.js" in u:
        return "Microsoft UET"
    if "sc-static.net/scevent.min.js" in u:
        return "Snapchat Pixel"
    if "static.klaviyo.com" in u:
        return "Klaviyo"
    if "redditstatic.com/ads/pixel.js" in u:
        return "Reddit Pixel"
    if "cdn.taboola.com/libtrc/unip/" in u:
        return "Taboola Pixel"
    if "dynamic.criteo.com/js/ld/ld.js" in u:
        return "Criteo OneTag"
    hote = _hote(url)
    if hote in HOTES_CMP:
        return HOTES_CMP[hote]
    if hote in CDN_PUBLICS:
        return BIBLIOTHEQUE
    return INCONNU


def is_external(url):
    """True si l'URL pointe vers un domaine non Shopify / non boutique."""
    u = url.strip()
    if "asset_url" in u or ("{{" in u and re.search(r"shop\.(url|domain)|request\.origin", u)):
        return False
    if u.startswith("//"):
        u = "https:" + u
    if not re.match(r"^https?://", u, re.I):
        return False  # relatif : boutique
    host = (urlparse(u).hostname or "").lower()
    if host in SHOPIFY_HOSTS or host.endswith(".myshopify.com") or host.endswith(".shopify.com"):
        return False
    return True


def _attrs(attr_text):
    attrs = {}
    for m in ATTR_RE.finditer(attr_text):
        val = m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4)
        attrs[m.group(1).lower()] = val if val is not None else ""
    return attrs


def _valeur(attrs, nom):
    return attrs.get(nom, "").strip().lower()


def _marquage_cmp(attrs):
    """(b) : la balise porte le marquage de blocage manuel d'une CMP de la liste fermée."""
    type_ = _valeur(attrs, "type")
    classes = attrs.get("class", "").lower().split()
    if type_ == "text/plain":
        return ("data-cookieconsent" in attrs or "data-category" in attrs  # Cookiebot
                or any(ONETRUST_CLASSE_RE.match(c) for c in classes)       # OneTrust
                or bool(_valeur(attrs, "data-usercentrics"))               # Usercentrics
                or any(c in IUBENDA_CLASSES for c in classes))             # iubenda
    if type_ == "didomi/javascript":
        return any(_valeur(attrs, a) for a in DIDOMI_ATTRS)               # Didomi
    return False


def _uc_auto(attrs):
    """(d) : chargement de Cookiebot (consent.cookiebot.com/uc.js) en blocage automatique."""
    src = attrs.get("src")
    if src is None or _valeur(attrs, "data-blockingmode") != "auto" or _hote(src) != "consent.cookiebot.com":
        return False
    u = src.strip()
    try:
        return urlparse("https:" + u if u.startswith("//") else u).path == "/uc.js"
    except ValueError:
        return False


def _blank_html_comments(text):
    return HTML_COMMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def _masquer_js(texte):
    """Vue « code » d'un bloc : même longueur, retours à la ligne gardés. Les balises Liquid, le contenu des
    chaînes et des gabarits, les commentaires et les littéraux regex sont remplacés par des espaces.
    Approximation lexicale (pas d'analyse JS) : un `${…}` dans un gabarit est masqué avec lui."""
    t = LIQUID_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), texte)
    n = len(t)
    out = list(t)

    def blanc(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    i = 0
    dernier = ""  # dernier jeton significatif : un caractère, ou un mot
    while i < n:
        c = t[i]
        if c.isspace():
            i += 1
        elif t.startswith("//", i):
            j = t.find("\n", i)
            j = n if j < 0 else j
            blanc(i, j)
            i = j
        elif t.startswith("/*", i):
            j = t.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blanc(i, j)
            i = j
        elif c in "'\"`":
            j = i + 1
            while j < n and t[j] != c and (c == "`" or t[j] != "\n"):
                j += 2 if t[j] == "\\" else 1
            fin = min(j, n)
            blanc(i + 1, fin)
            i = fin + 1 if fin < n and t[fin] == c else fin
            dernier = c
        elif c == "/" and (dernier == "" or dernier in REGEX_APRES_CAR or dernier in REGEX_APRES_MOT):
            j, classe = i + 1, False
            while j < n and t[j] != "\n":
                if t[j] == "\\":
                    j += 2
                    continue
                if t[j] == "[":
                    classe = True
                elif t[j] == "]":
                    classe = False
                elif t[j] == "/" and not classe:
                    break
                j += 1
            if j < n and t[j] == "/":
                blanc(i + 1, j)
                i = j + 1
                dernier = ")"  # un littéral est une valeur : le « / » suivant est une division
            else:
                dernier = c
                i += 1
        elif c.isalnum() or c in "_$":
            j = i + 1
            while j < n and (t[j].isalnum() or t[j] in "_$"):
                j += 1
            dernier = t[i:j]
            i = j
        else:
            dernier = c
            i += 1
    return "".join(out)


def _apparier(v, i, ouvrant, fermant):
    """Index du `fermant` qui ferme l'`ouvrant` placé en v[i] (vue masquée), -1 s'il n'y en a pas."""
    profondeur = 0
    for k in range(i, len(v)):
        if v[k] == ouvrant:
            profondeur += 1
        elif v[k] == fermant:
            profondeur -= 1
            if profondeur == 0:
                return k
    return -1


def _fonctions(v):
    """Fonctions déclarées `function nom(…) { … }` : liste de (nom, début_nom, début_corps, fin_corps)."""
    trouvees = []
    for m in FUNCTION_RE.finditer(v):
        p = _apparier(v, m.end() - 1, "(", ")")
        if p < 0:
            continue
        k = p + 1
        while k < len(v) and v[k].isspace():
            k += 1
        if k >= len(v) or v[k] != "{":
            continue
        q = _apparier(v, k, "{", "}")
        if q >= 0:
            trouvees.append((m.group(1), m.start(1), k, q))
    return trouvees


def _juge_consentement(body):
    """Retourne conditionne(pos) pour un bloc inline : l'occurrence en `pos` est-elle conditionnée par (a) ?

    Une occurrence dans le corps d'une fonction déclarée (la plus interne) est jugée par les seuls appels de cette
    fonction : au moins un, tous placés après le début du consentement. Sa position ne compte jamais.
    Hors de toute fonction déclarée, elle est conditionnée si elle suit le début du consentement."""
    v = _masquer_js(body)
    debuts = [v.find(c) for c in PRIVACY_CALLS if c in v]
    if "visitorConsentCollected" in body:
        m = DETAIL_RE.search(v)
        if m:
            debuts.append(m.start())
    if not debuts:
        return lambda pos: False
    debut = min(debuts)
    fonctions = _fonctions(v)
    entetes = {f[1] for f in fonctions}
    appels = {}

    def appels_de(f):
        if f not in appels:
            nom, _, k, q = f
            rx = re.compile(r"(?<![\w$])" + re.escape(nom) + r"\s*\(")
            appels[f] = [m.start() for m in rx.finditer(v)
                         if m.start() not in entetes and not k <= m.start() <= q]
        return appels[f]

    def conditionne(pos):
        englobantes = [f for f in fonctions if f[2] < pos < f[3]]
        if englobantes:
            f = min(englobantes, key=lambda f: f[3] - f[2])
            liste = appels_de(f)
            return bool(liste) and all(a > debut for a in liste)
        return pos > debut

    return conditionne


def _trouvailles_inline(body, relpath, ligne_de, status):
    """Trouvailles d'un bloc de code inline (balise <script> sans src, ou fichier JavaScript entier) :
    signatures, puis règle DD (createElement + URL littérale). `ligne_de(positions)` donne la ligne d'une
    trouvaille à partir des positions de ses occurrences ; `status` est le statut de départ (b) ;
    la règle (a) est appliquée ici."""
    juge = []  # calculé à la demande : une seule fois par bloc

    def statut_a(positions):
        """(a) : conditionné seulement si TOUTES les occurrences le sont."""
        if status != NON_CONDITIONNE:
            return status
        if not juge:
            juge.append(_juge_consentement(body))
        return CONDITIONNE if all(juge[0](p) for p in positions) else NON_CONDITIONNE

    def occurrences(sig, ignore_case):
        haystack = body.lower() if ignore_case else body
        pos, i = [], haystack.find(sig)
        while i >= 0:
            pos.append(i)
            i = haystack.find(sig, i + 1)
        return pos

    bloc = []
    seen = set()
    for tracker, sig, ignore_case in SIGNATURES:
        pos = occurrences(sig, ignore_case)
        if not pos or tracker in seen:
            continue
        seen.add(tracker)
        bloc.append(Finding(relpath, ligne_de(pos), sig, tracker, statut_a(pos)))
    # DD : script créé par createElement vers une URL littérale
    if CREATE_SCRIPT_RE.search(body):
        urls = {}  # url -> positions de toutes ses affectations, dans l'ordre de première apparition
        for rx in SRC_LITTERALE_RES:
            for u in rx.finditer(body):
                url = u.group(u.lastindex)
                if is_external(url):
                    urls.setdefault(url, []).append(u.start())
        for url, pos in urls.items():
            tracker = tracker_for_url(url)
            if tracker in seen:
                continue  # traceur déjà détecté dans le bloc
            if tracker != INCONNU:
                seen.add(tracker)
            bloc.append(Finding(relpath, ligne_de(pos), url, tracker, statut_a(pos)))
    return bloc


def analyze_asset(text, relpath, liquid):
    """Trouvailles d'un fichier JavaScript du thème, traité comme UN bloc <script> inline : mêmes signatures,
    même règle DD et même règle (a) ; ni (b) ni (d). La ligne est celle de la première occurrence."""
    if liquid:
        text = mask_liquid_comments(text)
    bloc = _trouvailles_inline(text, relpath, lambda pos: text.count("\n", 0, min(pos)) + 1, NON_CONDITIONNE)
    bloc.sort(key=lambda f: (f.fichier, f.ligne, f.url_ou_signature))
    return bloc


def _nom_noscript(url):
    """Nom d'un pixel de secours <noscript> (hôte et chemin comparés sans casse)."""
    u = url.strip()
    try:
        p = urlparse("https:" + u if u.startswith("//") else u)
        hote, chemin = (p.hostname or "").lower(), p.path.lower()
    except ValueError:
        return INCONNU
    if (hote == "facebook.com" or hote.endswith(".facebook.com")) and chemin in ("/tr", "/tr/"):
        return "Meta Pixel"
    if hote in ("googletagmanager.com", "www.googletagmanager.com") and chemin == "/ns.html":
        return "GTM" if _google_tag(url) == "GTM" else GOOGLE_NON_IDENTIFIE
    if hote == "ct.pinterest.com":
        return "Pinterest"
    return INCONNU


def _zones_facade(text):
    """Zones (début de la balise ouvrante, fin de la balise fermante) des <template> et <deferred-media> fermés.
    Une fermeture ferme la dernière ouverture du même nom ; une ouverture jamais fermée ne donne pas de zone."""
    piles = {"template": [], "deferred-media": []}
    zones = {"template": [], "deferred-media": []}
    for m in FACADE_RE.finditer(text):
        nom = m.group(2).lower()
        if not m.group(1):
            piles[nom].append(m.start())
        elif piles[nom]:
            zones[nom].append((piles[nom].pop(), m.end()))
    return zones


def _facade(zones, pos):
    """Condition « clic pour lire » d'une vidéo placée en `pos`, ou None. Sûre : dans un <template> lui-même dans un
    <deferred-media> (motif Dawn). À vérifier : dans un <template> hors <deferred-media>, ou hors <template> dans un
    fichier qui contient un <deferred-media> avec un <template> (motif Horizon : vidéo préparée puis affichée dans la
    façade, parfois aussi hors façade selon un réglage de la boutique)."""
    def dans(t, d):
        return d[0] <= t[0] and t[1] <= d[1]

    couples = [(t, d) for t in zones["template"] for d in zones["deferred-media"] if dans(t, d)]
    templates = [t for t in zones["template"] if t[0] <= pos < t[1]]
    if templates:
        return CLIC_POUR_LIRE if any(t == c[0] for t in templates for c in couples) else CLIC_POUR_LIRE_A_VERIFIER
    return CLIC_POUR_LIRE_A_VERIFIER if couples else None


def _chaine_autour(text, pos):
    """Chaîne entre apostrophes ou guillemets qui contient `pos`, sur la même ligne ; à défaut, le jeton d'URL."""
    debut = text.rfind("\n", 0, pos) + 1
    fin = text.find("\n", pos)
    ligne = text[debut:len(text) if fin < 0 else fin]
    for q in CHAINE_RE.finditer(ligne):
        if q.start() <= pos - debut < q.end():
            return q.group(0)[1:-1]
    return re.match(r"[^\s'\"<>)]+", text[pos:]).group(0)


def _candidats_video(text, exclu):
    """Vidéos YouTube et Vimeo d'un fichier .liquid : [(position, url_ou_signature, traceur, differe)]. `exclu(pos)` écarte
    l'intérieur des <noscript> et des <script type="application/ld+json">. LA1 : <iframe> dont la src est une URL vidéo ; B1 : <iframe> sans src vidéo dont un attribut
    data-* en porte une (differe) ; LA2 : URL vidéo littérale ailleurs (jamais dans une balise <iframe>, déjà jugée) ;
    LA3 : filtre external_video_tag. Les autres iframes sont ignorées."""
    candidats, iframes = [], []
    for m in IFRAME_RE.finditer(text):
        iframes.append((m.start(), m.end()))
        if exclu(m.start()):
            continue
        attrs = _attrs(m.group(1))
        src = attrs.get("src", "").strip()
        v = VIDEO_URL_RE.search(src)
        if v:
            candidats.append((m.start(), src, tracker_for_url(v.group(0)), False))
            continue
        for nom, valeur in attrs.items():
            v = VIDEO_URL_RE.search(valeur) if nom.startswith("data-") else None
            if v:
                candidats.append((m.start(), valeur.strip(), tracker_for_url(v.group(0)), True))
                break
    for m in VIDEO_URL_RE.finditer(text):
        if exclu(m.start()) or any(a <= m.start() < b for a, b in iframes):
            continue
        candidats.append((m.start(), _chaine_autour(text, m.start()), tracker_for_url(m.group(0)), False))
    for m in VIDEO_FILTRE_RE.finditer(text):
        if not exclu(m.start(1)):
            candidats.append((m.start(1), "external_video_tag", VIDEO_EXTERNE, False))
    return sorted(candidats)


def _trouvailles_video(text, relpath, line_of, noscripts, scripts):
    """Trouvailles vidéo d'un fichier : [(Finding, position)]. Une même vidéo (ligne, url_ou_signature) n'est comptée qu'une
    fois. La façade (LB) l'emporte ; sinon un attribut data-* donne « chargement différé » (B1) ; sinon la vidéo est
    non conditionnée, sauf si elle est dans un <script> inline marqué par une CMP (b) ou placée après un appel de
    consentement (a). (c) et (d) s'appliquent ensuite, comme pour les scripts."""
    zones = _zones_facade(text)
    juges = {}
    vus, res = set(), []

    def statut_script(pos):
        for debut, fin, body, status in scripts:
            if debut <= pos < fin:
                if status == CONDITIONNE:
                    return CONDITIONNE
                if debut not in juges:
                    juges[debut] = _juge_consentement(body)
                return CONDITIONNE if juges[debut](pos - debut) else NON_CONDITIONNE
        return NON_CONDITIONNE

    for pos, url, traceur, differe in _candidats_video(text, lambda p: any(a <= p < b for a, b in noscripts)):
        ligne = line_of(pos)
        if (ligne, url) in vus:
            continue
        vus.add((ligne, url))
        facade = _facade(zones, pos)
        if facade:
            f = Finding(relpath, ligne, url, traceur, CONDITIONNE, facade)
        elif differe:
            f = Finding(relpath, ligne, url, traceur, CONDITIONNE, CHARGEMENT_DIFFERE_A_VERIFIER)
        else:
            f = Finding(relpath, ligne, url, traceur, statut_script(pos))
        res.append((f, pos))
    return res


def analyze(text, relpath):
    """Retourne la liste des Finding d'un fichier."""
    text = _blank_html_comments(mask_liquid_comments(text))
    findings = []
    gtag_seuls = []  # DB : trouvailles GA4 « gtag( » seules de leur bloc inline

    def line_of(pos):
        return text.count("\n", 0, pos) + 1

    balise = {}  # id(trouvaille) -> (début de sa balise, data-cookieconsent="ignore") : pour la règle (d)
    scripts = []  # (début du corps, fin, corps, statut (b)) des <script> inline : pour la règle (a) des vidéos
    zone_auto = None  # (d) : fin de la première balise uc.js en blocage automatique
    ldjson = []  # corps des <script type="application/ld+json"> : données structurées, jamais lues comme vidéo

    # 1 et 3 : balises <script>
    for m in SCRIPT_RE.finditer(text):
        attrs = _attrs(m.group(1))
        body = m.group(2)
        line = line_of(m.start())
        if zone_auto is None and _uc_auto(attrs):
            zone_auto = m.end()
        if _valeur(attrs, "type") == "application/ld+json":
            ldjson.append((m.start(2), m.end(2)))
        ignore = _valeur(attrs, "data-cookieconsent") == "ignore"
        status = CONDITIONNE if _marquage_cmp(attrs) else NON_CONDITIONNE
        urls_balise = list(dict.fromkeys(attrs[a] for a in ATTRS_URL if attrs.get(a) is not None))
        if urls_balise:
            for src in urls_balise:
                if is_external(src):
                    f = Finding(relpath, line, src, tracker_for_url(src), status)
                    balise[id(f)] = (m.start(), ignore)
                    findings.append(f)
            continue
        scripts.append((m.start(2), m.end(2), body, status))
        bloc = _trouvailles_inline(body, relpath, lambda pos: line, status)
        if len(bloc) == 1 and bloc[0].traceur == "GA4" and bloc[0].url_ou_signature == "gtag(":
            gtag_seuls.append(bloc[0])
        for f in bloc:
            balise[id(f)] = (m.start(), ignore)
        findings.extend(bloc)

    # 2 : filtre script_tag sur URL littérale externe
    for m in SCRIPT_TAG_RE.finditer(text):
        filters = m.group(3)
        if "script_tag" not in filters or "asset_url" in filters:
            continue
        url = m.group(2)
        if is_external(url):
            f = Finding(relpath, line_of(m.start()), url, tracker_for_url(url), NON_CONDITIONNE)
            balise[id(f)] = (m.start(), False)
            findings.append(f)

    # LA, LB, B1 : vidéos YouTube et Vimeo (iframe, URL littérale, filtre external_video_tag)
    noscripts = [(ns.start(1), ns.end(1)) for ns in NOSCRIPT_RE.finditer(text)]
    for f, pos in _trouvailles_video(text, relpath, line_of, noscripts + ldjson, scripts):
        if f.statut == NON_CONDITIONNE:
            balise[id(f)] = (pos, False)
        findings.append(f)

    # HC : pixels de secours <noscript> (img et iframe à src externe) : toujours non conditionnés, hors (c) et (d)
    for ns in NOSCRIPT_RE.finditer(text):
        for tag in NOSCRIPT_TAG_RE.finditer(ns.group(1)):
            src = _attrs(tag.group(2)).get("src")
            if src is not None and is_external(src):
                findings.append(Finding(relpath, line_of(ns.start(1) + tag.start()), src, _nom_noscript(src),
                                        NON_CONDITIONNE, noscript=True))

    # DB : une balise Google = une trouvaille (src gtag/js + bloc dont gtag( est la seule signature, même statut)
    statuts_src = {f.statut for f in findings if "googletagmanager.com/gtag/js" in f.url_ou_signature.lower()}
    retirer = {id(f) for f in gtag_seuls if f.statut in statuts_src}
    findings = [f for f in findings if id(f) not in retirer]

    # (d) : après uc.js en blocage automatique, une trouvaille non conditionnée devient « à vérifier »
    # (hors bibliothèques CDN et scripts de CMP, hors balises data-cookieconsent="ignore").
    if zone_auto is not None:
        def auto(f):
            if id(f) not in balise:  # pixel <noscript> : jamais conditionné
                return f
            debut, ignore = balise[id(f)]
            if f.statut == NON_CONDITIONNE and f.traceur not in HORS_CODE_1 and debut >= zone_auto and not ignore:
                return replace(f, statut=CONDITIONNE, condition=CMP_AUTO)
            return f
        findings = [auto(f) for f in findings]

    findings.sort(key=lambda f: (f.fichier, f.ligne, f.url_ou_signature))
    return findings
