"""Critères V2.1 : CB1 (texte exact d'une page, option --chaine-json), CB2 (URL refusées sans requête),
CB3 (échecs en code 2). scripts/lire_page.py est chargé par importlib ; la requête réseau est injectée
(main(..., ouvreur=...)) : seuls les tests marqués « reseau_externe » touchent une vraie page."""
import importlib.util
import io
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lire_page.py"
PAGE = (ROOT / "tests" / "fixtures" / "lire_page" / "prism.html")
URL = "https://example.com/page"

SNIPPET = """<!-- Snap Pixel Code -->
<script type='text/javascript'>
(function(e,t,n){if(e.snaptr)return;var a=e.snaptr=function()
{a.handleRequest?a.handleRequest.apply(a,arguments):a.queue.push(arguments)};
a.queue=[];var s='script';r=t.createElement(s);r.async=!0;
r.src=n;var u=t.getElementsByTagName(s)[0];
u.parentNode.insertBefore(r,u);})(window,document,
'https://sc-static.net/scevent.min.js');

snaptr('init', '00000000-0000-0000-0000-000000000000', {
'user_email': '__INSERT_USER_EMAIL__'
});

snaptr('track', 'PAGE_VIEW');

</script>
<!-- End Snap Pixel Code -->""".encode("utf-8")

INDENTE = 'function f() {\n  if (a &&  b) {\n\tg("x");   // fin  \n  }\n}\n'.encode("utf-8")


def charger():
    assert SCRIPT.is_file(), "scripts/lire_page.py absent"
    spec = importlib.util.spec_from_file_location("lire_page_v21", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def lp():
    return charger()


class Reponse:
    def __init__(self, corps=b"", type_="text/html; charset=utf-8", url=URL):
        self._io = io.BytesIO(corps)
        self.headers = Message()
        if type_:
            self.headers["Content-Type"] = type_
        self._url = url

    def read(self, n=-1):
        return self._io.read(n)

    def geturl(self):
        return self._url

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def lancer(lp, capsys):
    def _lancer(argv, corps=b"", type_="text/html; charset=utf-8", url=None, reponse=None, leve=None):
        appels = []

        def faux(u, delai):
            appels.append((u, delai))
            if leve is not None:
                raise leve
            return reponse if reponse is not None else Reponse(corps, type_, url or u)

        sortie = io.BytesIO()
        code = lp.main(list(argv), sortie=sortie, ouvreur=faux)
        err = capsys.readouterr().err
        return code, sortie.getvalue(), err, appels
    return _lancer


# ---------- CB1 : le texte exact de la page ----------

def test_CB1_snippet_de_la_fixture_a_l_octet_pres(lancer):
    code, out, err, appels = lancer([URL], PAGE.read_bytes())
    assert code == 0, err
    assert len(appels) == 1 and appels[0][0] == URL
    assert INDENTE in out  # espaces, tabulation, espaces en fin de ligne : rien n'est touché
    assert b'Installer le pixel : "copiez" le code & collez-le.' in out  # entités décodées
    assert "Accents : éàü — “guillemets”.".encode("utf-8") in out
    assert b"LEURRE-SCRIPT" not in out and b"LEURRE-STYLE" not in out  # script et style ne sont pas du texte


def test_CB1_chaine_json_decodee_par_l_outil(lancer):
    code, out, err, _ = lancer([URL, "--chaine-json", "pixel_javascript"], PAGE.read_bytes())
    assert code == 0, err
    assert out == SNIPPET + b"\n"  # le snippet, à l'octet près, et rien d'autre


def test_CB1_chaine_json_sans_option_le_texte_reste_echappe(lancer):
    code, out, _, _ = lancer([URL], PAGE.read_bytes())
    assert code == 0
    assert b'"pixel_javascript": "<!-- Snap Pixel Code -->\\n<script type=' in out  # chaîne JSON telle qu'affichée


def test_CB1_chaine_json_cle_absente_code_2(lancer):
    code, out, err, _ = lancer([URL, "--chaine-json", "n_existe_pas"], PAGE.read_bytes())
    assert code == 2 and out == b"" and err.strip()


def test_CB1_chaines_json_unitaire(lp):
    texte = '{"a": "x\\ny", "b": "q\\"r\\u00e9\\\\s", "c": {"b": "second"}}'
    assert lp.chaines_json(texte, "b") == ['q"ré\\s', "second"]
    assert lp.chaines_json(texte, "a") == ["x\ny"]
    assert lp.chaines_json(texte, "z") == []


def test_CB1_fins_de_ligne_crlf_ramenees_a_lf(lancer):
    corps = b"<html><body><pre>ligne1\r\nligne2\r\n\r\nligne4</pre></body></html>"
    code, out, _, _ = lancer([URL], corps)
    assert code == 0
    assert b"ligne1\nligne2\n\nligne4" in out and b"\r" not in out


def test_CB1_br_donne_un_saut_de_ligne_et_les_blocs_se_separent(lancer):
    corps = b"<html><body><p>a<br>b</p><p>c</p><div>d</div></body></html>"
    code, out, _, _ = lancer([URL], corps)
    assert code == 0
    assert b"a\nb\nc\nd" in out


def test_CB1_charset_de_l_en_tete(lancer):
    corps = "<html><body><p>café</p></body></html>".encode("iso-8859-1")
    code, out, _, _ = lancer([URL], corps, type_="text/html; charset=iso-8859-1")
    assert code == 0 and "café".encode("utf-8") in out


def test_CB1_charset_de_la_balise_meta(lancer):
    corps = '<html><head><meta charset="iso-8859-1"></head><body><p>café</p></body></html>'.encode("iso-8859-1")
    code, out, _, _ = lancer([URL], corps, type_="text/html")
    assert code == 0 and "café".encode("utf-8") in out


def test_CB1_texte_brut_rendu_tel_quel(lancer):
    corps = b"  ligne 1\r\n\tligne 2  \n"
    code, out, _, _ = lancer([URL], corps, type_="text/plain; charset=utf-8")
    assert code == 0
    assert out.startswith(b"  ligne 1\n\tligne 2  \n")


def test_CB1_une_requete_avec_delai(lancer):
    _, _, _, appels = lancer([URL], b"<p>x</p>")
    assert len(appels) == 1 and 0 < appels[0][1] <= 60


@pytest.mark.reseau
@pytest.mark.reseau_externe
def test_CB1_page_reelle_snap_chaine_json():
    """Vraie page officielle : lancé par le workflow reseau-externe seulement (RESEAU_EXTERNE=1)."""
    url = "https://developers.snap.com/marketing-api/Ads-API/snap-pixel"
    r = subprocess.run([sys.executable, str(SCRIPT), url, "--chaine-json", "pixel_javascript"],
                       capture_output=True, timeout=90, cwd=ROOT)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    debut = SNIPPET.split(b"00000000-0000-0000-0000-000000000000")[0]
    fin = SNIPPET.split(b"00000000-0000-0000-0000-000000000000")[1]
    assert debut in r.stdout
    assert fin in r.stdout


@pytest.mark.reseau
@pytest.mark.reseau_externe
def test_CB1_page_reelle_snap_texte():
    url = "https://developers.snap.com/marketing-api/Ads-API/snap-pixel"
    r = subprocess.run([sys.executable, str(SCRIPT), url], capture_output=True, timeout=90, cwd=ROOT)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert b"https://sc-static.net/scevent.min.js" in r.stdout


@pytest.mark.lent
def test_CB1_le_test_de_la_vraie_page_est_ignore_sans_RESEAU_EXTERNE():
    import os
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "RESEAU_EXTERNE"}
    r = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", "-rs",
                        "tests/test_lire_page_v21.py::test_CB1_page_reelle_snap_texte"],
                       capture_output=True, cwd=ROOT, env=env, timeout=120)
    sortie = r.stdout.decode("utf-8", "replace")
    assert r.returncode == 0, sortie
    assert "1 skipped" in sortie and "RESEAU_EXTERNE" in sortie


# ---------- CB2 : URL refusées, aucune requête ----------

REFUSEES = [
    "http://example.com/", "ftp://example.com/x", "file:///etc/passwd", "//example.com/", "example.com", "",
    "https://127.0.0.1/", "https://[::1]/", "https://2130706433/", "https://0x7f.1/", "https://0x7f.0x0.0x0.0x1/",
    "https://10.0.0.1/", "https://169.254.169.254/latest/meta-data/", "https://[::ffff:7f00:1]/",
    "https://localhost/", "https://LOCALHOST./", "https://x.localhost/", "https://intranet/",
    "https://user:pw@example.com/", "https://exa mple.com/",
]


@pytest.mark.parametrize("url", REFUSEES)
def test_CB2_url_refusee_code_2_sans_requete(lancer, url):
    code, out, err, appels = lancer([url], b"<p>jamais lu</p>")
    assert code == 2, (url, out, err)
    assert appels == []
    assert out == b"" and err.strip()


def test_CB2_aucun_argument_code_2(lancer):
    code, out, err, appels = lancer([])
    assert code == 2 and appels == [] and out == b""


@pytest.mark.parametrize("url", ["http://example.com/", "https://127.0.0.1/", "https://localhost/", "https://[::1]/"])
def test_CB2_en_ligne_de_commande_aucune_requete_code_2(url):
    r = subprocess.run([sys.executable, str(SCRIPT), url], capture_output=True, timeout=60, cwd=ROOT)
    assert r.returncode == 2
    assert r.stdout == b"" and r.stderr.strip()


def test_CB2_ligne_de_commande_sans_argument():
    r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, timeout=60, cwd=ROOT)
    assert r.returncode == 2 and r.stdout == b""


@pytest.mark.parametrize("final", ["http://example.com/x", "https://127.0.0.1/x", "https://localhost/x"])
def test_CB2_url_finale_apres_redirection_refusee(lancer, final):
    code, out, err, appels = lancer([URL], b"<p>secret</p>", url=final)
    assert code == 2 and out == b"" and err.strip()


@pytest.mark.parametrize("cible", ["http://example.com/x", "https://127.0.0.1/x", "https://localhost/x", "file:///etc/passwd"])
def test_CB2_une_redirection_vers_une_url_refusee_est_bloquee(lp, cible):
    req = urllib.request.Request(URL)
    with pytest.raises(lp.ErreurPage):
        lp.RedirectionSure().redirect_request(req, None, 302, "Found", Message(), cible)


def test_CB2_une_redirection_vers_une_url_valide_passe(lp):
    req = urllib.request.Request(URL)
    nouvelle = lp.RedirectionSure().redirect_request(req, None, 302, "Found", Message(), "https://example.org/y")
    assert nouvelle is not None and nouvelle.full_url == "https://example.org/y"


# ---------- CB3 : échecs → code 2, message, rien sur stdout ----------

def http_error(code):
    return urllib.error.HTTPError(URL, code, "erreur", Message(), None)


ECHECS = [
    http_error(404),
    http_error(403),
    http_error(500),
    TimeoutError("timed out"),
    urllib.error.URLError(TimeoutError("timed out")),
    urllib.error.URLError("Name or service not known"),
    ConnectionResetError("reset"),
    ssl.SSLError("certificat"),
]


@pytest.mark.parametrize("exc", ECHECS, ids=lambda e: type(e).__name__ + str(getattr(e, "code", "")))
def test_CB3_erreur_reseau_code_2_avec_message(lancer, exc):
    code, out, err, appels = lancer([URL], leve=exc)
    assert code == 2 and out == b""
    assert err.strip()
    assert len(appels) == 1


def test_CB3_le_message_du_404_donne_le_code(lancer):
    _, _, err, _ = lancer([URL], leve=http_error(404))
    assert "404" in err


class ReponseQuiExpire(Reponse):
    def read(self, n=-1):
        raise TimeoutError("timed out")


def test_CB3_delai_depasse_pendant_la_lecture(lancer):
    code, out, err, _ = lancer([URL], reponse=ReponseQuiExpire(b"x"))
    assert code == 2 and out == b"" and err.strip()


@pytest.mark.parametrize("corps", [
    b"",
    b"   \n\t ",
    b"<html><body><script>var x = 1;</script><style>p{}</style>  \n </body></html>",
    b"<html><head><title></title></head><body><!-- rien --></body></html>",
])
def test_CB3_page_sans_texte_code_2(lancer, corps):
    code, out, err, _ = lancer([URL], corps)
    assert code == 2 and out == b"" and err.strip()


def test_CB3_type_non_textuel_code_2(lancer):
    code, out, err, _ = lancer([URL], b"%PDF-1.7 ...", type_="application/pdf")
    assert code == 2 and out == b"" and err.strip()


def test_CB3_page_trop_grande_code_2(lp, lancer, monkeypatch):
    monkeypatch.setattr(lp, "TAILLE_MAX", 100)
    code, out, err, _ = lancer([URL], b"<p>" + b"x" * 500 + b"</p>")
    assert code == 2 and out == b"" and err.strip()
