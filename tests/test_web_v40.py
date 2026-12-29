"""Critères V4a : un seul lancement (VA), affichage détaillé de la visite (VB), liste des rapports (IE-bis), réseau
réservé au scanner (D2), bibliothèque standard (VE1).

Aucun test n'ouvre Chromium ni le réseau : le scanner est remplacé par un petit programme (FAUX_SCANNER) qui note ses
arguments et écrit une visite de tests/fixtures/visites_v4/, produites par le vrai scanner (main 974a31e). La visite se
fait en arrière-plan : `fin` attend que la page « Diagnostic en cours » soit terminée, sans supposer de durée.
"""
import ast
import json
import re
import sys
import threading
import time

import pytest

from test_web_v27 import (DEBUT, FIXTURES, ROOT, Serveur, analyse_type, copie, ecrire_rapport, executer_web, get,
                          rapports, req, s, txt, vide)  # noqa: F401
from test_web_v28 import base, post_form, trouvaille

VISITES = FIXTURES / "visites_v4"
ADRESSE = "https://exemple.fr/"
RAISONS = {"protegee", "injoignable", "anti_robot", "delai", "region_hors_pays", "incomplete"}

FAUX_SCANNER = r'''
import argparse, json, os, sys, time
from pathlib import Path
ici = Path(__file__).resolve().parent
ordre = json.loads((ici / "ordre.json").read_text(encoding="utf-8"))
with open(ici / "appels.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "mdp": os.environ.get("SCANNER_MOT_DE_PASSE")}) + "\n")
ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--json", action="store_true")
ap.add_argument("--boutique-protegee", action="store_true")
for o in ("--pays", "--rapport", "--client", "--boutique"):
    ap.add_argument(o)
a = ap.parse_args()
fin = time.monotonic() + 30
while ordre.get("attendre") and not (ici / "feu-vert").exists() and time.monotonic() < fin:
    time.sleep(0.02)
sys.stderr.buffer.write(ordre.get("stderr", "").encode("utf-8"))
if ordre.get("scan"):
    scan = json.loads(Path(ordre["scan"]).read_text(encoding="utf-8"))
    scan.update(ordre.get("modifs", {}))
    octets = (json.dumps(scan, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if scan["code_sortie"] != 2:
        d = Path(a.rapport)
        d.mkdir(parents=True, exist_ok=True)
        source = {"type": "dynamique", "version_outil": "0.1.0", "url": a.url, "pays": a.pays,
                  "code_sortie": scan["code_sortie"], "fichier": "scan.json"}
        r = {"format": "rapport-v1", "client": a.client, "boutique": a.boutique, "date": scan["date"], "sources": []}
        if (d / "rapport.json").exists():
            r = json.loads((d / "rapport.json").read_text(encoding="utf-8"))
            assert (r["client"], r["boutique"]) == (a.client, a.boutique)
        r["sources"].append(source)
        (d / "scan.json").write_bytes(octets)
        (d / "rapport.json").write_bytes((json.dumps(r, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    if a.json:
        sys.stdout.buffer.write(octets)
    sys.exit(scan["code_sortie"])
sys.exit(ordre.get("code", 0))
'''


# ---------- outils ----------

class Faux:
    """Le faux scanner : `ordonner` fixe ce qu'il fera, `appels` ce qu'il a reçu."""

    def __init__(self, dossier):
        self.dossier = dossier
        dossier.mkdir()
        self.programme = dossier / "faux_scanner.py"
        self.programme.write_text(FAUX_SCANNER, encoding="utf-8")
        self.commande = [sys.executable, str(self.programme)]
        self.ordonner("complete.json")

    def ordonner(self, scan=None, **ordre):
        if scan:
            ordre["scan"] = str(VISITES / scan)
        (self.dossier / "ordre.json").write_text(json.dumps(ordre), encoding="utf-8")

    def feu_vert(self):
        (self.dossier / "feu-vert").write_text("", encoding="utf-8")

    @property
    def appels(self):
        f = self.dossier / "appels.jsonl"
        return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


@pytest.fixture
def faux(tmp_path):
    f = Faux(tmp_path / "faux")
    yield f
    f.feu_vert()


def demarrer(tmp_path, commande):
    from shopify_consent.web.serveur import creer_serveur
    donnees = tmp_path / "donnees"
    horloge = {"t": DEBUT}
    srv = creer_serveur(donnees, 0, maintenant=lambda: horloge["t"], scanner=commande)
    fil = threading.Thread(target=srv.serve_forever, daemon=True)
    fil.start()
    return Serveur(srv, donnees, horloge), fil


@pytest.fixture
def v(tmp_path, faux):
    serveur, fil = demarrer(tmp_path, faux.commande)
    yield serveur
    faux.feu_vert()
    serveur.srv.shutdown()
    serveur.srv.server_close()
    fil.join(10)


def multipart(champs, fichiers):
    b = "----frontiereV4"
    m = [f'--{b}\r\nContent-Disposition: form-data; name="{c}"\r\n\r\n{val}\r\n'.encode("utf-8")
         for c, val in champs.items()]
    for nom, (fichier, octets) in fichiers.items():
        m.append(f'--{b}\r\nContent-Disposition: form-data; name="{nom}"; filename="{fichier}"\r\n'
                 "Content-Type: application/octet-stream\r\n\r\n".encode("utf-8") + octets + b"\r\n")
    return b"".join(m) + f"--{b}--\r\n".encode(), {"Content-Type": f"multipart/form-data; boundary={b}"}


def diagnostic(s, chemin="", adresse="", visite=None, client="Client", boutique="exemple.fr", jeton=None, **champs):
    corps, entetes = multipart({"client": client, "boutique": boutique, "chemin": str(chemin), "adresse": adresse,
                                **champs}, {"visite": ("direct.json", visite)} if visite is not None else {})
    return req(s, "POST", f"/analyser?jeton={s.jeton if jeton is None else jeton}", corps, entetes)


def importer(s, dossier, octets, jeton=None, **champs):
    corps, entetes = multipart(champs, {"visite": ("direct.json", octets)})
    return req(s, "POST", f"{base(dossier)}/importer?jeton={s.jeton if jeton is None else jeton}", corps, entetes)


def fin(s):
    """Réponse de /diagnostic une fois la visite terminée."""
    limite = time.monotonic() + 40
    while time.monotonic() < limite:
        r = get(s, "/diagnostic")
        if r.status != 200 or "Diagnostic en cours" not in r.lisible:
            return r
        time.sleep(0.02)
    raise AssertionError("la visite ne se termine pas")


def theme_fbq(tmp_path):
    return copie("a3_fbq", tmp_path / "theme")


def scan(nom="complete.json"):
    return json.loads((VISITES / nom).read_bytes())


def octets(d):
    return (json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def rapport_json(d):
    return json.loads((d / "rapport.json").read_bytes())


def types(d):
    return {x["type"] for x in rapport_json(d)["sources"]}


def echec_garde(d):
    return json.loads((d / "visite-impossible.json").read_bytes())


def fusionne(s, trouvailles=(), visite=None, nom="fusionne"):
    """Un rapport à deux sources écrit directement dans le dossier de données."""
    d = ecrire_rapport(s.donnees, "Client", f"2026-12-16_100000_{nom}", analyse_type(trouvailles), boutique="exemple.fr")
    r = rapport_json(d)
    visite = scan() if visite is None else visite
    r["sources"].append({"type": "dynamique", "version_outil": "0.1.0", "url": ADRESSE, "pays": "FR", "code_sortie": 1,
                         "fichier": "scan.json"})
    (d / "rapport.json").write_bytes(octets(r))
    (d / "scan.json").write_bytes(octets(visite))
    return d


def bloc(s, d):
    r = get(s, base(d))
    assert r.status == 200
    m = re.search(r'<section class="visite-boutique">.*?</section>', r.texte, re.S)
    assert m, "bloc « Visite de la boutique » absent"
    return m.group(0)


def tableau(html_, classe):
    """Lignes (cellules en texte) d'un tableau du bloc ; [] s'il est absent."""
    m = re.search(rf'<table class="{classe}">.*?<tbody>(.*?)</tbody>', html_, re.S)
    lignes = re.findall(r"<tr>(.*?)</tr>", m.group(1), re.S) if m else []
    return [[txt(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", l, re.S)] for l in lignes]


def ligne_de(lignes, nom):
    trouvees = [l for l in lignes if nom in l[0]]
    assert len(trouvees) == 1, (nom, lignes)
    return trouvees[0]


# ---------- VA : lancement unique ----------

def test_VA1_formulaire(v):
    page = get(v, "/nouveau")
    assert "Nouveau diagnostic" in page.lisible
    for nom in ("client", "boutique", "adresse", "chemin", "zip", "visite"):
        assert f'name="{nom}"' in page.texte
    assert "mot de passe" not in page.lisible.lower() and 'type="password"' not in page.texte  # VA7


def test_VA1_theme_et_adresse_un_rapport_deux_sources(v, faux, tmp_path):
    r = diagnostic(v, theme_fbq(tmp_path), ADRESSE)
    assert r.status == 303 and r.headers["Location"].startswith("/diagnostic")
    r = fin(v)
    d, = rapports(v.donnees)
    assert r.status == 303 and r.headers["Location"].startswith(base(d))
    assert types(d) == {"statique", "dynamique"}
    assert (d / "analyse.json").is_file() and (d / "scan.json").is_file()
    appel, = faux.appels
    argv = " ".join(appel["argv"])
    assert ADRESSE in appel["argv"] and str(d) in argv and re.search(r"--pays[ =]FR\b", argv)
    assert get(v, base(d)).status == 200


def test_VA2_prospect_sans_theme(v):
    assert diagnostic(v, adresse=ADRESSE).status == 303
    r = fin(v)
    d, = rapports(v.donnees)
    assert r.status == 303 and r.headers["Location"].startswith(base(d))
    assert types(d) == {"dynamique"} and not (d / "analyse.json").exists()
    assert d.parent.name == "Client" and d.name == "2026-12-16_100000_exemple.fr"
    assert (rapport_json(d)["client"], rapport_json(d)["boutique"]) == ("Client", "exemple.fr")
    assert [p.name for p in v.donnees.iterdir()] == ["Client"]  # aucun dossier de travail oublié


def test_VA3_page_en_cours_puis_une_seule_visite(v, faux, tmp_path):
    faux.ordonner("complete.json", attendre=True)
    theme = theme_fbq(tmp_path)
    assert diagnostic(v, theme, ADRESSE).status == 303
    page = get(v, "/diagnostic")
    assert page.status == 200 and "Diagnostic en cours" in page.lisible and "exemple.fr" in page.lisible
    assert re.search(r'<meta http-equiv="refresh" content="\d+">', page.texte) and "<script" not in page.texte.lower()
    assert len(rapports(v.donnees)) == 1  # le thème est déjà rangé
    d, = rapports(v.donnees)
    for refus in (diagnostic(v, theme, ADRESSE, client="Autre"), diagnostic(v, adresse=ADRESSE, client="Autre"),
                  post_form(v, d, "visiter", adresse=ADRESSE), importer(v, d, octets(scan()))):
        assert refus.status == 409 and "déjà en cours" in refus.lisible
    assert rapports(v.donnees) == [d]  # un lancement refusé ne laisse rien
    assert diagnostic(v, theme, client="Theme seul").status == 303  # sans visite : toujours possible
    faux.feu_vert()
    assert fin(v).status == 303
    assert len(faux.appels) == 1
    assert diagnostic(v, adresse=ADRESSE, client="Autre").status == 303  # la place est libre
    assert fin(v).status == 303


@pytest.mark.parametrize("avec_theme", [True, False])
def test_VA4_scanner_absent(tmp_path, avec_theme):
    s, fil = demarrer(tmp_path, [str(tmp_path / "nexiste-pas")])
    try:
        assert diagnostic(s, theme_fbq(tmp_path) if avec_theme else "", ADRESSE).status == 303
        r = fin(s)
        assert r.status == 200 and "scanner-boutique introuvable : installez-le (voir README)" in r.lisible
        if avec_theme:
            d, = rapports(s.donnees)
            assert types(d) == {"statique"} and not (d / "visite-impossible.json").exists()
            assert base(d) in r.texte and get(s, base(d)).status == 200
        else:
            vide(s.donnees)
        assert get(s, "/").status == 200
    finally:
        s.srv.shutdown()
        s.srv.server_close()
        fil.join(10)


def test_VA5_code_2_message_echappe_et_theme_garde(v, faux, tmp_path):
    message = "visite incomplète : <script>alert(1)</script>"
    faux.ordonner("protegee.json", modifs={"erreurs": [message]}, stderr=f"erreur : {message}\n")
    assert diagnostic(v, theme_fbq(tmp_path), ADRESSE).status == 303
    assert fin(v).status == 303
    d, = rapports(v.donnees)
    assert types(d) == {"statique"} and not (d / "scan.json").exists()
    page = get(v, base(d))
    assert message in page.lisible and "<script" not in page.texte.lower()
    assert f"{base(d)}/visite" in page.texte  # de quoi relancer
    assert 'class="trouvailles"' in page.texte  # le thème est toujours là


@pytest.mark.parametrize("adresse", ["pas une adresse", "ftp://exemple.fr/", "https://", "https://a b.fr/",
                                     "https://moi:secret@exemple.fr/", "javascript:alert(1)", "https://[::1"])
def test_VA5_adresse_invalide_refusee_avant_tout(v, faux, tmp_path, adresse):
    r = diagnostic(v, theme_fbq(tmp_path), adresse)
    assert r.status == 400 and "« adresse »" in r.lisible
    vide(v.donnees)
    assert faux.appels == []


def test_VA5_rien_a_faire(v, faux):
    r = diagnostic(v)
    assert r.status == 400 and "« adresse »" in r.lisible and "« chemin »" in r.lisible
    vide(v.donnees)
    assert faux.appels == []


def test_VA5_adresse_vide_avec_theme_analyse_seule(v, faux, tmp_path):
    r = diagnostic(v, theme_fbq(tmp_path))
    d, = rapports(v.donnees)
    assert r.status == 303 and r.headers["Location"].startswith(base(d))
    assert faux.appels == [] and types(d) == {"statique"}


@pytest.mark.parametrize("client, boutique, champ", [("", "exemple.fr", "client"), ("Client", " ", "boutique"),
                                                     ("fiches", "exemple.fr", "client")])
def test_VA5_prospect_champs_obligatoires(v, faux, client, boutique, champ):
    r = diagnostic(v, adresse=ADRESSE, client=client, boutique=boutique)
    assert r.status == 400 and f"« {champ} »" in r.lisible
    vide(v.donnees)
    assert faux.appels == []
    assert diagnostic(v, adresse=ADRESSE).status == 303  # un refus ne garde pas la place
    fin(v)


def test_VA5_theme_refuse_aucune_visite(v, faux, tmp_path):
    assert diagnostic(v, tmp_path / "nexiste_pas", ADRESSE).status == 400
    vide(v.donnees)
    assert faux.appels == []


@pytest.mark.parametrize("ordre", [{"code": 1, "stderr": "Traceback\nValueError: panne\n"}, {"code": 0},
                                   {"code": 2, "stderr": "erreur : dossier inutilisable\n"}])
def test_VA5_panne_du_scanner_n_est_pas_un_echec_de_la_boutique(v, faux, tmp_path, ordre):
    faux.ordonner(**ordre)
    assert diagnostic(v, theme_fbq(tmp_path), ADRESSE).status == 303
    r = fin(v)
    assert r.status == 200 and "scanner" in r.lisible
    if ordre.get("stderr"):
        assert ordre["stderr"].splitlines()[-1].removeprefix("erreur : ") in r.lisible
    d, = rapports(v.donnees)
    assert types(d) == {"statique"} and not (d / "visite-impossible.json").exists()


def test_VA6_option_scanner(tmp_path):
    aide = executer_web(["--help"])
    assert aide.returncode == 0 and "--scanner" in aide.stdout and "scanner-boutique" in aide.stdout


def test_VA6_commande_donnee_en_texte(tmp_path, faux):
    s, fil = demarrer(tmp_path, f'"{sys.executable}" "{faux.programme}"')
    try:
        assert diagnostic(s, adresse=ADRESSE).status == 303
        assert fin(s).status == 303 and len(faux.appels) == 1
    finally:
        s.srv.shutdown()
        s.srv.server_close()
        fil.join(10)


@pytest.mark.parametrize("hote, attendu", [("exemple.fr", True), ("autre.fr", False), (None, False)])
def test_VA7_mot_de_passe_seulement_pour_sa_boutique(v, faux, monkeypatch, hote, attendu):
    monkeypatch.setenv("SCANNER_MOT_DE_PASSE", "secret-de-test")
    if hote:
        monkeypatch.setenv("SCANNER_BOUTIQUE_DEV", hote)
    else:
        monkeypatch.delenv("SCANNER_BOUTIQUE_DEV", raising=False)
    assert diagnostic(v, adresse=ADRESSE).status == 303
    fin(v)
    appel, = faux.appels
    assert ("--boutique-protegee" in appel["argv"]) is attendu
    assert appel["mdp"] == ("secret-de-test" if attendu else None)
    assert "secret-de-test" not in " ".join(appel["argv"])


def test_VA_jeton_obligatoire(v, faux, tmp_path):
    d = fusionne(v)
    avant = {p.name: p.read_bytes() for p in d.iterdir()}
    assert diagnostic(v, adresse=ADRESSE, jeton="faux").status == 403
    assert post_form(v, d, "visiter", jeton=None, adresse=ADRESSE).status == 403
    assert importer(v, d, octets(scan()), jeton="faux").status == 403
    assert faux.appels == [] and {p.name: p.read_bytes() for p in d.iterdir()} == avant


# ---------- VA8 : importer une visite ----------

def rapport_theme(s, boutique="exemple.fr"):
    return ecrire_rapport(s.donnees, "Client", "2026-12-16_100000_b", analyse_type(), boutique=boutique, code=0)


def test_VA8_import_dans_un_rapport_de_theme(v):
    d = rapport_theme(v)
    analyse = (d / "analyse.json").read_bytes()
    lien = f"{base(d)}/visite"
    assert lien in get(v, base(d)).texte
    page = get(v, lien)
    assert page.status == 200 and "Importer une visite" in page.lisible and 'name="visite"' in page.texte
    assert "mot de passe" not in page.lisible.lower()
    contenu = octets(scan())
    r = importer(v, d, contenu)
    assert r.status == 303 and r.headers["Location"].startswith(base(d))
    assert (d / "analyse.json").read_bytes() == analyse and (d / "scan.json").read_bytes() == contenu
    source = next(x for x in rapport_json(d)["sources"] if x["type"] == "dynamique")
    assert (source["url"], source["pays"], source["code_sortie"], source["fichier"]) == (ADRESSE, "FR", 1, "scan.json")
    assert "Page par page" in txt(bloc(v, d))


def test_VA8_nouveau_diagnostic_avec_visite_importee(v, faux, tmp_path):
    assert diagnostic(v, visite=octets(scan())).status == 303  # prospect : la visite seule
    d, = rapports(v.donnees)
    assert types(d) == {"dynamique"} and (d / "scan.json").read_bytes() == octets(scan())
    assert diagnostic(v, theme_fbq(tmp_path), visite=octets(scan()), client="Deux").status == 303
    assert types(next((v.donnees / "Deux").iterdir())) == {"statique", "dynamique"}
    assert faux.appels == []


def test_VA8_lancer_ou_importer_pas_les_deux(v, faux):
    r = diagnostic(v, adresse=ADRESSE, visite=octets(scan()))
    assert r.status == 400 and "« adresse »" in r.lisible and "« visite »" in r.lisible
    vide(v.donnees)
    assert faux.appels == []


def sans(cle):
    d = scan()
    del d[cle]
    return octets(d)


@pytest.mark.parametrize("contenu, attendu", [
    (b"", "visite"), (b"{pas du json", "JSON"), (b"[]", "objet"), (b"\xff\xfe", "JSON"), (b"[" * 100000, "JSON"),
    (sans("phases"), "phases"), (sans("pages_visitees"), "pages_visitees"), (sans("url"), "url"),
    (sans("bandeau"), "bandeau"), (sans("code_sortie"), "code_sortie")])
def test_VA8_fichier_qui_n_est_pas_un_scan(v, contenu, attendu):
    d = rapport_theme(v)
    avant = {p.name: p.read_bytes() for p in d.iterdir()}
    r = importer(v, d, contenu)
    assert r.status == 400 and attendu in r.lisible
    assert {p.name: p.read_bytes() for p in d.iterdir()} == avant
    assert diagnostic(v, visite=contenu, client="Neuf").status == 400
    assert not (v.donnees / "Neuf").exists()


def test_VA8_deja_une_visite(v):
    d = fusionne(v)
    avant = {p.name: p.read_bytes() for p in d.iterdir()}
    for r in (importer(v, d, octets(scan())), post_form(v, d, "visiter", adresse=ADRESSE)):
        assert r.status == 409 and "contient déjà une visite" in r.lisible
    assert {p.name: p.read_bytes() for p in d.iterdir()} == avant
    page = get(v, base(d) + "/visite")
    assert page.status == 200 and "contient déjà une visite" in page.lisible and "<form" not in page.texte


@pytest.mark.parametrize("boutique, accepte", [
    ("exemple.fr", True), ("https://www.exemple.fr/", True), ("Exemple", True), ("autre.fr", False),
    ("exemple.fr.autre.com", False), ("Autre boutique", False)])
def test_VA8_autre_boutique(v, boutique, accepte):
    d = rapport_theme(v, boutique)
    r = importer(v, d, octets(scan()))
    if accepte:
        assert r.status == 303
        return
    assert r.status == 400 and "exemple.fr" in r.lisible and boutique in r.lisible and "même boutique" in r.lisible
    assert types(d) == {"statique"} and not (d / "scan.json").exists()
    assert importer(v, d, octets(scan()), confirmer="oui").status == 303  # domaine propre et .myshopify.com


# ---------- VA9, VA10 : visite impossible ----------

def test_VA9_region(v, faux, tmp_path):
    faux.ordonner("region.json")
    assert diagnostic(v, theme_fbq(tmp_path), ADRESSE).status == 303
    fin(v)
    d, = rapports(v.donnees)
    assert types(d) == {"statique"} and echec_garde(d)["raison"] == "region_hors_pays"
    assert ("La boutique vous voit depuis MQ, pas depuis la France : lancez la visite depuis le serveur en France, "
            "puis importez-la.") in get(v, base(d)).lisible


@pytest.mark.parametrize("message, raison", [
    ("boutique protégée", "protegee"), ("mot de passe refusé par la boutique", "protegee"),
    ("boutique injoignable", "injoignable"), ("boutique injoignable (HTTP 503)", "injoignable"),
    ("accès refusé par la boutique", "anti_robot"), ("délai dépassé", "delai"),
    ("région mesurée MQ, pays déclaré FR", "region_hors_pays"),
    ("visite incomplète : fiche produit : délai dépassé", "incomplete"),
    ("le clic sur le refus a échoué", "incomplete")])
def test_VA10_raison_gardee(v, faux, tmp_path, message, raison):
    assert raison in RAISONS
    faux.ordonner("protegee.json", modifs={"erreurs": [message]})
    assert diagnostic(v, theme_fbq(tmp_path), ADRESSE).status == 303
    fin(v)
    d, = rapports(v.donnees)
    assert echec_garde(d) == {"adresse": ADRESSE, "pays": "FR", "date": "2026-12-29T19:51:28", "raison": raison,
                              "message": message}
    assert types(d) == {"statique"}  # le contrat rapport-v1 est inchangé
    page = get(v, base(d))
    assert page.status == 200 and "Visite impossible" in page.lisible and message in page.lisible


@pytest.mark.parametrize("message", ["Chromium absent (python -m playwright install chromium)",
                                     "Playwright absent (pip install playwright)", "navigateur indisponible : x"])
def test_VA10_panne_du_poste_jamais_attribuee_a_la_boutique(v, faux, tmp_path, message):
    faux.ordonner("protegee.json", modifs={"erreurs": [message]})
    assert diagnostic(v, theme_fbq(tmp_path), ADRESSE).status == 303
    r = fin(v)
    assert r.status == 200 and message in r.lisible
    d, = rapports(v.donnees)
    assert not (d / "visite-impossible.json").exists()


def test_VA10_prospect_aucun_rapport(v, faux):
    faux.ordonner("protegee.json")
    assert diagnostic(v, adresse=ADRESSE).status == 303
    r = fin(v)
    assert r.status == 200 and "boutique protégée" in r.lisible and "Visite impossible" in r.lisible
    assert "/client" not in r.texte and "exporter" not in r.texte
    vide(v.donnees)


@pytest.mark.parametrize("voie", ["lancer", "importer"])
def test_VA10_visite_reussie_supprime_l_echec(v, faux, tmp_path, voie):
    faux.ordonner("protegee.json")
    assert diagnostic(v, theme_fbq(tmp_path), ADRESSE).status == 303
    fin(v)
    d, = rapports(v.donnees)
    assert (d / "visite-impossible.json").is_file()
    if voie == "lancer":
        assert f'value="{ADRESSE}"' in get(v, base(d) + "/visite").texte  # l'adresse n'est pas à ressaisir
        faux.ordonner("complete.json")
        assert post_form(v, d, "visiter", adresse=ADRESSE).status == 303
        fin(v)
    else:
        assert importer(v, d, octets(scan())).status == 303
    assert types(d) == {"statique", "dynamique"} and not (d / "visite-impossible.json").exists()
    assert "Visite impossible" not in get(v, base(d)).lisible


def test_VA10_import_d_une_visite_echouee(v):
    d = rapport_theme(v)
    assert importer(v, d, (VISITES / "region.json").read_bytes()).status == 303
    assert echec_garde(d)["raison"] == "region_hors_pays" and types(d) == {"statique"}
    assert not (d / "scan.json").exists()
    r = diagnostic(v, visite=(VISITES / "protegee.json").read_bytes(), client="Neuf")
    assert r.status == 400 and "boutique protégée" in r.lisible and not (v.donnees / "Neuf").exists()


@pytest.mark.parametrize("contenu", [b"{", b"[]", b'{"raison": "autre"}', b"\xff"])
def test_VA10_fichier_abime_sans_erreur_500(v, contenu):
    d = rapport_theme(v)
    (d / "visite-impossible.json").write_bytes(contenu)
    page = get(v, base(d))
    assert page.status == 200 and "visite-impossible.json illisible" in page.lisible
    assert get(v, base(d) + "/visite").status == 200


# ---------- VB : affichage ----------

def test_VB1_detail_de_la_visite(s):
    b = bloc(s, fusionne(s))
    texte = txt(b)
    for attendu in ("Pays déclaré : FR", "Région mesurée : FRIDF", "OneTrust", "Refus au premier niveau : oui",
                    "Bandeau demandé par Shopify : oui", "Page par page", "Cookies"):
        assert attendu in texte, attendu
    assert [l[0] for l in tableau(b, "pages")] == ["Accueil", "Collection", "Fiche produit", "Panier"]
    assert all("visitée" in l[1] or "visité" in l[1] for l in tableau(b, "pages"))
    avant = tableau(b, "avant")
    assert len(avant) == 4  # Meta, Klaviyo, Microsoft, Google : ni le service inconnu, ni le bandeau, ni jQuery
    assert "Les 4 pages" in ligne_de(avant, "Pixel Meta")[1]
    assert ligne_de(avant, "Klaviyo")[1] == "Fiche produit"
    apres = tableau(b, "apres")
    assert "Revient" in ligne_de(apres, "Pixel Meta")[1] and "_fbp" in ligne_de(apres, "Pixel Meta")[1]
    assert "Encore contacté, sans cookie" in ligne_de(apres, "Microsoft Advertising")[1]
    assert not [l for l in apres if "Klaviyo" in l[0]]
    inconnus = tableau(b, "a-identifier")
    assert len(inconnus) == 1 and "cdn.tiers-inconnu.example" in inconnus[0][0]
    noms = {l[0] for l in tableau(b, "cookies")}
    assert {"_fbp", "perso", "_shopify_essential", "localization"} <= noms


def test_VB1_constats_en_phrases_pages_et_phase_non_faite(s):
    b = bloc(s, fusionne(s, visite=scan("sans_refus.json")))
    texte = txt(b)
    for attendu in ("Pandectes", "Refus au premier niveau : non", "Région mesurée : non mesurée",
                    "Aucune collection trouvée", "Panier non visité : accès refusé par la boutique",
                    "Le bandeau ne permet pas de refuser dès le premier écran", "Non testé"):
        assert attendu in texte, attendu
    pages = {l[0]: l[1] for l in tableau(b, "pages")}
    assert "visitée" in pages["Accueil"] and "accès refusé" in pages["Panier"] and "aucune" in pages["Collection"].lower()
    assert tableau(b, "apres") == []


def test_VB1_aucun_bandeau(s):
    d = scan()
    d["bandeau"].update(detecte=False, type=None, refus_premier_niveau=None, page=None, demande_par_shopify=None)
    d["constats"] = [{"code": "aucun_bandeau_pays", "texte": "aucun bandeau pour ce pays"}]
    texte = txt(bloc(s, fusionne(s, visite=d)))
    assert "Aucun bandeau affiché" in texte and "Bandeau demandé par Shopify : non mesuré" in texte


def noms_du_scanner():
    return json.loads((VISITES / "noms_scanner.json").read_bytes())


def test_VB2_chaque_nom_du_scanner_a_une_entree_client():
    from shopify_consent.web import catalogue, visite
    noms = noms_du_scanner()
    for nom in noms["traceurs"] + noms["cmp"] + noms["bibliotheques"]:
        assert nom in visite.NOMS_SCANNER, nom
        entree = visite.entree_client(nom)
        assert entree.categorie in catalogue.CATEGORIES and entree.description.strip(), nom
        assert entree.nom.strip() or nom == "tiers non identifié", nom
    for nom in noms["cmp"]:
        assert visite.entree_client(nom).categorie == "bandeau", nom
    for nom in noms["bibliotheques"]:
        assert visite.entree_client(nom).categorie == "technique", nom
    for scanner, analyseur in (("Google Analytics", "GA4"), ("TikTok Pixel", "TikTok"), ("Microsoft Ads", "Microsoft UET"),
                               ("Microsoft Clarity", "Clarity")):
        assert visite.nom_analyseur(scanner, set()) == analyseur


GA4 = trouvaille("GA4", "https://www.googletagmanager.com/gtag/js?id=G-ABC", fichier="layout/theme.liquid", ligne=12)
GTM = trouvaille("GTM", "https://www.googletagmanager.com/gtm.js?id=GTM-ABC", fichier="snippets/gtm.liquid", ligne=3)


def test_VB4_ga4_du_theme_et_balise_de_la_visite_une_ligne(s):
    avant = tableau(bloc(s, fusionne(s, [GA4])), "avant")
    google = ligne_de(avant, "Google")
    assert "Google Analytics 4" in google[0]
    assert "www.googletagmanager.com" in " ".join(google) and "layout/theme.liquid:12" in " ".join(google)


def test_VB5_gtm_et_ga4_du_theme_deux_lignes(s):
    avant = tableau(bloc(s, fusionne(s, [GA4, GTM])), "avant")
    ga4, gtm = ligne_de(avant, "Google Analytics 4"), ligne_de(avant, "Google Tag Manager")
    assert "layout/theme.liquid:12" in " ".join(ga4) and "snippets/gtm.liquid:3" in " ".join(gtm)
    assert not [l for l in avant if "non identifiée" in l[0]]


def test_VB5_visite_seule_balise_non_identifiee(s):
    d = fusionne(s)
    r = rapport_json(d)
    r["sources"] = [x for x in r["sources"] if x["type"] == "dynamique"]
    (d / "rapport.json").write_bytes(octets(r))
    avant = tableau(bloc(s, d), "avant")
    assert "Google (balise non identifiée)" in ligne_de(avant, "Google")[0]


PIEGE = "<script>alert(1)</script>"


def test_VB3_valeurs_echappees(s):
    d = scan()
    d["region_mesuree"] = d["bandeau"]["type"] = PIEGE
    d["constats"] = [{"code": PIEGE, "texte": PIEGE}]
    d["pages_visitees"][3].update(statut="echec", raison=PIEGE, adresse=PIEGE)
    for t in d["phases"]["avant_consentement"]["trouvailles"]:
        t["traceur"] = PIEGE if t["traceur"] == "Klaviyo" else t["traceur"]
        for cle in ("hote", "url", "nom", "domaine"):
            if cle in t:
                t[cle] = PIEGE + t[cle]
    d["phases"]["avant_consentement"]["cookies_autres"] = [{"nom": PIEGE, "domaine": PIEGE}]
    d["phases"]["apres_refus"] = {"statut": "impossible", "raison": PIEGE, "trouvailles": [], "hotes_contactes": []}
    b = bloc(s, fusionne(s, visite=d))
    assert "<script" not in b.lower() and "&lt;script&gt;" in b


def modifie(chemin, valeur):
    d = scan()
    o = d
    for c in chemin[:-1]:
        o = o[c]
    if valeur is KeyError:
        del o[chemin[-1]]
    else:
        o[chemin[-1]] = valeur
    return d


AVANT = ("phases", "avant_consentement")


@pytest.mark.parametrize("chemin, valeur, cle", [
    (("pages_visitees",), KeyError, "pages_visitees"), (("pages_visitees",), [3], "pages_visitees"),
    (("pages_visitees", 0, "role"), "autre", "role"), (("pages_visitees", 0, "statut"), None, "statut"),
    (("bandeau",), [], "bandeau"), (("bandeau", "detecte"), "oui", "detecte"), (("bandeau", "type"), 5, "type"),
    (("constats",), {}, "constats"), (("constats",), ["x"], "constats"), (("phases",), None, "phases"),
    (("phases", "apres_refus"), KeyError, "apres_refus"), (AVANT + ("statut",), 5, "statut"),
    (AVANT + ("trouvailles",), "x", "trouvailles"), (AVANT + ("trouvailles", 0, "pages"), KeyError, "pages"),
    (AVANT + ("trouvailles", 0, "pages"), [["accueil"]], "pages"), (AVANT + ("trouvailles", 0, "traceur"), {}, "traceur"),
    (AVANT + ("trouvailles", 0, "categorie"), "x", "categorie"), (AVANT + ("trouvailles", 0, "type"), [], "type"),
    (AVANT + ("trouvailles", 0, "nom"), KeyError, "nom"), (AVANT + ("trouvailles", 1, "hote"), None, "hote"),
    (AVANT + ("hotes_contactes",), [1], "hotes_contactes"), (AVANT + ("cookies_shopify",), [{}], "cookies_shopify"),
    (("region_mesuree",), None, "region_mesuree")])
def test_VB3_forme_inattendue(s, chemin, valeur, cle):
    d = fusionne(s, visite=modifie(chemin, valeur))
    texte = txt(bloc(s, d))
    assert "visite illisible : " in texte and cle in texte.split("visite illisible : ", 1)[1]
    assert get(s, "/").status == 200


# ---------- IE-bis : liste des rapports ----------

def test_IEbis_dossier_qui_n_est_pas_un_client(s):
    for nom in ("pilotage/sous", "seance-france/2026-12-29", "vide"):
        (s.donnees / nom).mkdir(parents=True)
    (s.donnees / "pilotage" / "sous" / "note.md").write_text("x", encoding="utf-8")
    ecrire_rapport(s.donnees, "Bon", "2026-12-16_100000_b", analyse_type())
    sans_rapport = ecrire_rapport(s.donnees, "SansRapport", "2026-12-16_100000_b", analyse_type())
    (sans_rapport / "rapport.json").unlink()
    abime = ecrire_rapport(s.donnees, "Abime", "2026-12-16_100000_b", analyse_type())
    (abime / "rapport.json").write_bytes(b"[1, 2")
    (abime / "analyse.json").unlink()
    page = get(s, "/")
    clients = [txt(c) for c in re.findall(r'<h2 class="client">(.*?)</h2>', page.texte, re.S)]
    assert sorted(clients) == ["Abime", "Bon", "SansRapport"]
    assert page.texte.count('<td class="illisible">') == 2


# ---------- D2, VE1 : réseau, bibliothèque standard, documentation ----------

def test_VE1_bibliotheque_standard_seulement():
    for f in sorted((ROOT / "src").rglob("*.py")):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            noms = [a.name for a in n.names] if isinstance(n, ast.Import) else \
                [n.module] if isinstance(n, ast.ImportFrom) and n.level == 0 else []
            for nom in noms:
                racine = nom.split(".")[0]
                assert racine == "shopify_consent" or racine in sys.stdlib_module_names, (f.name, nom)


def test_D2_regle_du_reseau_ecrite():
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Aucun accès réseau dans l'outil" not in claude
    regle = next(l for l in claude.splitlines() if "accès réseau" in l)
    assert "analyse du thème" in regle and "scanner" in regle and "demande explicite" in regle
    web = readme.split("## Interface web\n", 1)[1].split("\n## ", 1)[0]
    for mot in ("--scanner", "scanner-boutique", "playwright install chromium", "Importer une visite",
                "visite-impossible.json", "demande explicite"):
        assert mot in web, mot
