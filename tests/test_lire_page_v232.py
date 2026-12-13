"""Critères V2.3.2 (GA) : scripts/lire_page.py --liens.

GA1 : une page sans snippet mais avec un lien vers la page qui le contient : --liens (avec et sans --navigateur)
      liste les liens absolus de la page, un par ligne « URL<TAB>texte du lien », code 0.
GA2 : page sans lien : sortie vide, code 0.
GA3 : 401/403/délai : code ≠ 0 (comme EA3), aucun contournement anti-robot.
Non-régression : sans --liens, sortie identique à celle d'avant.

Mode statique : faux ouvreur (aucun réseau), comme test_lire_page_v21. Mode navigateur : serveur HTTP local et
LIRE_PAGE_HOTE_TEST, comme test_lire_page_v23 (tests marqués « navigateur », lancés en CI). Les comparaisons
portent sur des ensembles de liens, jamais sur leur ordre.
"""
import http.server
import importlib.util
import io
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lire_page.py"
FIXTURES = ROOT / "tests" / "fixtures" / "lire_page"
URL_DEPART = "https://aide.exemple.com/guide/liens_depart.html"

SNIPPET_CIBLE = (
    "<!-- Base Code -->\n"
    "<script>\n"
    "  rdx('init', 'ID-1111');\n"
    "</script>\n"
    "<!-- End Base Code -->"
)

# sortie de lire_page.py SANS --liens sur liens_depart.html, avant V2.3.2 (octet pour octet)
SORTIE_SANS_LIENS = (
    "\nGuide\n\n\nGuide de l'éditeur\n\nAucun snippet sur cette page.\n\nInstall\n   the   guide\n"
    "Manual events\nAutre\nMail\nScript\nHaut\nDoublon\nSans href\n\n\n"
).encode("utf-8")


def fixture(nom):
    return (FIXTURES / nom).read_bytes()


def charger():
    assert SCRIPT.is_file(), "scripts/lire_page.py absent"
    spec = importlib.util.spec_from_file_location("lire_page_v232", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parser(sortie):
    """Sortie de --liens -> {url: texte}. Une ligne par lien, une seule tabulation, LF, pas de doublon."""
    texte = sortie.decode("utf-8")
    assert "\r" not in texte
    assert texte == "" or texte.endswith("\n")
    liens = {}
    for ligne in texte.splitlines():
        assert ligne.count("\t") == 1, repr(ligne)
        url, intitule = ligne.split("\t")
        assert url not in liens, f"lien en double : {url}"
        liens[url] = intitule
    return liens


# ---------- mode statique : faux ouvreur ----------

class Reponse:
    def __init__(self, corps, type_, url):
        self._io = io.BytesIO(corps)
        self.headers = Message()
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
def lancer_statique(capsys):
    lp = charger()

    def _lancer(argv, corps=b"", url=URL_DEPART, final=None, leve=None, type_="text/html; charset=utf-8"):
        appels = []

        def faux(u, delai):
            appels.append((u, delai))
            if leve is not None:
                raise leve
            return Reponse(corps, type_, final or u)

        sortie = io.BytesIO()
        code = lp.main(list(argv), sortie=sortie, ouvreur=faux)
        return code, sortie.getvalue(), capsys.readouterr().err, appels
    return _lancer


# ---------- GA1 : les liens absolus de la page, statique ----------

def test_GA1_statique_liens_absolus_avec_leur_texte(lancer_statique):
    code, out, err, appels = lancer_statique(["--liens", URL_DEPART], fixture("liens_depart.html"))
    assert code == 0, err
    assert len(appels) == 1
    assert parser(out) == {
        "https://aide.exemple.com/s/article/install-guide": "Install the guide",  # espaces regroupés
        "https://aide.exemple.com/guide/liens_cible.html": "Manual events",  # doublon (fragment retiré) : le premier
        "https://autre.example.org/page?x=1": "Autre",  # fragment retiré
    }


def test_GA1_statique_ni_mailto_ni_javascript_ni_ancre_ni_script(lancer_statique):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], fixture("liens_depart.html"))
    assert code == 0 and out != b"", err
    texte = out.decode("utf-8")
    for absent in ("mailto:", "javascript:", "#", "faux.example.com", "Sans href"):
        assert absent not in texte, absent


def test_GA1_statique_options_dans_n_importe_quel_ordre(lancer_statique):
    a = lancer_statique(["--liens", URL_DEPART], fixture("liens_depart.html"))
    b = lancer_statique([URL_DEPART, "--liens"], fixture("liens_depart.html"))
    assert a[0] == b[0] == 0
    assert parser(a[1]) == parser(b[1])


def test_GA1_statique_sortie_deterministe(lancer_statique):
    a = lancer_statique(["--liens", URL_DEPART], fixture("liens_depart.html"))
    b = lancer_statique(["--liens", URL_DEPART], fixture("liens_depart.html"))
    assert a[1] == b[1] and a[1] != b""


def test_GA1_statique_base_href_respecte(lancer_statique):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], fixture("liens_base.html"))
    assert code == 0, err
    assert parser(out) == {"https://docs.exemple.com/v2/a.html": "Setup",
                           "https://docs.exemple.com/racine": "Racine"}


def test_GA1_statique_url_finale_apres_redirection(lancer_statique):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], fixture("liens_depart.html"),
                                        final="https://final.exemple.com/x/y.html")
    assert code == 0, err
    assert set(parser(out)) == {"https://final.exemple.com/s/article/install-guide",
                                "https://final.exemple.com/x/liens_cible.html",
                                "https://autre.example.org/page?x=1"}


def test_GA1_statique_liens_injectes_par_js_absents(lancer_statique):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], fixture("liens_js.html"))
    assert code == 0 and out == b""  # sans --navigateur, le JavaScript ne s'exécute pas
    assert err.startswith("lire_page : ") and "--navigateur" in err  # le message suggère le navigateur


def test_GA1_statique_playwright_jamais_importe(monkeypatch, lancer_statique):
    monkeypatch.setitem(sys.modules, "playwright", None)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], fixture("liens_depart.html"))
    assert code == 0, err
    assert len(parser(out)) == 3


def test_GA1_option_documentee():
    assert "--liens" in charger().__doc__


# ---------- GA2 : aucune page sans lien ----------

@pytest.mark.parametrize("nom", ["liens_aucun.html", "liens_vide.html"])
def test_GA2_statique_page_sans_lien_sortie_vide_code_0(lancer_statique, nom):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], fixture(nom))
    assert code == 0, err
    assert out == b""
    assert "Traceback" not in err


# ---------- GA3 : échecs, aucun contournement ----------

def http_error(code):
    return urllib.error.HTTPError(URL_DEPART, code, "erreur", Message(), None)


@pytest.mark.parametrize("code_http", [401, 403, 404])
def test_GA3_statique_statut_http_code_non_nul(lancer_statique, code_http):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], leve=http_error(code_http))
    assert code != 0 and out == b""
    assert str(code_http) in err and "Traceback" not in err


@pytest.mark.parametrize("exc", [TimeoutError("timed out"), urllib.error.URLError(TimeoutError("timed out"))],
                         ids=["TimeoutError", "URLError"])
def test_GA3_statique_delai_depasse_code_non_nul(lancer_statique, exc):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], leve=exc)
    assert code != 0 and out == b""
    assert err.startswith("lire_page : ") and "Traceback" not in err


def test_GA3_statique_type_non_textuel_code_non_nul(lancer_statique):
    code, out, err, _ = lancer_statique(["--liens", URL_DEPART], b"\x89PNG", type_="image/png")
    assert code != 0 and out == b"" and "Traceback" not in err
    assert err.startswith("lire_page : ") and "non textuel" in err


@pytest.mark.parametrize("url", ["http://aide.exemple.com/x", "https://localhost/x", "https://127.0.0.1/x",
                                 "https://intranet/x", "https://user:mdp@aide.exemple.com/x"])
def test_GA3_statique_url_refusee_sans_requete(lancer_statique, url):
    code, out, err, appels = lancer_statique(["--liens", url], fixture("liens_depart.html"))
    assert code == 2 and out == b"" and appels == []
    assert err.startswith("lire_page : URL refusée")


def test_GA3_liens_et_chaine_json_incompatibles(lancer_statique):
    code, out, err, _ = lancer_statique(["--liens", "--chaine-json", "snippet", URL_DEPART],
                                        fixture("liens_depart.html"))
    assert code == 2 and out == b""
    assert err.startswith("lire_page : ") and "Traceback" not in err


def test_GA3_aucun_contournement_anti_robot_dans_le_source():
    src = SCRIPT.read_text(encoding="utf-8").lower()
    for interdit in ("user_agent", "extra_http_headers", "add_cookies", "http_credentials", "stealth", "bypass_csp"):
        assert interdit not in src, interdit


# ---------- non-régression : sans --liens, sortie identique ----------

def test_GA_non_regression_sortie_sans_liens_a_l_octet_pres(lancer_statique):
    code, out, err, _ = lancer_statique([URL_DEPART], fixture("liens_depart.html"))
    assert code == 0, err
    assert out == SORTIE_SANS_LIENS


# ---------- mode navigateur : serveur local ----------

class Serveur(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Gestionnaire)


class Gestionnaire(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def repondre(self, statut, corps=b"", type_="text/html; charset=utf-8"):
        self.send_response(statut)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        chemin = urllib.parse.urlsplit(self.path).path
        try:
            if chemin == "/401":
                self.repondre(401, b"<html><body>Authentification requise</body></html>")
            elif chemin == "/403":
                self.repondre(403, b"<html><body>Acces interdit</body></html>")
            elif chemin == "/lent":
                time.sleep(8)
                self.repondre(200, b"<html><body>Trop tard</body></html>")
            elif (FIXTURES / chemin.lstrip("/")).is_file() and chemin.endswith(".html"):
                self.repondre(200, (FIXTURES / chemin.lstrip("/")).read_bytes())
            else:
                self.repondre(404, b"absent", "text/plain")
        except (BrokenPipeError, ConnectionError):
            pass


@pytest.fixture(scope="module")
def serveur():
    s = Serveur()
    fil = threading.Thread(target=s.serve_forever, daemon=True)
    fil.start()
    yield s
    s.shutdown()
    s.server_close()


@pytest.fixture
def base(serveur):
    return f"http://127.0.0.1:{serveur.server_address[1]}"


def lancer(args, serveur, timeout=120):
    env = {k: v for k, v in os.environ.items() if k not in ("LIRE_PAGE_HOTE_TEST", "PYTHONPATH")}
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["LIRE_PAGE_HOTE_TEST"] = f"127.0.0.1:{serveur.server_address[1]}"
    debut = time.monotonic()
    r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, env=env, cwd=str(ROOT),
                       timeout=timeout)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace"), time.monotonic() - debut


@pytest.mark.navigateur
def test_GA1_navigateur_liens_absolus_avec_leur_texte(serveur, base):
    code, out, err, _ = lancer(["--liens", "--navigateur", f"{base}/liens_depart.html"], serveur)
    assert code == 0, err
    assert parser(out) == {
        f"{base}/s/article/install-guide": "Install the guide",
        f"{base}/liens_cible.html": "Manual events",
        "https://autre.example.org/page?x=1": "Autre",
    }


@pytest.mark.navigateur
def test_GA1_navigateur_on_suit_le_lien_jusqu_au_snippet(serveur, base):
    code, out, err, _ = lancer(["--navigateur", f"{base}/liens_depart.html"], serveur)
    assert code == 0, err
    assert "rdx(" not in out.decode("utf-8")  # la page de départ n'a pas le snippet
    code, out, err, _ = lancer(["--liens", "--navigateur", f"{base}/liens_depart.html"], serveur)
    cible = next(u for u, t in parser(out).items() if u.endswith("/liens_cible.html"))
    code, out, err, _ = lancer(["--navigateur", cible], serveur)
    assert code == 0, err
    assert SNIPPET_CIBLE in out.decode("utf-8")


@pytest.mark.navigateur
def test_GA1_navigateur_liens_injectes_par_js(serveur, base):
    code, out, err, _ = lancer(["--liens", "--navigateur", f"{base}/liens_js.html"], serveur)
    assert code == 0, err
    assert parser(out) == {f"{base}/injecte.html": "Setup injecté"}


@pytest.mark.navigateur
@pytest.mark.parametrize("nom", ["liens_aucun.html", "liens_vide.html"])
def test_GA2_navigateur_page_sans_lien_sortie_vide_code_0(serveur, base, nom):
    code, out, err, _ = lancer(["--liens", "--navigateur", f"{base}/{nom}"], serveur)
    assert code == 0, err
    assert out == b""


@pytest.mark.navigateur
@pytest.mark.parametrize("statut", ["401", "403"])
def test_GA3_navigateur_statut_401_403_code_non_nul(serveur, base, statut):
    code, out, err, _ = lancer(["--liens", "--navigateur", f"{base}/{statut}"], serveur)
    assert code != 0 and out == b""
    assert statut in err and "Traceback" not in err


@pytest.mark.navigateur
def test_GA3_navigateur_delai_depasse_code_non_nul(serveur, base):
    code, out, err, duree = lancer(["--liens", "--navigateur", f"{base}/lent", "--delai", "2"], serveur)
    assert code != 0 and out == b""
    assert "délai" in err and "Traceback" not in err
    assert duree < 7.5
