"""Critères V2.3 : scripts/lire_page.py --navigateur (Chromium headless via Playwright).

EA1 : une page dont le snippet n'apparaît qu'après exécution de JS est lue (mode brut et --chaine-json).
EA2 : sans --navigateur, sortie inchangée et Playwright jamais importé (sans Chromium).
EA3 : 401/403, délai dépassé, Playwright absent : code ≠ 0 et message explicite ; aucun contournement anti-robot.
R1  : wait_until="load" puis attente de stabilité du texte (max 5 s), pas networkidle.
R2  : LIRE_PAGE_HOTE_TEST n'accepte que 127.0.0.1:<port> exact, seulement avec --navigateur.

Les tests marqués « navigateur » exigent Playwright + Chromium (lancés par verifier.yml). Les autres tournent
partout : un faux paquet `playwright` en tête du PYTHONPATH note toute tentative d'import dans un fichier.
Les fixtures HTML sont servies par un serveur HTTP local (boucle locale) ; lire_page.py tourne en sous-processus.
"""
import http.server
import importlib.util
import os
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lire_page.py"
FIXTURES = ROOT / "tests" / "fixtures" / "lire_page"

SNIPPET = (
    "<!-- Pixel Code -->\n"
    "<script>\n"
    "  !function(w){w.px=w.px||function(){};}(window);\n"
    "  px('init', 'ID-0000');\n"
    "</script>\n"
    "<!-- End Pixel Code -->"
)

FAUX_PLAYWRIGHT = '''import os
import pathlib

pathlib.Path(os.environ["MARQUE_PLAYWRIGHT"]).write_text("importe", encoding="utf-8")
raise ImportError("faux playwright : import tenté")
'''


class Serveur(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        self.visites = []  # (en-tête Host, chemin)
        self.liberer = threading.Event()
        super().__init__(("127.0.0.1", 0), Gestionnaire)


class Gestionnaire(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def repondre(self, statut, corps=b"", type_="text/html; charset=utf-8", entetes=()):
        self.send_response(statut)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Connection", "close")
        for k, v in entetes:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        chemin = urllib.parse.urlsplit(self.path).path
        self.server.visites.append((self.headers.get("Host", ""), chemin))
        try:
            if chemin == "/401":
                self.repondre(401, b"<html><body>Authentification requise</body></html>")
            elif chemin == "/403":
                self.repondre(403, b"<html><body>Acces interdit</body></html>")
            elif chemin == "/lent":
                time.sleep(8)
                self.repondre(200, b"<html><body>Trop tard</body></html>")
            elif chemin == "/attente":  # requête qui reste pendante : la page ne devient jamais « idle réseau »
                self.server.liberer.wait(60)
                self.repondre(200, b"", "text/plain")
            elif chemin == "/redirection":
                port = self.server.server_address[1]
                self.repondre(302, b"", entetes=[("Location", f"http://localhost:{port}/js_snippet.html")])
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
    s.liberer.set()
    s.shutdown()
    s.server_close()


@pytest.fixture
def base(serveur):
    serveur.visites.clear()
    return f"http://127.0.0.1:{serveur.server_address[1]}"


@pytest.fixture
def faux_playwright(tmp_path):
    dossier = tmp_path / "faux"
    (dossier / "playwright").mkdir(parents=True)
    (dossier / "playwright" / "__init__.py").write_bytes(FAUX_PLAYWRIGHT.encode("utf-8"))
    return dossier, tmp_path / "marque_playwright"


def lancer(args, hote_test=None, faux=None, timeout=120):
    """lire_page.py en sous-processus. faux = (dossier du faux playwright, fichier marque) ou None."""
    env = {k: v for k, v in os.environ.items() if k not in ("LIRE_PAGE_HOTE_TEST", "PYTHONPATH", "MARQUE_PLAYWRIGHT")}
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if hote_test is not None:
        env["LIRE_PAGE_HOTE_TEST"] = hote_test
    if faux is not None:
        env["PYTHONPATH"] = str(faux[0])
        env["MARQUE_PLAYWRIGHT"] = str(faux[1])
    debut = time.monotonic()
    r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, env=env, cwd=str(ROOT),
                       timeout=timeout)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace"), time.monotonic() - debut


def hote(serveur):
    return f"127.0.0.1:{serveur.server_address[1]}"


# ---------- EA1 : le snippet n'apparaît qu'après exécution de JS ----------

def test_EA1_la_fixture_sans_navigateur_n_a_pas_le_snippet():
    spec = importlib.util.spec_from_file_location("lire_page_ea1", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    texte = mod.texte_de_html((FIXTURES / "js_snippet.html").read_text(encoding="utf-8"))
    assert texte.strip() == "Loading..."  # HTML servi : seul le texte de chargement, le snippet naît du JS


@pytest.mark.navigateur
def test_EA1_navigateur_snippet_tel_quel(serveur, base):
    code, out, err, _ = lancer(["--navigateur", f"{base}/js_snippet.html"], hote(serveur))
    assert code == 0, err
    assert out == (SNIPPET + "\n").encode("utf-8")


@pytest.mark.navigateur
def test_EA1_navigateur_chaine_json(serveur, base):
    code, out, err, _ = lancer(["--navigateur", f"{base}/js_json.html", "--chaine-json", "pixel_javascript"],
                               hote(serveur))
    assert code == 0, err
    assert out == (SNIPPET + "\n").encode("utf-8")


@pytest.mark.navigateur
def test_EA1_navigateur_ordre_des_arguments_indifferent(serveur, base):
    code, out, err, _ = lancer([f"{base}/js_snippet.html", "--navigateur"], hote(serveur))
    assert code == 0, err
    assert out == (SNIPPET + "\n").encode("utf-8")


# ---------- R1 : wait_until="load" puis stabilité du texte, pas networkidle ----------

@pytest.mark.navigateur
def test_R1_requete_pendante_snippet_lu_sans_delai_depasse(serveur, base):
    code, out, err, duree = lancer(["--navigateur", f"{base}/js_pendant.html"], hote(serveur))
    assert code == 0, err
    assert out == (SNIPPET + "\n").encode("utf-8")
    assert "délai" not in err
    assert duree < 25  # networkidle aurait attendu la requête pendante jusqu'au délai


@pytest.mark.navigateur
def test_R1_texte_qui_apparait_peu_apres_le_chargement(serveur, base):
    code, out, err, _ = lancer(["--navigateur", f"{base}/js_tardif.html"], hote(serveur))
    assert code == 0, err
    assert SNIPPET.encode("utf-8") in out
    assert b"Loading" not in out


@pytest.mark.navigateur
def test_R1_page_qui_ne_se_stabilise_jamais_s_arrete_apres_5_s(serveur, base):
    code, out, err, duree = lancer(["--navigateur", f"{base}/js_instable.html", "--delai", "30"], hote(serveur))
    assert code == 0, err
    assert SNIPPET.encode("utf-8") in out
    assert duree < 25  # attente de stabilité plafonnée à 5 s (démarrage de Chromium compris)


def test_R1_source_load_et_pas_networkidle():
    src = SCRIPT.read_text(encoding="utf-8")
    assert 'wait_until="load"' in src
    assert "networkidle" not in src


# ---------- sous-ressources et redirections vers une URL refusée ----------

@pytest.mark.navigateur
def test_sous_ressource_vers_localhost_jamais_requetee(serveur, base):
    code, out, err, _ = lancer(["--navigateur", f"{base}/js_sousressource.html"], hote(serveur))
    assert code == 0, err
    assert SNIPPET.encode("utf-8") in out
    time.sleep(0.5)
    assert not [v for v in serveur.visites if v[1].startswith("/espion")], serveur.visites


@pytest.mark.navigateur
def test_redirection_vers_localhost_refusee(serveur, base):
    code, out, err, _ = lancer(["--navigateur", f"{base}/redirection"], hote(serveur))
    assert code == 2 and out == b"" and err.startswith("lire_page : ")
    assert not [v for v in serveur.visites if v[0].startswith("localhost")], serveur.visites


# ---------- EA3 : échecs ----------

@pytest.mark.navigateur
@pytest.mark.parametrize("statut", ["401", "403"])
def test_EA3_statut_401_403_code_non_nul_et_message(serveur, base, statut):
    code, out, err, _ = lancer(["--navigateur", f"{base}/{statut}"], hote(serveur))
    assert code != 0 and out == b""
    assert statut in err and "Traceback" not in err


@pytest.mark.navigateur
def test_EA3_delai_depasse_code_non_nul_et_message(serveur, base):
    code, out, err, duree = lancer(["--navigateur", f"{base}/lent", "--delai", "2"], hote(serveur))
    assert code != 0 and out == b""
    assert "délai" in err and "Traceback" not in err
    assert duree < 7.5  # le serveur répond après 8 s : le délai de 2 s a coupé


def test_EA3_delai_par_defaut_30_s_en_mode_navigateur():
    spec = importlib.util.spec_from_file_location("lire_page_v23", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.DELAI == 20
    assert mod.DELAI_NAVIGATEUR == 30


def test_EA3_playwright_absent_message_explicite(base, serveur, faux_playwright):
    code, out, err, _ = lancer(["--navigateur", f"{base}/js_snippet.html"], hote(serveur), faux_playwright)
    assert code == 2 and out == b"" and err.startswith("lire_page : ")
    assert "playwright" in err.lower() and "Traceback" not in err
    assert faux_playwright[1].is_file()  # l'import a bien été tenté, une fois l'URL acceptée


def test_EA3_aucun_contournement_anti_robot_dans_le_source():
    src = SCRIPT.read_text(encoding="utf-8").lower()
    for interdit in ("user_agent", "extra_http_headers", "add_cookies", "http_credentials", "stealth", "bypass_csp"):
        assert interdit not in src, interdit


# ---------- R2 : LIRE_PAGE_HOTE_TEST, seul 127.0.0.1:<port> exact ----------

def cas_refuses(port):
    p, q = port, port + 1
    f = "js_snippet.html"
    return [
        (f"localhost:{p}", f"http://localhost:{p}/{f}"),
        (f"0.0.0.0:{p}", f"http://0.0.0.0:{p}/{f}"),
        (f"127.0.0.1:{p}", f"http://127.0.0.1:{q}/{f}"),     # autre port
        ("127.0.0.1", f"http://127.0.0.1:{p}/{f}"),           # sans port
        (f"127.0.0.1:{p}", f"http://127.0.0.2:{p}/{f}"),     # autre adresse de la boucle locale
        (f"127.0.0.1:{p}", f"https://127.0.0.1:{p}/{f}"),    # autre schéma
        (f"127.0.0.1:{p}", f"http://localhost:{p}/{f}"),     # l'hôte autorisé ne couvre pas localhost
        (f"127.0.0.1:{p}", f"http://user:mdp@127.0.0.1:{p}/{f}"),  # identifiants
        (f"127.0.0.1:{p}", f"http://127.0.0.1:{p}.evil.example/{f}"),
        (f"127.0.0.1:{p},localhost:{p}", f"http://localhost:{p}/{f}"),  # une seule valeur, pas de liste
        (f"*:{p}", f"http://127.0.0.1:{p}/{f}"),
        (f"[::1]:{p}", f"http://[::1]:{p}/{f}"),
    ]


def test_R2_hotes_refuses_code_2_sans_requete_ni_import(serveur, base, faux_playwright):
    for env, url in cas_refuses(serveur.server_address[1]):
        faux_playwright[1].unlink(missing_ok=True)
        serveur.visites.clear()
        code, out, err, _ = lancer(["--navigateur", url], env, faux_playwright)
        assert code == 2 and out == b"" and err.startswith("lire_page : "), (env, url, err)  # refus de l'outil
        assert serveur.visites == [], (env, url)
        assert not faux_playwright[1].exists(), (env, url)  # refus avant même d'importer Playwright
        assert "Traceback" not in err, (env, url, err)


def test_R2_sans_navigateur_la_variable_n_ouvre_rien(serveur, base, faux_playwright):
    code, out, err, _ = lancer([f"{base}/js_snippet.html"], hote(serveur), faux_playwright)
    assert code == 2 and out == b"" and err.startswith("lire_page : ")
    assert serveur.visites == []
    assert not faux_playwright[1].exists()


def test_R2_sans_variable_http_local_reste_refuse(serveur, base, faux_playwright):
    code, out, err, _ = lancer(["--navigateur", f"{base}/js_snippet.html"], None, faux_playwright)
    assert code == 2 and out == b"" and err.startswith("lire_page : ")
    assert serveur.visites == [] and not faux_playwright[1].exists()


@pytest.mark.parametrize("url", ["https://localhost/x", "https://127.0.0.1/x", "http://example.com/x",
                                 "https://intranet/x", "file:///etc/passwd", "https://user:pw@example.com/x"])
def test_R2_les_refus_habituels_restent_refuses_en_mode_navigateur(serveur, faux_playwright, url):
    code, out, err, _ = lancer(["--navigateur", url], hote(serveur), faux_playwright)
    assert code == 2 and out == b"" and err.startswith("lire_page : ")
    assert not faux_playwright[1].exists()


# ---------- EA2 : sans --navigateur, rien ne change et Playwright n'est jamais importé ----------

RUNNER = '''import importlib.util, io, sys
from email.message import Message
spec = importlib.util.spec_from_file_location("lire_page_ea2", sys.argv[1])
lp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lp)
CORPS = open(sys.argv[2], "rb").read()


class Reponse:
    def __init__(self, u):
        self.headers = Message()
        self.headers["Content-Type"] = "text/html; charset=utf-8"
        self._io = io.BytesIO(CORPS)
        self._u = u

    def read(self, n=-1):
        return self._io.read(n)

    def geturl(self):
        return self._u

    def close(self):
        pass


sortie = io.BytesIO()
code = lp.main(sys.argv[3:], sortie=sortie, ouvreur=lambda u, d: Reponse(u))
sys.stdout.buffer.write(sortie.getvalue())
sys.stderr.write("playwright importé : " + str("playwright" in sys.modules) + "\\n")
sys.exit(code)
'''


def lancer_statique(tmp_path, faux, corps_fichier, args):
    runner = tmp_path / "runner_ea2.py"
    runner.write_bytes(RUNNER.encode("utf-8"))
    env = {k: v for k, v in os.environ.items() if k not in ("LIRE_PAGE_HOTE_TEST", "PYTHONPATH")}
    env.update(PYTHONUTF8="1", PYTHONPATH=str(faux[0]), MARQUE_PLAYWRIGHT=str(faux[1]))
    r = subprocess.run([sys.executable, str(runner), str(SCRIPT), str(corps_fichier), *args],
                       capture_output=True, env=env, cwd=str(ROOT), timeout=60)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace")


def test_EA2_page_statique_sortie_inchangee_sans_importer_playwright(tmp_path, faux_playwright):
    page = FIXTURES / "prism.html"
    code, out, err = lancer_statique(tmp_path, faux_playwright, page, ["https://example.com/page"])
    assert code == 0, err
    assert "playwright importé : False" in err
    assert not faux_playwright[1].exists()
    # même sortie que la fonction texte_de_html seule (mode statique d'avant la V2.3)
    spec = importlib.util.spec_from_file_location("lire_page_ref", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    attendu = mod.texte_de_html(page.read_bytes().decode("utf-8")).replace("\r\n", "\n")
    assert out == (attendu if attendu.endswith("\n") else attendu + "\n").encode("utf-8")
    assert b"LEURRE-SCRIPT" not in out


def test_EA2_chaine_json_statique_sans_importer_playwright(tmp_path, faux_playwright):
    page = FIXTURES / "prism.html"
    code, out, err = lancer_statique(tmp_path, faux_playwright,
                                     page, ["https://example.com/page", "--chaine-json", "pixel_javascript"])
    assert code == 0, err
    assert "playwright importé : False" in err and not faux_playwright[1].exists()
    assert out.startswith(b"<!-- Snap Pixel Code -->\n<script type='text/javascript'>")


def test_EA2_page_sans_texte_statique_reste_code_2(tmp_path, faux_playwright):
    vide = tmp_path / "vide.html"
    vide.write_bytes(b"<html><head><script>x()</script></head><body></body></html>")
    code, out, err = lancer_statique(tmp_path, faux_playwright, vide, ["https://example.com/page"])
    assert code == 2 and out == b""
    assert "page sans texte" in err
    assert not faux_playwright[1].exists()
