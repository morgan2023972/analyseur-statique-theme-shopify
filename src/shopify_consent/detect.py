"""Détection des scripts tiers dans un fichier .liquid (texte statique, aucune exécution)."""
import re
from urllib.parse import parse_qs, urlparse

from .liquid import mask_liquid_comments
from .model import BIBLIOTHEQUE, CONDITIONNE, GOOGLE_ADS, GOOGLE_NON_IDENTIFIE, INCONNU, NON_CONDITIONNE, Finding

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

PRIVACY_CALLS = (
    "customerPrivacy.analyticsProcessingAllowed(",
    "customerPrivacy.marketingAllowed(",
    "customerPrivacy.userCanBeTracked(",
)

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
    if _hote(url) in CDN_PUBLICS:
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


def _blank_html_comments(text):
    return HTML_COMMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def analyze(text, relpath):
    """Retourne la liste des Finding d'un fichier."""
    text = _blank_html_comments(mask_liquid_comments(text))
    findings = []
    gtag_seuls = []  # DB : trouvailles GA4 « gtag( » seules de leur bloc inline

    def line_of(pos):
        return text.count("\n", 0, pos) + 1

    # 1 et 3 : balises <script>
    for m in SCRIPT_RE.finditer(text):
        attrs = _attrs(m.group(1))
        body = m.group(2)
        line = line_of(m.start())
        type_ = attrs.get("type", "").lower()
        cmp_ = type_ == "text/plain" and ("data-cookieconsent" in attrs or "data-category" in attrs)
        status = CONDITIONNE if cmp_ else NON_CONDITIONNE
        src = attrs.get("src")
        if src is not None:
            if is_external(src):
                findings.append(Finding(relpath, line, src, tracker_for_url(src), status))
            continue
        def statut_a(idx):
            if status == NON_CONDITIONNE:
                calls = [body.find(c) for c in PRIVACY_CALLS if c in body]
                if calls and min(calls) < idx:
                    return CONDITIONNE
            return status

        bloc = []
        seen = set()
        for tracker, sig, ignore_case in SIGNATURES:
            idx = body.lower().find(sig) if ignore_case else body.find(sig)
            if idx < 0 or tracker in seen:
                continue
            seen.add(tracker)
            bloc.append(Finding(relpath, line, sig, tracker, statut_a(idx)))
        # DD : script créé par createElement vers une URL littérale
        if CREATE_SCRIPT_RE.search(body):
            urls = set()
            for rx in SRC_LITTERALE_RES:
                for u in rx.finditer(body):
                    url = u.group(u.lastindex)
                    if url in urls or not is_external(url):
                        continue
                    urls.add(url)
                    tracker = tracker_for_url(url)
                    if tracker in seen:
                        continue  # traceur déjà détecté dans le bloc
                    if tracker != INCONNU:
                        seen.add(tracker)
                    bloc.append(Finding(relpath, line, url, tracker, statut_a(u.start())))
        if len(bloc) == 1 and bloc[0].traceur == "GA4" and bloc[0].url_ou_signature == "gtag(":
            gtag_seuls.append(bloc[0])
        findings.extend(bloc)

    # 2 : filtre script_tag sur URL littérale externe
    for m in SCRIPT_TAG_RE.finditer(text):
        filters = m.group(3)
        if "script_tag" not in filters or "asset_url" in filters:
            continue
        url = m.group(2)
        if is_external(url):
            findings.append(Finding(relpath, line_of(m.start()), url, tracker_for_url(url), NON_CONDITIONNE))

    # DB : une balise Google = une trouvaille (src gtag/js + bloc dont gtag( est la seule signature, même statut)
    statuts_src = {f.statut for f in findings if "googletagmanager.com/gtag/js" in f.url_ou_signature.lower()}
    retirer = {id(f) for f in gtag_seuls if f.statut in statuts_src}
    findings = [f for f in findings if id(f) not in retirer]

    findings.sort(key=lambda f: (f.fichier, f.ligne, f.url_ou_signature))
    return findings
