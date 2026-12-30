"""Critères V2.7 : interface web locale (IA démarrage et sécurité, IB analyse d'un dossier, IC analyse d'un zip,
ID stockage, IE liste et affichage, IF non-régression / README).

Le serveur tourne dans un fil de ce processus (port 0, dossier de données dans tmp_path, horloge injectée) ; seuls
les tests de démarrage (IA) lancent `python -m shopify_consent.web` en sous-processus. Les thèmes et les zips sont
écrits par les tests (octets UTF-8, fins de ligne LF) ou copiés depuis tests/fixtures/ sans les modifier.
Toute comparaison de sortie fixe son encodage (UTF-8) et ses fins de ligne (CRLF ramenés à LF). Aucun ordre n'est
supposé, sauf là où le critère le fixe (IE1 : liste ; IE2 : ordre de analyse.json).
"""
import html
import http.client
import io
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import urllib.request
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(ROOT / "src"))

DEBUT = datetime(2026, 12, 16, 10, 0, 0)
MIO = 1024 * 1024
UUID = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
MESSAGE_OUTIL = "erreur : le dossier de données ne doit pas être dans le dossier de l'outil"
UC_AUTO = ('<script id="Cookiebot" src="https://consent.cookiebot.com/uc.js" data-cbid="x" '
           'data-blockingmode="auto" type="text/javascript"></script>')
META_JS = """!function(f,b,e,v,n,t,s)
{if(f.fbq)return;n=f.fbq=function(){n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)};
if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];
s.parentNode.insertBefore(t,s)}(window, document,'script',
'https://connect.facebook.net/en_US/fbevents.js');
fbq('init', '123456');
fbq('track', 'PageView');
"""
GTM_NOSCRIPT = ('<noscript><iframe src="https://www.googletagmanager.com/ns.html?id=GTM-ABCDEFGH" height="0" '
                'width="0" style="display:none;visibility:hidden"></iframe></noscript>')


# ---------- outils ----------

class Reponse:
    def __init__(self, status, headers, octets):
        self.status, self.headers, self.octets = status, headers, octets

    @property
    def texte(self):
        return self.octets.decode("utf-8")

    @property
    def lisible(self):
        """Texte de la page, entités HTML décodées."""
        return html.unescape(self.texte)


class Serveur:
    def __init__(self, srv, donnees, horloge):
        self.srv, self.donnees, self.horloge = srv, donnees, horloge
        self.port = srv.server_address[1]
        self.jeton = srv.jeton


@pytest.fixture
def s(tmp_path):
    from shopify_consent.web.serveur import creer_serveur
    donnees = tmp_path / "donnees"
    donnees.mkdir()
    horloge = {"t": DEBUT}
    srv = creer_serveur(donnees, 0, maintenant=lambda: horloge["t"])
    fil = threading.Thread(target=srv.serve_forever, daemon=True)
    fil.start()
    yield Serveur(srv, donnees, horloge)
    srv.shutdown()
    srv.server_close()
    fil.join(10)


def req(s, methode, chemin, corps=None, entetes=None, host=None):
    h = dict(entetes or {})
    if host is not None:
        h["Host"] = host
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=60)
    try:
        c.request(methode, chemin, body=corps, headers=h)
        r = c.getresponse()
        return Reponse(r.status, r.headers, r.read())
    finally:
        c.close()


def get(s, chemin, host=None):
    return req(s, "GET", chemin, host=host)


def multipart(champs, fichier=None):
    """Corps multipart/form-data comme l'envoie un navigateur (noms en UTF-8 brut ; partie fichier vide si aucun)."""
    b = "----frontiere7d1c"
    morceaux = []
    for cle, valeur in champs.items():
        morceaux.append(f'--{b}\r\nContent-Disposition: form-data; name="{cle}"\r\n\r\n'.encode("utf-8")
                        + valeur.encode("utf-8") + b"\r\n")
    nom, contenu = fichier if fichier else ("", b"")
    morceaux.append(f'--{b}\r\nContent-Disposition: form-data; name="zip"; filename="{nom}"\r\n'
                    f'Content-Type: application/octet-stream\r\n\r\n'.encode("utf-8") + contenu + b"\r\n")
    morceaux.append(f"--{b}--\r\n".encode("ascii"))
    return b"".join(morceaux), f"multipart/form-data; boundary={b}"


def poster(s, client, boutique, chemin="", zip_=None, jeton="ok", host=None):
    corps, ctype = multipart({"client": client, "boutique": boutique, "chemin": chemin}, zip_)
    url = "/analyser"
    if jeton == "ok":
        url += f"?jeton={s.jeton}"
    elif jeton is not None:
        url += f"?jeton={jeton}"
    return req(s, "POST", url, corps, {"Content-Type": ctype}, host)


def copie(nom, dest):
    shutil.copytree(FIXTURES / nom, dest)
    return dest


def ecrire(racine, fichiers):
    for nom, contenu in fichiers.items():
        p = Path(racine) / nom
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(contenu.encode("utf-8") if isinstance(contenu, str) else contenu)
    return Path(racine)


def rapports(donnees):
    return sorted(p for c in Path(donnees).iterdir() if c.is_dir() and not c.name.startswith(".")
                  for p in c.iterdir() if p.is_dir())


def un_rapport(s):
    r = rapports(s.donnees)
    assert len(r) == 1, r
    return r[0]


def vide(donnees):
    assert list(Path(donnees).iterdir()) == []


def env_web(**extra):
    env = dict(os.environ)
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    env.update(extra)
    return env


def cli(chemin, *args):
    p = subprocess.run([sys.executable, "-m", "shopify_consent", str(chemin), *args], capture_output=True,
                       env=env_web(), cwd=str(ROOT), timeout=120)
    return p.returncode, p.stdout.replace(b"\r\n", b"\n"), p.stderr.decode("utf-8").replace("\r\n", "\n")


def cli_json(chemin):
    return cli(chemin, "--json")[1]


def txt(fragment):
    """Texte visible d'un fragment ; les espaces insécables de la version client deviennent des espaces."""
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).replace("\u00a0", " ").strip()


def groupes(page):
    """[(client, [ {classe de cellule: texte} ])] dans l'ordre de la page d'accueil."""
    res = []
    for m in re.finditer(r'<h2 class="client">(.*?)</h2>|<tr class="rapport">(.*?)</tr>', page, re.S):
        if m.group(1) is not None:
            res.append((txt(m.group(1)), []))
        else:
            res[-1][1].append({c: txt(v) for c, v in re.findall(r'<td class="([a-z-]+)">(.*?)</td>', m.group(2), re.S)})
    return res


def liste(page, classe):
    m = re.search(rf'<ul class="{classe}">(.*?)</ul>', page, re.S)
    return [txt(i) for i in re.findall(r"<li>(.*?)</li>", m.group(1), re.S)] if m else []


def lignes_tableau(page):
    m = re.search(r'<table class="trouvailles">(.*?)</table>', page, re.S)
    assert m, "tableau des trouvailles absent"
    lignes = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S):
        cellules = [txt(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if cellules:
            lignes.append(cellules)
    return lignes


def faire_zip(entrees):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, contenu in entrees:
            z.writestr(nom, contenu)
    return buf.getvalue()


def zip_dossier(dossier, racine=""):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(Path(dossier).rglob("*")):
            if p.is_file():
                arc = p.relative_to(dossier).as_posix()
                z.writestr(f"{racine}/{arc}" if racine else arc, p.read_bytes())
    return buf.getvalue()


def zip_gros(mo):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("layout/theme.liquid", "<html></html>\n")
        zi = zipfile.ZipInfo("assets/gros.bin")
        zi.compress_type = zipfile.ZIP_DEFLATED
        with z.open(zi, "w", force_zip64=True) as f:
            bloc = bytes(MIO)
            for _ in range(mo):
                f.write(bloc)
    return buf.getvalue()


def ecrire_rapport(donnees, client, nom, analyse, boutique="b.fr", code=1, rapport=None):
    d = Path(donnees) / client / nom
    d.mkdir(parents=True)
    (d / "analyse.json").write_bytes((json.dumps(analyse, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    r = rapport if rapport is not None else {
        "format": "rapport-v1", "client": client, "boutique": boutique, "date": "2026-12-16T10:00:00",
        "sources": [{"type": "statique", "version_outil": "0.1.0", "theme": "x", "code_sortie": code,
                     "fichier": "analyse.json"}]}
    (d / "rapport.json").write_bytes((json.dumps(r, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return d


def analyse_type(trouvailles=(), code=1):
    return {"trouvailles": list(trouvailles), "non_analyses": [], "apps_actives": [], "apps_blocs": [],
            "code_sortie": code}


def lancer_web(*args, env=None, cwd=None):
    return subprocess.Popen([sys.executable, "-m", "shopify_consent.web", *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env or env_web(),
                            cwd=str(cwd or ROOT))


def executer_web(args, env=None, cwd=None):
    return subprocess.run([sys.executable, "-m", "shopify_consent.web", *args], capture_output=True, text=True,
                          encoding="utf-8", env=env or env_web(), cwd=str(cwd or ROOT), timeout=60)


def premiere_ligne(proc, delai=30):
    res = []
    fil = threading.Thread(target=lambda: res.append(proc.stdout.readline()), daemon=True)
    fil.start()
    fil.join(delai)
    assert res, "aucune sortie dans le délai"
    return res[0].rstrip("\r\n")


def arreter(proc):
    proc.kill()
    proc.wait(15)
    proc.stdout.close()
    proc.stderr.close()


MOTIF_LIGNE = r"Interface : http://127\.0\.0\.1:(\d+)/\?jeton=([A-Za-z0-9_-]{32,})"


# ---------- IA : démarrage et sécurité locale ----------

def test_IA1_demarrage_jeton_et_accueil_vide(tmp_path):
    donnees = tmp_path / "pas encore là"
    jetons = []
    for _ in range(2):
        p = lancer_web("--donnees", str(donnees), "--port", "0", "--sans-navigateur", cwd=tmp_path)
        try:
            m = re.fullmatch(MOTIF_LIGNE, premiere_ligne(p))
            assert m, "ligne « Interface : http://127.0.0.1:<port>/?jeton=<jeton> » attendue"
            port, jeton = m.groups()
            jetons.append(jeton)
            assert donnees.is_dir()  # créé s'il n'existe pas
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/?jeton={jeton}", timeout=30) as r:
                page = r.read().decode("utf-8")
                assert r.status == 200
            assert '<tr class="rapport">' not in page
        finally:
            arreter(p)
    assert jetons[0] != jetons[1]


def test_IA1_ecoute_sur_127_0_0_1_et_jeton_different(tmp_path):
    from shopify_consent.web.serveur import creer_serveur
    d = tmp_path / "d"
    d.mkdir()
    a, b = creer_serveur(d, 0), creer_serveur(d, 0)
    try:
        assert a.server_address[0] == "127.0.0.1" and b.server_address[0] == "127.0.0.1"
        assert len(a.jeton) >= 32 and len(b.jeton) >= 32 and a.jeton != b.jeton
    finally:
        a.server_close()
        b.server_close()


def test_IA1_dossier_par_defaut_et_aide(tmp_path):
    maison = tmp_path / "maison"
    maison.mkdir()
    env = env_web(HOME=str(maison), USERPROFILE=str(maison))
    p = lancer_web("--port", "0", "--sans-navigateur", env=env, cwd=tmp_path)
    try:
        assert re.fullmatch(MOTIF_LIGNE, premiere_ligne(p))
        assert (maison / "Documents" / "diagnostics-rgpd").is_dir()
    finally:
        arreter(p)
    aide = executer_web(["--help"], cwd=tmp_path)
    assert aide.returncode == 0
    assert "8765" in aide.stdout and "diagnostics-rgpd" in aide.stdout


def test_IA1_navigateur_ouvert_et_ctrl_c_propre(tmp_path, monkeypatch, capsys):
    import socketserver
    import webbrowser
    from shopify_consent import web

    def interrompre(self, *a, **k):
        raise KeyboardInterrupt

    monkeypatch.setattr(socketserver.BaseServer, "serve_forever", interrompre)
    appels = []
    monkeypatch.setattr(webbrowser, "open", lambda url, *a, **k: appels.append(url) or True)
    assert web.main(["--donnees", str(tmp_path / "d1"), "--port", "0"]) == 0  # Ctrl+C : arrêt propre, code 0
    sortie = capsys.readouterr().out
    url = re.search(r"^Interface : (\S+)$", sortie, re.M).group(1)
    assert appels == [url]
    appels.clear()
    assert web.main(["--donnees", str(tmp_path / "d2"), "--port", "0", "--sans-navigateur"]) == 0
    assert appels == []


@pytest.mark.skipif(os.name == "nt", reason="SIGINT à un sous-processus : POSIX seulement")
def test_IA1_sigint_code_0(tmp_path):
    p = lancer_web("--donnees", str(tmp_path / "d"), "--port", "0", "--sans-navigateur", cwd=tmp_path)
    try:
        assert re.fullmatch(MOTIF_LIGNE, premiere_ligne(p))
        p.send_signal(signal.SIGINT)
        assert p.wait(30) == 0
    finally:
        arreter(p)


def test_IA2_ecriture_sans_jeton_ou_mauvais_jeton(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    for jeton in (None, "mauvais", "x" * len(s.jeton)):
        r = poster(s, "Client", "b.fr", str(theme), jeton=jeton)
        assert r.status == 403, jeton
        vide(s.donnees)


@pytest.mark.parametrize("host", ["evil.example:{port}", "127.0.0.1:1", "127.0.0.1", "evil.example"])
def test_IA3_hote_refuse_sur_toutes_les_pages(s, tmp_path, host):
    host = host.format(port=s.port)
    for chemin in ("/", "/nouveau", "/rapport/a/b", "/inconnue"):
        assert get(s, chemin, host=host).status == 400, chemin
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Client", "b.fr", str(theme), host=host).status == 400
    vide(s.donnees)


def test_IA3_hotes_acceptes(s):
    assert get(s, "/", host=f"127.0.0.1:{s.port}").status == 200
    assert get(s, "/", host=f"localhost:{s.port}").status == 200


def test_IA4_donnees_dans_le_dossier_de_l_outil(tmp_path):
    cible = ROOT / "tests" / "donnees_x"
    try:
        for dossier in (ROOT, cible):
            r = executer_web(["--donnees", str(dossier), "--port", "0", "--sans-navigateur"])
            assert r.returncode == 2, r.stdout + r.stderr
            assert MESSAGE_OUTIL in r.stderr
            assert "Interface :" not in r.stdout
        assert not cible.exists()
    finally:
        shutil.rmtree(cible, ignore_errors=True)


def test_IA4_dossier_d_un_outil_shopify_consent_et_autre_projet(tmp_path):
    ecrire(tmp_path / "outil", {"pyproject.toml": '[project]\nname = "shopify-consent"\nversion = "9.9"\n'})
    r = executer_web(["--donnees", str(tmp_path / "outil" / "d"), "--port", "0", "--sans-navigateur"], cwd=tmp_path)
    assert r.returncode == 2 and MESSAGE_OUTIL in r.stderr
    assert not (tmp_path / "outil" / "d").exists()
    ecrire(tmp_path / "autre", {"pyproject.toml": '[project]\nname = "autre-projet"\nversion = "1"\n'})
    p = lancer_web("--donnees", str(tmp_path / "autre" / "d"), "--port", "0", "--sans-navigateur", cwd=tmp_path)
    try:
        assert re.fullmatch(MOTIF_LIGNE, premiere_ligne(p))
    finally:
        arreter(p)


@pytest.mark.reseau
def test_IA4_outil_installe_par_pip(tmp_path):
    src = tmp_path / "projet"
    src.mkdir()
    shutil.copy(ROOT / "pyproject.toml", src)
    shutil.copy(ROOT / "README.md", src)
    shutil.copytree(ROOT / "src", src / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    bindir = venv / ("Scripts" if os.name == "nt" else "bin")
    py = bindir / ("python.exe" if os.name == "nt" else "python")
    pip = subprocess.run([str(py), "-m", "pip", "install", str(src)], capture_output=True, text=True)
    assert pip.returncode == 0, pip.stdout + pip.stderr  # échec explicite, pas de skip
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONUTF8"] = "1"
    pkg = subprocess.run([str(py), "-I", "-c", "import shopify_consent; print(shopify_consent.__file__)"],
                         capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(tmp_path))
    dossier_paquet = Path(pkg.stdout.strip()).parent
    for cible in (src / "donnees", dossier_paquet / "donnees"):
        r = subprocess.run([str(py), "-m", "shopify_consent.web", "--donnees", str(cible), "--port", "0",
                            "--sans-navigateur"], capture_output=True, text=True, encoding="utf-8", env=env,
                           cwd=str(tmp_path), timeout=60)
        assert r.returncode == 2, r.stdout + r.stderr
        assert MESSAGE_OUTIL in r.stderr
        assert not cible.exists()


def test_IA5_port_occupe(tmp_path):
    occupe = socket.socket()
    occupe.bind(("127.0.0.1", 0))
    occupe.listen(1)
    port = occupe.getsockname()[1]
    try:
        r = executer_web(["--donnees", str(tmp_path / "d"), "--port", str(port), "--sans-navigateur"], cwd=tmp_path)
    finally:
        occupe.close()
    assert r.returncode == 2, r.stdout + r.stderr
    assert str(port) in r.stderr and "--port" in r.stderr
    assert "Interface :" not in r.stdout


def test_IA6_aucune_ressource_externe_et_en_tetes(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Client", "b.fr", str(theme)).status == 303
    dossier = un_rapport(s)
    pages = [get(s, "/"), get(s, "/nouveau"), get(s, f"/rapport/{quote(dossier.parent.name)}/{quote(dossier.name)}")]
    for r in pages:
        assert r.status == 200
        assert not re.search(r"""(?:src|href|action)\s*=\s*["']?\s*(?:https?:|//)""", r.texte, re.I)
        assert "default-src 'none'" in r.headers["Content-Security-Policy"]
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["Content-Type"].replace(" ", "").lower() == "text/html;charset=utf-8"


def test_IB_formulaire(s):
    page = get(s, "/nouveau").texte
    assert 'method="post"' in page.lower() and 'enctype="multipart/form-data"' in page.lower()
    assert f'/analyser?jeton={s.jeton}' in page
    for nom in ("client", "boutique", "chemin", "zip"):
        assert f'name="{nom}"' in page


# ---------- IB : analyse d'un dossier ----------

def test_IB1_rapport_cree_et_redirection(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    r = poster(s, "Boutique Été", "ete.myshopify.com", str(theme))
    assert r.status == 303
    loc = r.headers["Location"]
    assert loc.endswith(f"?jeton={s.jeton}")  # la redirection garde le jeton
    chemin = unquote(urlsplit(loc).path)
    assert chemin.startswith("/rapport/Boutique Été/2026-12-16_100000_ete.myshopify.com")
    dossier = s.donnees / "Boutique Été" / "2026-12-16_100000_ete.myshopify.com"
    assert dossier.is_dir() and un_rapport(s) == dossier
    page = get(s, loc)
    assert page.status == 200
    for attendu in ("Boutique Été", "ete.myshopify.com", "Meta Pixel", "non conditionné"):
        assert attendu in page.texte


def test_IB2_analyse_json_identique_a_la_cli(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Client", "b.fr", str(theme)).status == 303
    octets = (un_rapport(s) / "analyse.json").read_bytes()
    assert octets == cli_json(theme)
    assert octets.endswith(b"\n") and not octets.endswith(b"\n\n") and b"\r" not in octets
    octets.decode("utf-8")


def test_IB3_chemin_avec_espaces_et_accents(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "mon thème été")
    for chemin in (str(theme), f'"{theme}"'):  # tel quel, puis « Copier en tant que chemin »
        assert poster(s, "Client", "b.fr", chemin).status == 303
        s.horloge["t"] += timedelta(seconds=1)
    attendu = cli_json(theme)
    analyses = [p / "analyse.json" for p in rapports(s.donnees)]
    assert len(analyses) == 2
    assert all(a.read_bytes() == attendu for a in analyses)


def test_IB4_pas_un_theme_aucun_rapport(s, tmp_path):
    inexistant = tmp_path / "nexiste_pas"
    pas_theme = copie("c2_no_theme_liquid", tmp_path / "pas_theme")
    for chemin in (inexistant, pas_theme):
        message = cli(chemin)[2].strip()
        assert message.startswith("erreur :")
        r = poster(s, "Client", "b.fr", str(chemin))
        assert r.status == 400
        assert message in r.lisible
        vide(s.donnees)


def test_IB5_analyse_incomplete(s, tmp_path):
    theme = copie("c5_unclosed_if", tmp_path / "theme")
    assert poster(s, "Client", "b.fr", str(theme)).status == 303
    dossier = un_rapport(s)
    page = get(s, f"/rapport/{quote(dossier.parent.name)}/{quote(dossier.name)}")
    assert page.status == 200
    assert "Analyse incomplète (code 2)" in page.lisible
    data = json.loads((dossier / "analyse.json").read_bytes())
    assert data["code_sortie"] == 2
    assert liste(page.texte, "non-analyses") == [f"{u['fichier']} : {u['raison']}" for u in data["non_analyses"]]
    assert "snippets/unclosed.liquid" in liste(page.texte, "non-analyses")[0]


def test_IB5_pas_de_bandeau_sans_code_2(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    poster(s, "Client", "b.fr", str(theme))
    dossier = un_rapport(s)
    assert "Analyse incomplète" not in get(s, f"/rapport/{quote(dossier.parent.name)}/{quote(dossier.name)}").lisible


@pytest.mark.parametrize("client, boutique, chemin, zip_, champ", [
    ("", "b.fr", "T", None, "client"),
    ("   ", "b.fr", "T", None, "client"),
    ("Client", "", "T", None, "boutique"),
    ("Client", "  \t ", "T", None, "boutique"),
    ("Client", "b.fr", "", None, "chemin"),
    ("Client", "b.fr", "T", ("t.zip", b"PK"), "chemin"),
])
def test_IB6_champs_invalides(s, tmp_path, client, boutique, chemin, zip_, champ):
    theme = copie("a3_fbq", tmp_path / "theme")
    chemin = str(theme) if chemin == "T" else chemin
    r = poster(s, client, boutique, chemin, zip_)
    assert r.status == 400
    assert f"« {champ} »" in r.lisible
    if champ == "chemin":
        assert "« zip »" in r.lisible  # le message nomme les deux champs de la source
    vide(s.donnees)


# ---------- IC : analyse d'un zip ----------

def test_IC1_zip_a_plat(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    octets = zip_dossier(theme)
    assert poster(s, "Client", "b.fr", zip_=("thème été.zip", octets)).status == 303
    dossier = un_rapport(s)
    assert {p.name for p in dossier.iterdir()} == {"analyse.json", "rapport.json", "theme.zip", "theme"}
    assert (dossier / "theme.zip").read_bytes() == octets
    assert (dossier / "theme" / "layout" / "theme.liquid").is_file()
    assert (dossier / "analyse.json").read_bytes() == cli_json(dossier / "theme")
    rapport = json.loads((dossier / "rapport.json").read_bytes())
    assert rapport["sources"][0]["theme"] == "thème été.zip"


def test_IC2_zip_avec_dossier_racine(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Client", "b.fr", zip_=("dawn-main.zip", zip_dossier(theme, "dawn-main"))).status == 303
    dossier = un_rapport(s)
    attendu = cli_json(dossier / "theme" / "dawn-main")
    assert (dossier / "analyse.json").read_bytes() == attendu
    assert json.loads(attendu)["trouvailles"][0]["fichier"] == "layout/theme.liquid"


def lien_symbolique():
    zi = zipfile.ZipInfo("lien")
    zi.create_system = 3
    zi.external_attr = 0o120777 << 16
    return zi


@pytest.mark.parametrize("entree", ["/abs.liquid", "../evil.liquid", "a/../../x.liquid", "C:/evil.liquid", "lien"])
def test_IC3_entree_dangereuse_refus_total(s, entree):
    theme = [("layout/theme.liquid", "<html></html>\n"), ("snippets/ok.liquid", "x\n")]  # valides, avant l'entrée piégée
    piege = (lien_symbolique(), "/etc/passwd") if entree == "lien" else (entree, "x")
    r = poster(s, "Client", "b.fr", zip_=("t.zip", faire_zip(theme + [piege])))
    assert r.status == 400
    assert entree in r.lisible
    vide(s.donnees)


def test_IC4_pas_un_zip(s):
    r = poster(s, "Client", "b.fr", zip_=("t.zip", b"ceci n'est pas un zip"))
    assert r.status == 400 and "zip" in r.lisible
    vide(s.donnees)


def test_IC4_trop_gros_une_fois_decompresse(s):
    r = poster(s, "Client", "b.fr", zip_=("gros.zip", zip_gros(201)))
    assert r.status == 400
    assert "200 Mo" in r.lisible
    vide(s.donnees)


def test_IC4_zip_qui_n_est_pas_un_theme(s):
    r = poster(s, "Client", "b.fr", zip_=("t.zip", faire_zip([("readme.txt", "x\n")])))
    assert r.status == 400
    assert "aucun fichier .liquid" in r.lisible
    vide(s.donnees)


def test_IC4_requete_trop_grosse_413(s):
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=60)
    try:
        c.putrequest("POST", f"/analyser?jeton={s.jeton}")
        c.putheader("Content-Type", "multipart/form-data; boundary=x")
        c.putheader("Content-Length", str(50 * MIO + 1))
        c.endheaders()  # aucun corps envoyé : le serveur doit refuser sans le lire
        r = c.getresponse()
        corps = r.read().decode("utf-8")
    finally:
        c.close()
    assert r.status == 413
    assert "50 Mo" in html.unescape(corps)
    vide(s.donnees)


def test_IC4_content_length_absent_411(s):
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=60)
    try:
        c.putrequest("POST", f"/analyser?jeton={s.jeton}")
        c.putheader("Content-Type", "multipart/form-data; boundary=x")
        c.endheaders()
        assert c.getresponse().status == 411
    finally:
        c.close()
    vide(s.donnees)


def test_IC_extraction_impossible_refus_propre(s):
    # « x » est un fichier, puis « x/y.liquid » exige un dossier « x » : l'extraction échoue (OSError)
    entrees = [("layout/theme.liquid", "<html></html>\n"), ("x", "fichier"), ("x/y.liquid", "y\n")]
    r = poster(s, "Client", "b.fr", zip_=("t.zip", faire_zip(entrees)))
    assert r.status == 400
    assert "extraction impossible" in r.lisible
    vide(s.donnees)  # ni rapport, ni dossier .en-cours-*


def test_IC_demarrage_purge_les_dossiers_en_cours(tmp_path):
    from shopify_consent.web.serveur import creer_serveur
    donnees = tmp_path / "donnees"
    ecrire(donnees / ".en-cours-abc", {"f.txt": "reste d'un arrêt brutal"})
    ecrire(donnees / ".autre", {"f.txt": "autre"})
    ecrire(donnees / "Client" / ".en-cours-imbrique", {"f.txt": "pas directement sous données"})
    ecrire_rapport(donnees, "Client", "2026-12-16_100000_b", analyse_type())
    creer_serveur(donnees, 0).server_close()
    assert not (donnees / ".en-cours-abc").exists()
    assert (donnees / ".autre" / "f.txt").is_file()
    assert (donnees / "Client" / ".en-cours-imbrique" / "f.txt").is_file()
    assert (donnees / "Client" / "2026-12-16_100000_b" / "analyse.json").is_file()


def test_IC5_determinisme_et_chemins_relatifs(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    octets = zip_dossier(theme)
    for _ in range(2):
        assert poster(s, "Client", "b.fr", zip_=("t.zip", octets)).status == 303
        s.horloge["t"] += timedelta(seconds=1)
    a, b = [(p / "analyse.json").read_bytes() for p in rapports(s.donnees)]
    assert a == b
    texte = a.decode("utf-8")
    for t in json.loads(a)["trouvailles"]:
        assert not t["fichier"].startswith(("/", "\\")) and ":" not in t["fichier"]
    assert str(s.donnees) not in texte and s.donnees.as_posix() not in texte and "theme/" not in texte.replace(
        "layout/theme.liquid", "")


# ---------- ID : stockage ----------

def test_ID1_rapport_json(s, tmp_path):
    from shopify_consent import __version__
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Boutique Été", "ete.myshopify.com", str(theme)).status == 303
    octets = (un_rapport(s) / "rapport.json").read_bytes()
    assert b"\r" not in octets
    d = json.loads(octets.decode("utf-8"))
    assert set(d) == {"format", "client", "boutique", "date", "sources"}
    assert d["format"] == "rapport-v1"
    assert d["client"] == "Boutique Été" and d["boutique"] == "ete.myshopify.com"
    assert d["date"] == "2026-12-16T10:00:00"
    assert len(d["sources"]) == 1
    src = d["sources"][0]
    assert set(src) == {"type", "version_outil", "theme", "code_sortie", "fichier"}
    assert (src["type"], src["version_outil"], src["code_sortie"], src["fichier"]) == ("statique", __version__, 1,
                                                                                         "analyse.json")
    assert Path(src["theme"]).is_absolute() and Path(src["theme"]).resolve() == theme.resolve()


def test_ID2_noms_de_dossiers(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Café / Dupont : SARL", "https://dupont.fr/", str(theme)).status == 303
    dossier = un_rapport(s)
    for nom in (dossier.parent.name, dossier.name):
        assert not set('<>:"/\\|?*') & set(nom)
        assert ".." not in nom and nom == nom.rstrip(" .")
    assert "Café" in dossier.parent.name and "Dupont" in dossier.parent.name
    assert "dupont.fr" in dossier.name
    d = json.loads((dossier / "rapport.json").read_bytes())
    assert d["client"] == "Café / Dupont : SARL" and d["boutique"] == "https://dupont.fr/"


def test_ID3_nom_vide_apres_nettoyage(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    r = poster(s, "???", "b.fr", str(theme))
    assert r.status == 400 and "« client »" in r.lisible
    r = poster(s, "Client", "***", str(theme))
    assert r.status == 400 and "« boutique »" in r.lisible
    vide(s.donnees)


def test_ID4_collision_meme_seconde(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Client", "b.fr", str(theme)).status == 303
    premier = un_rapport(s)
    avant = (premier / "analyse.json").read_bytes()
    assert poster(s, "Client", "b.fr", str(theme)).status == 303  # même horloge : même seconde
    noms = sorted(p.name for p in rapports(s.donnees))
    assert len(noms) == 2 and noms[1] == noms[0] + "-2"
    assert (premier / "analyse.json").read_bytes() == avant


@pytest.mark.parametrize("client", ["..\\..\\Windows", "../../etc"])
def test_ID5_reste_sous_le_dossier_de_donnees(s, tmp_path, client):
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, client, "b.fr", str(theme)).status == 303
    racine = s.donnees.resolve()
    analyses = list(s.donnees.rglob("analyse.json"))
    assert len(analyses) == 1
    assert analyses[0].resolve().is_relative_to(racine)
    assert {p.name for p in tmp_path.iterdir()} == {"donnees", "theme"}  # rien créé à côté


# ---------- IE : liste et affichage ----------

def test_IE1_liste_groupee_et_triee(s, tmp_path):
    ok = copie("a3_fbq", tmp_path / "t1")            # code 1, 1 trouvaille qui compte
    propre = copie("b3_shopify_only", tmp_path / "t2")  # code 0
    incomplet = copie("c5_unclosed_if", tmp_path / "t3")  # code 2
    for client, boutique, theme, secondes in (("Beta", "beta-ancien.fr", ok, 0), ("alpha", "alpha.fr", incomplet, 5),
                                              ("Beta", "beta-recent.fr", propre, 10)):
        s.horloge["t"] = DEBUT + timedelta(seconds=secondes)
        assert poster(s, client, boutique, str(theme)).status == 303
    g = groupes(get(s, "/").texte)
    assert [c for c, _ in g] == ["alpha", "Beta"]  # alphabétique, casse ignorée
    assert [l["boutique"] for l in g[1][1]] == ["beta-recent.fr", "beta-ancien.fr"]  # du plus récent au plus ancien
    alpha, recent, ancien = g[0][1][0], g[1][1][0], g[1][1][1]
    assert (alpha["code"], alpha["compte"]) == ("2", "0")
    assert (recent["code"], recent["compte"]) == ("0", "0")
    assert (ancien["code"], ancien["compte"]) == ("1", "1")
    assert all("2026-12-16" in l["date"] for _, ls in g for l in ls)


def theme_cmp_app(racine):
    app = {"type": f"shopify://apps/hulk-gdpr-cookie-consent-bar/blocks/app-embed/{UUID}", "disabled": False,
           "settings": {}}
    autre = {"type": f"shopify://apps/klaviyo-email/blocks/embed/{UUID}", "disabled": False, "settings": {}}
    bloc = {"type": f"shopify://apps/judge-me-reviews/blocks/preview_badge/{UUID}", "settings": {}}
    return ecrire(racine, {
        "layout/theme.liquid": "<!doctype html>\n<html>\n<head>\n<script>\n" + META_JS + "</script>\n"
                               + GTM_NOSCRIPT + "\n</head>\n<body>\n{{ content_for_layout }}\n</body>\n</html>\n",
        "config/settings_data.json": json.dumps({"current": {"blocks": {"b0": app, "b1": autre}}}, indent=2) + "\n",
        "templates/product.json": json.dumps({"sections": {"main": {"type": "main-product", "blocks": {"b": bloc}}},
                                              "order": ["main"]}, indent=2) + "\n"})


def theme_cookiebot_auto(racine):
    return ecrire(racine, {
        "layout/theme.liquid": "<!doctype html>\n<html>\n<head>\n"
                               '<script async src="https://www.googletagmanager.com/gtag/js?id=G-ABC123"></script>\n'
                               + UC_AUTO + "\n<script>\n" + META_JS + "</script>\n</head>\n<body>\n"
                               "{{ content_for_layout }}\n</body>\n</html>\n"})


@pytest.mark.parametrize("fabrique, libelle", [
    (theme_cmp_app, "conditionné par app CMP hulk-gdpr-cookie-consent-bar (à vérifier)"),
    (theme_cookiebot_auto, "conditionné par blocage auto Cookiebot (à vérifier)"),
])
def test_IE2_page_rapport_comme_la_cli(s, tmp_path, fabrique, libelle):
    theme = fabrique(tmp_path / "theme")
    assert poster(s, "Client", "b.fr", str(theme)).status == 303
    dossier = un_rapport(s)
    page = get(s, f"/rapport/{quote(dossier.parent.name)}/{quote(dossier.name)}").texte
    data = json.loads((dossier / "analyse.json").read_bytes())
    lignes_cli = cli(theme)[1].decode("utf-8").split("\n")
    trouvailles_cli = lignes_cli[:lignes_cli.index("")]
    lignes_page = [f"{c[0]}:{c[1]}  {c[2]}  {c[3]}  [{c[4]}]" for c in lignes_tableau(page)]
    assert lignes_page == trouvailles_cli  # même ordre et mêmes libellés que la sortie texte
    assert any(l.endswith(f"[{libelle}]") for l in lignes_page)
    assert [(c[0], int(c[1]), c[3]) for c in lignes_tableau(page)] == [
        (t["fichier"], t["ligne"], t["url_ou_signature"]) for t in data["trouvailles"]]  # ordre de analyse.json
    assert liste(page, "apps-actives") == data["apps_actives"]
    assert liste(page, "apps-blocs") == data["apps_blocs"]
    assert txt(re.search(r'<p class="resume">(.*?)</p>', page, re.S).group(1)) == [l for l in lignes_cli if l][-1]
    assert "Client" in txt(page) and "b.fr" in txt(page) and "2026-12-16" in txt(page)


def test_IE2_apps_listees(s, tmp_path):
    theme = theme_cmp_app(tmp_path / "theme")
    poster(s, "Client", "b.fr", str(theme))
    dossier = un_rapport(s)
    page = get(s, f"/rapport/{quote(dossier.parent.name)}/{quote(dossier.name)}").texte
    assert liste(page, "apps-actives") == ["hulk-gdpr-cookie-consent-bar", "klaviyo-email"]
    assert liste(page, "apps-blocs") == ["judge-me-reviews"]


def test_IE3_echappement(s, tmp_path):
    piege = '"><script>alert(1)</script>'
    t = {"fichier": "layout/theme.liquid", "ligne": 3, "url_ou_signature": "https://x.example/a.js?q=" + piege,
         "traceur": "tiers non identifié", "statut": "non_conditionne"}
    ecrire_rapport(s.donnees, "Evil", "2026-12-16_100000_x", analyse_type([t]), boutique="x.fr")
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "<b>Gras</b>", "<i>b</i>.fr", str(theme)).status == 303
    gras = next(p for p in rapports(s.donnees) if p.parent.name != "Evil")
    pages = [get(s, "/"), get(s, f"/rapport/Evil/2026-12-16_100000_x"),
             get(s, f"/rapport/{quote(gras.parent.name)}/{quote(gras.name)}")]
    for r in pages:
        assert r.status == 200
        assert "<script" not in r.texte.lower()
        assert "<b>" not in r.texte and "<i>" not in r.texte
    assert '&quot;&gt;&lt;script&gt;alert(1)&lt;/script&gt;' in pages[1].texte
    assert "&lt;b&gt;Gras&lt;/b&gt;" in pages[0].texte


def test_IE4_url_en_texte_jamais_en_lien(s, tmp_path):
    theme = copie("a1_gtag_src", tmp_path / "theme")
    poster(s, "Client", "b.fr", str(theme))
    dossier = un_rapport(s)
    url = json.loads((dossier / "analyse.json").read_bytes())["trouvailles"][0]["url_ou_signature"]
    assert url.startswith("http")
    for r in (get(s, "/"), get(s, f"/rapport/{quote(dossier.parent.name)}/{quote(dossier.name)}")):
        assert not re.search(r"""(?:href|src|action)\s*=\s*["'][^"']*googletagmanager""", r.texte, re.I)
        assert all(h.startswith("/") for h in re.findall(r"""href\s*=\s*["']([^"']*)["']""", r.texte, re.I))
    page = get(s, f"/rapport/{quote(dossier.parent.name)}/{quote(dossier.name)}").texte
    assert html.escape(url) in page or url in page


def test_IE5_rapports_abimes(s):
    d = s.donnees
    ok = analyse_type()
    ecrire_rapport(d, "Client", "2026-12-16_100000_sans-analyse", ok, boutique="a")
    (d / "Client" / "2026-12-16_100000_sans-analyse" / "analyse.json").unlink()
    ecrire_rapport(d, "Client", "2026-12-16_100001_analyse-invalide", ok, boutique="b")
    (d / "Client" / "2026-12-16_100001_analyse-invalide" / "analyse.json").write_bytes(b"{pas du json")
    ecrire_rapport(d, "Client", "2026-12-16_100002_rapport-invalide", ok, boutique="c")
    (d / "Client" / "2026-12-16_100002_rapport-invalide" / "rapport.json").write_bytes(b"[1, 2")
    ecrire_rapport(d, "Client", "2026-12-16_100003_rapport-liste", ok, rapport=[])
    ecrire_rapport(d, "Client", "2026-12-16_100004_sans-rapport", ok, boutique="e")
    (d / "Client" / "2026-12-16_100004_sans-rapport" / "rapport.json").unlink()
    ecrire_rapport(d, "Client", "2026-12-16_100005_bon", analyse_type(), boutique="bon")
    accueil = get(s, "/")
    assert accueil.status == 200
    ligne_ok = [l for g in groupes(accueil.texte) for l in g[1] if l.get("boutique") == "bon"]
    assert len(ligne_ok) == 1 and "illisible" not in ligne_ok[0]
    assert accueil.texte.count('<td class="illisible">') == 5
    messages = set(re.findall(r'<td class="illisible">(.*?)</td>', accueil.texte, re.S))
    messages = {txt(m) for m in messages}
    assert all(m.startswith("illisible : ") and len(m) > len("illisible : ") for m in messages)
    vus = set()
    for nom in sorted(p.name for p in (d / "Client").iterdir()):
        r = get(s, f"/rapport/Client/{quote(nom)}")
        assert r.status == 200
        m = re.search(r'class="illisible">(.*?)</', r.texte, re.S)
        if nom.endswith("bon"):
            assert m is None
        else:
            assert m and txt(m.group(1)) in messages
            vus.add(txt(m.group(1)))
    assert vus <= messages and len(vus) >= 4
    assert get(s, "/").status == 200  # le serveur a survécu


def test_IE6_chemin_de_rapport_hors_des_donnees(s, tmp_path):
    ecrire_rapport(tmp_path, "secret", "x", analyse_type())   # tmp/secret/x/ : un vrai rapport, hors des données
    shutil.copy(tmp_path / "secret" / "x" / "analyse.json", tmp_path / "secret" / "analyse.json")
    shutil.copy(tmp_path / "secret" / "x" / "rapport.json", tmp_path / "secret" / "rapport.json")
    ecrire_rapport(s.donnees, "Client", "2026-12-16_100000_b", analyse_type())
    assert get(s, "/rapport/Client/2026-12-16_100000_b").status == 200
    for chemin in ("/rapport/..%2F..%2Fsecret/x", "/rapport/%2e%2e/%2e%2e", "/rapport/../x", "/rapport/a",
                   "/rapport/%2e%2e/secret", "/rapport/..%5C..%5Csecret/x", "/rapport/%2e%2e%2fsecret/x",
                   "/rapport/Client/..", "/rapport/Client/%2e%2e", "/rapport//", "/rapport/Client/inconnu"):
        assert get(s, chemin).status == 404, chemin


# ---------- IF : README ----------

def section(readme, titre):
    m = re.search(rf"^## {re.escape(titre)}\n(.*?)(?=^## |\Z)", readme, re.S | re.M)
    assert m, f"section « {titre} » absente du README"
    return m.group(1)


def test_IF2_readme_interface_web_et_limites():
    readme = (ROOT / "README.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    web = section(readme, "Interface web")
    for mot in ("python -m shopify_consent.web", "--donnees", "diagnostics-rgpd", "jeton", "analyse.json",
                "rapport.json"):
        assert mot in web, mot
    limites = section(readme, "Limites connues")
    for mot in ("V2.8", "un seul utilisateur", "chiffr"):
        assert mot in limites, mot
