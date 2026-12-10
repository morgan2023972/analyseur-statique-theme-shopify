"""Détection des scripts tiers dans un fichier .liquid (texte statique, aucune exécution)."""
import re
from urllib.parse import parse_qs, urlparse

from .liquid import mask_liquid_comments
from .model import CONDITIONNE, GOOGLE_NON_IDENTIFIE, INCONNU, NON_CONDITIONNE, Finding

SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.S | re.I)
ATTR_RE = re.compile(r"""([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?""")
SCRIPT_TAG_RE = re.compile(r"\{\{-?\s*(['\"])(.*?)\1((?:\s*\|[^}]*?)?)-?\}\}", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)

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
)

SHOPIFY_HOSTS = ("cdn.shopify.com", "shopify.com")


def _google_tag(url):
    """gtm.js : le traceur est décidé par le seul paramètre `id` (préfixes sensibles à la casse)."""
    query = url.partition("?")[2].partition("#")[0]
    ids = parse_qs(query, keep_blank_values=True).get("id")
    tag = ids[0].strip() if ids else ""
    if "{{" in tag:
        return GOOGLE_NON_IDENTIFIE
    if tag.startswith("GTM-"):
        return "GTM"
    if tag.startswith("G-"):
        return "GA4"
    return GOOGLE_NON_IDENTIFIE


def tracker_for_url(url):
    u = url.lower()
    if "googletagmanager.com/gtag/js" in u:
        return "GA4"
    if "googletagmanager.com/gtm.js" in u:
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
        seen = set()
        for tracker, sig, ignore_case in SIGNATURES:
            idx = body.lower().find(sig) if ignore_case else body.find(sig)
            if idx < 0 or tracker in seen:
                continue
            seen.add(tracker)
            st = status
            if st == NON_CONDITIONNE:
                calls = [body.find(c) for c in PRIVACY_CALLS if c in body]
                if calls and min(calls) < idx:
                    st = CONDITIONNE
            findings.append(Finding(relpath, line, sig, tracker, st))

    # 2 : filtre script_tag sur URL littérale externe
    for m in SCRIPT_TAG_RE.finditer(text):
        filters = m.group(3)
        if "script_tag" not in filters or "asset_url" in filters:
            continue
        url = m.group(2)
        if is_external(url):
            findings.append(Finding(relpath, line_of(m.start()), url, tracker_for_url(url), NON_CONDITIONNE))

    findings.sort(key=lambda f: (f.fichier, f.ligne, f.url_ou_signature))
    return findings
