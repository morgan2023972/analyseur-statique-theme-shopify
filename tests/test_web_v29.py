"""Critères V2.9 : fiches de correction dans la vue technique (KA dossier des fiches, KB lecture d'une fiche, KC liaison
fiche -> outil, KD page d'une fiche, KE étanchéité client, KF non-régression).

Réutilise les outils de test_web_v27 et test_web_v28 (serveur dans un fil, port 0, horloge injectée, requêtes
http.client, kamato reconstitué) sans en importer les tests. Les fiches de test sont FICTIVES : celles de
tests/fixtures/fiches_v29/ (copiées sans modification) ou écrites dans tmp_path par les tests. Aucune vraie fiche n'entre
dans le dépôt. Sortie comparée en UTF-8 et LF ; aucun ordre supposé, sauf KC4 (par id) et les ordres de KD (rendu).
"""
import ast
import html
import os
import re
import shutil
import subprocess
import threading
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from test_web_v27 import (DEBUT, MOTIF_LIGNE, ROOT, Serveur, analyse_type, arreter, copie, ecrire_rapport,  # noqa: F401
                          executer_web, get, lancer_web, poster, premiere_ligne, s, section, txt, vide)
from test_web_v28 import (K_JQ, K_META, K_MP, K_VIMEO, K_YT, ajouter, analyser, annotations, base, kamato,  # noqa: F401
                          page_client, page_technique, post_form)

FIX = ROOT / "tests" / "fixtures" / "fiches_v29"
MESSAGE_FICHES = "erreur : le dossier des fiches ne doit pas être dans le dossier de l'outil"
TITRE_TEST = "Fiche de test"
TITRE_PIXEL = "Passer un pixel de test par l'app fictive"
TITRE_VIDEO = "Vidéo intégrée de test"
TITRE_INTERNE = "Méthode interne fictive"
PIXEL, VIDEO, TEST, INTERNE, RENDU = ("pixel-app-officielle.md", "video-integree.md", "fiche-test.md",
                                      "fiche-interne.md", "rendu.md")


# ---------- outils de test ----------

def fiches_de(s):
    return s.donnees / "fiches"


def poser(dossier, *noms):
    """Copie des fiches fictives de tests/fixtures/fiches_v29/ dans `dossier` (créé au besoin)."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in noms:
        shutil.copy(FIX / nom, dossier / nom)
    return dossier


def fiche_texte(ident, titre="Titre", appliquee="", hotes="", revue="2026-12-17", corps="Fiche fictive de test.\n"):
    return f"---\nid: {ident}\ntitre: {titre}\ns_applique_a: {appliquee}\nhotes: {hotes}\nrevue: {revue}\n---\n\n{corps}"


def ecrire_fiche(dossier, nom, contenu):
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / nom).write_bytes(contenu.encode("utf-8") if isinstance(contenu, str) else contenu)


def bloc_technique(page, cle):
    m = re.search(r'<section class="outil[^"]*" data-cle="' + re.escape(html.escape(cle)) + r'">(.*?)</section>',
                  page, re.S)
    assert m, f"bloc de l'outil « {cle} » absent de la page technique"
    return m.group(1)


def liens_fiches(bloc):
    """Identifiants des fiches liées d'un bloc, dans l'ordre d'affichage."""
    return re.findall(r'href="/fiche/([a-z0-9-]+)\?jeton=', bloc)


def page_fiche(s, ident):
    r = get(s, f"/fiche/{ident}")
    assert r.status == 200, ident
    return r


@pytest.fixture
def faire_serveur():
    """Serveur dans un fil avec un dossier de fiches choisi (comme la fixture `s` de test_web_v27)."""
    from shopify_consent.web.serveur import creer_serveur
    ouverts = []

    def faire(donnees, fiches):
        donnees = Path(donnees)
        donnees.mkdir(exist_ok=True)
        horloge = {"t": DEBUT}
        srv = creer_serveur(donnees, 0, maintenant=lambda: horloge["t"], fiches=fiches)
        fil = threading.Thread(target=srv.serve_forever, daemon=True)
        fil.start()
        ouverts.append((srv, fil))
        return Serveur(srv, donnees, horloge)

    yield faire
    for srv, fil in ouverts:
        srv.shutdown()
        srv.server_close()
        fil.join(10)


# ---------- KA : dossier des fiches ----------

def test_KA1_fiches_lues_dans_le_dossier_fiches_des_donnees(s):
    poser(fiches_de(s), TEST)
    ecrire_fiche(fiches_de(s) / "sous", "autre.md", fiche_texte("autre", "Titre du sous-dossier"))  # non récursif
    ecrire_fiche(fiches_de(s), "notes.txt", "pas une fiche")  # seuls les *.md comptent
    page = get(s, "/fiches").lisible
    assert TITRE_TEST in page
    assert "Titre du sous-dossier" not in page and "notes.txt" not in page
    assert get(s, "/fiche/fiche-test").status == 200
    assert get(s, "/fiche/autre").status == 404


def test_KA1_option_fiches_autre_emplacement(tmp_path, faire_serveur):
    donnees, ailleurs = tmp_path / "d", tmp_path / "mes fiches"
    poser(ailleurs, TEST)
    poser(donnees / "fiches", VIDEO)  # l'emplacement par défaut n'est pas lu quand --fiches est donné
    srv = faire_serveur(donnees, ailleurs)
    page = get(srv, "/fiches").lisible
    assert TITRE_TEST in page and TITRE_VIDEO not in page
    assert get(srv, "/fiche/fiche-test").status == 200 and get(srv, "/fiche/video-integree").status == 404


def test_KA1_option_fiches_en_ligne_de_commande(tmp_path):
    ailleurs = poser(tmp_path / "mes fiches", TEST)
    p = lancer_web("--donnees", str(tmp_path / "d"), "--fiches", str(ailleurs), "--port", "0", "--sans-navigateur",
                   cwd=tmp_path)
    try:
        m = re.fullmatch(MOTIF_LIGNE, premiere_ligne(p))
        assert m, "ligne « Interface : http://127.0.0.1:<port>/?jeton=<jeton> » attendue"
        port, jeton = m.groups()
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/fiches?jeton={jeton}", timeout=30) as r:
            assert r.status == 200
            assert TITRE_TEST in html.unescape(r.read().decode("utf-8"))
    finally:
        arreter(p)


def test_KA1_dossier_des_fiches_dans_le_dossier_de_l_outil(tmp_path):
    cible = ROOT / "tests" / "fiches_x"
    try:
        r = executer_web(["--donnees", str(tmp_path / "d"), "--fiches", str(cible), "--port", "0", "--sans-navigateur"],
                         cwd=tmp_path)
        assert r.returncode == 2, r.stdout + r.stderr
        assert MESSAGE_FICHES in r.stderr
        assert "Interface :" not in r.stdout
        assert not cible.exists()
    finally:
        shutil.rmtree(cible, ignore_errors=True)


def test_KA2_le_dossier_fiches_n_est_pas_un_client(s):
    ecrire_rapport(s.donnees, "fiches", "2026-12-16_100000_x", analyse_type())  # un vrai rapport rangé sous « fiches »
    accueil = get(s, "/").texte
    assert '<tr class="rapport">' not in accueil and 'class="client"' not in accueil
    for chemin in ("/rapport/fiches/2026-12-16_100000_x", "/rapport/Fiches/2026-12-16_100000_x"):
        assert get(s, chemin).status == 404, chemin


@pytest.mark.parametrize("client", ["fiches", "Fiches", "FICHES", " fiches. "])
def test_KA2_nom_de_client_reserve(s, tmp_path, client):
    theme = copie("a3_fbq", tmp_path / "theme")
    r = poster(s, client, "b.fr", str(theme))
    assert r.status == 400 and "nom réservé" in r.lisible
    vide(s.donnees)  # rien n'est créé


def test_KA2_seul_le_nom_exact_est_reserve(s, tmp_path):
    theme = copie("a3_fbq", tmp_path / "theme")
    assert poster(s, "Fiches Dupont", "b.fr", str(theme)).status == 303


def test_KA3_relecture_a_chaque_affichage(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    d = poser(fiches_de(s), PIXEL)
    assert TITRE_PIXEL in page_technique(s, dossier).replace("&#x27;", "'")
    assert TITRE_PIXEL in page_fiche(s, "pixel-app-officielle").lisible
    (d / PIXEL).write_bytes((d / PIXEL).read_bytes().replace(TITRE_PIXEL.encode("utf-8"), b"Titre modifie"))
    assert "Titre modifie" in page_technique(s, dossier)
    page = page_fiche(s, "pixel-app-officielle").lisible
    assert "Titre modifie" in page and TITRE_PIXEL not in page
    ecrire_fiche(d, "nouvelle.md", fiche_texte("nouvelle", "Fiche arrivee", appliquee="Meta Pixel"))
    assert "/fiche/nouvelle?jeton=" in page_technique(s, dossier)
    (d / "nouvelle.md").unlink()
    assert "/fiche/nouvelle?jeton=" not in page_technique(s, dossier)
    assert get(s, "/fiche/nouvelle").status == 404


def test_KA4_dossier_absent(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    attendu = f"Aucun dossier de fiches ({fiches_de(s)})"
    technique = html.unescape(page_technique(s, dossier))
    assert technique.count(attendu) == 1  # une seule fois
    assert "Aucune fiche pour cet outil" not in technique and "Fiches :" not in technique
    assert '<select name="fiche"' not in technique  # comme en V2.8
    page = get(s, "/fiches")
    assert page.status == 200 and attendu in page.lisible
    assert get(s, "/").status == 200 and get(s, "/fiche/fiche-test").status == 404
    assert not fiches_de(s).exists()  # jamais créé automatiquement


# ---------- KB : lecture d'une fiche ----------

def test_KB1_lecture_nominale(tmp_path):
    from shopify_consent.web import fiches
    etat = fiches.lire_dossier(poser(tmp_path / "f", TEST))
    assert etat.existe and not etat.illisibles
    f = etat.par_id["fiche-test"]
    assert (f.id, f.titre) == ("fiche-test", TITRE_TEST)
    assert f.s_applique_a == ("Meta Pixel", "GA4") and f.hotes == ("youtube.com",)
    assert f.revue == date(2026, 12, 17)
    assert "Fiche fictive de test." in f.corps


def test_KB1_listes_espaces_et_elements_vides(tmp_path):
    from shopify_consent.web import fiches
    ecrire_fiche(tmp_path / "f", "listes.md", fiche_texte("listes", appliquee="  A ;; B ; ", hotes=" ; ; "))
    f = fiches.lire_dossier(tmp_path / "f").par_id["listes"]
    assert f.s_applique_a == ("A", "B") and f.hotes == ()


def test_KB1_bom_et_fins_de_ligne_windows(tmp_path):
    from shopify_consent.web import fiches
    contenu = b"\xef\xbb\xbf" + fiche_texte("bloc-notes", "Titre Bloc-notes").replace("\n", "\r\n").encode("utf-8")
    ecrire_fiche(tmp_path / "f", "bloc-notes.md", contenu)
    etat = fiches.lire_dossier(tmp_path / "f")
    assert not etat.illisibles and etat.par_id["bloc-notes"].titre == "Titre Bloc-notes"


ILLISIBLES = [
    ("sans-entete.md", "Pas d'en-tête.\n", "en-tête absent"),
    ("non-ferme.md", "---\nid: non-ferme\ntitre: T\nrevue: 2026-12-17\n\nCorps\n", "en-tête non fermé"),
    ("sans-id.md", "---\ntitre: T\nrevue: 2026-12-17\n---\n", "clé « id » absente"),
    ("sans-titre.md", "---\nid: sans-titre\nrevue: 2026-12-17\n---\n", "clé « titre » absente"),
    ("sans-revue.md", "---\nid: sans-revue\ntitre: T\n---\n", "clé « revue » absente"),
    ("revue-mois.md", "---\nid: revue-mois\ntitre: T\nrevue: 2026-13-01\n---\n", "date « revue » invalide"),
    ("revue-format.md", "---\nid: revue-format\ntitre: T\nrevue: 17/12/2026\n---\n", "date « revue » invalide"),
    ("autre-nom.md", "---\nid: pas-le-meme\ntitre: T\nrevue: 2026-12-17\n---\n", "différent du nom de fichier"),
    ("Fiche_X.md", "---\nid: Fiche_X\ntitre: T\nrevue: 2026-12-17\n---\n", "« id » invalide"),
    ("latin.md", b"---\nid: latin\ntitre: Caf\xe9\nrevue: 2026-12-17\n---\n", "non UTF-8"),
]


@pytest.mark.parametrize("nom, contenu, raison", ILLISIBLES)
def test_KB2_fiche_illisible_ignoree_les_autres_s_affichent(s, tmp_path, nom, contenu, raison):
    dossier = analyser(s, kamato(tmp_path))
    d = poser(fiches_de(s), PIXEL)
    ecrire_fiche(d, nom, contenu)
    attendu = f"Fiche illisible : {nom} : {raison}"
    technique = page_technique(s, dossier)
    liste = get(s, "/fiches")
    assert liste.status == 200
    assert attendu in html.unescape(technique) and attendu in liste.lisible
    assert "/fiche/pixel-app-officielle?jeton=" in technique and TITRE_PIXEL in liste.lisible  # la voisine est servie
    stem = nom[:-3]
    if re.fullmatch(r"[a-z0-9-]+", stem):
        r = get(s, f"/fiche/{stem}")
        assert r.status == 404 and f"Fiche illisible : {nom} : " in r.lisible  # jamais d'erreur 500


def test_KB3_cle_inconnue_ignoree(tmp_path):
    from shopify_consent.web import fiches
    texte = fiche_texte("enrichie", "Fiche enrichie").replace("revue:", "auteur: quelqu'un\nrevue:")
    ecrire_fiche(tmp_path / "f", "enrichie.md", texte)
    etat = fiches.lire_dossier(tmp_path / "f")
    assert not etat.illisibles and etat.par_id["enrichie"].titre == "Fiche enrichie"


# ---------- KC : liaison fiche -> outil ----------

def test_KC1_traceur(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), PIXEL)
    bloc = bloc_technique(page_technique(s, dossier), K_META)
    assert f"Fiches : {TITRE_PIXEL} (revue 2026-12-17)" in txt(bloc)
    assert f'href="/fiche/pixel-app-officielle?jeton={s.jeton}"' in bloc


def test_KC2_hotes(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), VIDEO)
    ecrire_fiche(fiches_de(s), "marchand.md", fiche_texte("marchand", "Fiche du marchand", hotes="mercadopago.com"))
    page = page_technique(s, dossier)
    for cle in (K_YT, K_VIMEO):  # V2.10 : YouTube et Vimeo sont des traceurs nommés, liés par s_applique_a
        assert liens_fiches(bloc_technique(page, cle)) == ["video-integree"], cle
    assert liens_fiches(bloc_technique(page, K_MP)) == ["marchand"]  # « tiers non identifié » : liaison par hôte
    assert not liens_fiches(bloc_technique(page, K_META))


def test_KC2_hote_casse_ignoree(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    ecrire_fiche(fiches_de(s), "hote-majuscule.md", fiche_texte("hote-majuscule", "Hôte en majuscules", hotes="MercadoPago.COM"))
    page = page_technique(s, dossier)
    assert liens_fiches(bloc_technique(page, K_MP)) == ["hote-majuscule"]
    assert not liens_fiches(bloc_technique(page, K_META)) and not liens_fiches(bloc_technique(page, K_YT))


def test_KC3_outil_sans_fiche(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), VIDEO)
    page = page_technique(s, dossier)
    assert "Aucune fiche pour cet outil" in txt(bloc_technique(page, K_MP))
    assert "Aucune fiche pour cet outil" in txt(bloc_technique(page, K_META))
    assert "Aucune fiche pour cet outil" not in txt(bloc_technique(page, K_YT))
    for cle in (K_JQ, "bibliothèque (CDN public)|ajax.googleapis.com"):  # annexe : rien
        assert "fiche" not in txt(bloc_technique(page, cle)).casefold(), cle


def test_KC3_dossier_vide_mais_present(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    fiches_de(s).mkdir()
    page = page_technique(s, dossier)
    assert "Aucun dossier de fiches" not in html.unescape(page)
    assert "Aucune fiche pour cet outil" in txt(bloc_technique(page, K_MP))


def test_KC4_plusieurs_fiches_triees_par_id(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    d = fiches_de(s)
    ecrire_fiche(d, "b-fiche.md", fiche_texte("b-fiche", "Alpha", appliquee="Meta Pixel"))
    ecrire_fiche(d, "a-fiche.md", fiche_texte("a-fiche", "Zeta", appliquee="Meta Pixel; Meta Pixel"))  # sans doublon
    assert liens_fiches(bloc_technique(page_technique(s, dossier), K_META)) == ["a-fiche", "b-fiche"]


def test_KC5_correspondance_exacte(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    ecrire_fiche(fiches_de(s), "exact.md", fiche_texte("exact", "Fiche inexacte", appliquee="Meta", hotes="tube.com"))
    page = page_technique(s, dossier)
    assert "/fiche/exact?" not in page
    for cle in (K_META, K_YT):
        assert "Aucune fiche pour cet outil" in txt(bloc_technique(page, cle)), cle


def liste_fiche(page):
    m = re.search(r'<select name="fiche">(.*?)</select>', page, re.S)
    assert m, "liste déroulante « Fiche » absente"
    return m.group(1)


def test_KC6_liste_deroulante_facultative(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), TEST, PIXEL)
    choix = liste_fiche(page_technique(s, dossier))
    valeurs = re.findall(r'<option value="([^"]*)"', choix)
    assert valeurs[0] == "" and '<option value="" selected>' in choix  # choix vide par défaut
    assert set(valeurs) == {"", "fiche-test", "pixel-app-officielle"}
    assert TITRE_TEST in txt(choix) and TITRE_PIXEL in txt(choix)  # par titre


def test_KC6_outil_manuel_avec_fiche(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), PIXEL)
    assert ajouter(s, dossier, nom="Pixel LinkedIn", categorie="publicite", situation="avant",
                   fiche="pixel-app-officielle").status == 303
    assert annotations(dossier)["manuelles"][0]["fiche"] == "pixel-app-officielle"
    bloc = bloc_technique(page_technique(s, dossier), "m1")
    assert liens_fiches(bloc) == ["pixel-app-officielle"] and TITRE_PIXEL in txt(bloc)


def test_KC6_fiche_vide_ou_absente_pas_de_cle(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), PIXEL)
    assert ajouter(s, dossier, nom="A", categorie="publicite", situation="avant", fiche="").status == 303
    assert ajouter(s, dossier, nom="B", categorie="publicite", situation="avant").status == 303  # champ absent : V2.8
    manuelles = annotations(dossier)["manuelles"]
    assert len(manuelles) == 2 and all("fiche" not in m for m in manuelles)
    assert "Aucune fiche pour cet outil" in txt(bloc_technique(page_technique(s, dossier), "m1"))


@pytest.mark.parametrize("fiche", ["inconnue", "../x", "Pas Valide"])
def test_KC6_fiche_inconnue_refusee(s, tmp_path, fiche):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), PIXEL)
    r = ajouter(s, dossier, nom="X", categorie="publicite", situation="avant", fiche=fiche)
    assert r.status == 400 and "« fiche »" in r.lisible
    assert not (dossier / "annotations.json").exists()


def test_KC6_fiche_refusee_sans_dossier_de_fiches(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    assert ajouter(s, dossier, nom="X", categorie="publicite", situation="avant", fiche="pixel-app-officielle").status == 400
    assert not (dossier / "annotations.json").exists()


def test_KC6_fiche_supprimee_ensuite(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    d = poser(fiches_de(s), PIXEL)
    ajouter(s, dossier, nom="Pixel LinkedIn", categorie="publicite", situation="avant", fiche="pixel-app-officielle")
    (d / PIXEL).unlink()
    page = page_technique(s, dossier)  # 200, sans erreur
    assert "Fiche introuvable : pixel-app-officielle" in txt(bloc_technique(page, "m1"))
    assert get(s, base(dossier) + "/client").status == 200


def test_KC6_pas_de_liaison_par_le_nom_affiche(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), PIXEL)  # s_applique_a: Meta Pixel
    ajouter(s, dossier, nom="Meta Pixel", categorie="publicite", situation="avant")
    bloc = bloc_technique(page_technique(s, dossier), "m1")
    assert not liens_fiches(bloc) and "Aucune fiche pour cet outil" in txt(bloc)


@pytest.mark.parametrize("valeur", ["5", '"Pas Valide"'])
def test_KC6_cle_fiche_invalide_dans_annotations_json(s, tmp_path, valeur):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), PIXEL)
    (dossier / "annotations.json").write_text(
        '{"format": "annotations-v1", "manuelles": [{"id": "m1", "nom": "X", "categorie": "publicite", '
        f'"situation": "avant", "fiche": {valeur}}}]}}\n', encoding="utf-8")
    assert "annotations illisibles :" in html.unescape(page_technique(s, dossier))


# ---------- KD : page d'une fiche ----------

def test_KD1_rendu(s):
    poser(fiches_de(s), RENDU)
    r = page_fiche(s, "rendu")
    page = r.texte
    assert "<h1>Rendu de test</h1>" in page and "Revue : 2026-12-17" in txt(page)
    assert "<h2>Titre un</h2>" in page and "<h3>Titre deux</h3>" in page and "<h4>Titre trois</h4>" in page
    assert "<p>#### Quatre dièses</p>" in page  # au-delà de trois dièses : un paragraphe
    assert "<ul>" in page and "<li>puce un</li>" in page and "<li>puce deux</li>" in page
    assert "<ol>" in page and "<li>premier</li>" in page and "<li>second</li>" in page
    assert "<pre><code>" in page and "bloc **brut** &lt;script&gt;x&lt;/script&gt; https://exemple.invalid/bloc" in page
    assert "<script" not in page.lower() and "&lt;script&gt;alert(1)&lt;/script&gt;" in page  # affiché tel quel
    assert ('<a href="https://exemple.invalid/page" target="_blank" rel="noopener noreferrer">'
            "https://exemple.invalid/page</a>,") in page
    assert "http://exemple.invalid/clair" in page and 'href="http://' not in page
    assert 'href="https://exemple.invalid/bloc"' not in page  # pas de lien dans un bloc de code
    for h in re.findall(r'href="([^"]*)"', page):
        assert h.startswith(("/", "https://")), h
    assert not re.search(r"(?:src\s*=|<link|url\()", page, re.I)  # aucune ressource externe
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_KD1_code_en_ligne_et_gras(s):
    poser(fiches_de(s), RENDU)
    page = page_fiche(s, "rendu").texte
    assert "<strong>important</strong>" in page
    assert "<code>&lt;b&gt;x&lt;/b&gt;</code>" in page and "<b>" not in page
    assert "<code>**pas gras**</code>" in page  # pas de gras dans le code
    assert "<code>https://exemple.invalid/x</code>" in page and 'href="https://exemple.invalid/x"' not in page
    assert 'href="https://exemple.invalid/a**b**c"' in page and ">https://exemple.invalid/a**b**c</a>" in page
    assert "<strong>b</strong>" not in page  # pas de gras dans un lien


def test_KD1_reprise_de_numerotation_dans_la_page(s):
    poser(fiches_de(s), RENDU)
    page = re.sub(r">\s+<", "><", page_fiche(s, "rendu").texte)
    assert "<ol><li>premier</li></ol><ul><li>sous-puce</li></ul><ol start=\"2\"><li>second</li></ol>" in page


def test_KD1_reprise_de_numerotation_rendu_seul():
    from shopify_consent.web import rendu_fiche
    sortie = re.sub(r">\s+<", "><", rendu_fiche.rendu("1. a\n   - x\n2. b\n").strip())
    assert sortie == '<ol><li>a</li></ol><ul><li>x</li></ul><ol start="2"><li>b</li></ol>'


def test_KD1_rendu_seul_echappe_tout():
    from shopify_consent.web import rendu_fiche
    assert rendu_fiche.rendu("<script>alert(1)</script>").strip() == "<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>"
    ouvert = rendu_fiche.rendu("```\n<b>x</b>\n")  # bloc non fermé : jusqu'à la fin
    assert "<pre><code>" in ouvert and "&lt;b&gt;x&lt;/b&gt;" in ouvert and "<b>" not in ouvert


def test_KD2_marqueur_a_verifier(s):
    poser(fiches_de(s), RENDU)
    assert '<mark class="a-verifier">[À VÉRIFIER la version du connecteur]</mark>' in page_fiche(s, "rendu").texte


def test_KD3_revue_ancienne(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    d = fiches_de(s)
    ecrire_fiche(d, "revue-ancienne.md", fiche_texte("revue-ancienne", "Ancienne", appliquee="Meta Pixel", revue="2026-06-15"))
    ecrire_fiche(d, "revue-limite.md", fiche_texte("revue-limite", "Limite", appliquee="Meta Pixel", revue="2026-06-16"))

    def verdicts():
        technique = page_technique(s, dossier)
        liens = {i: txt(t) for i, t in re.findall(r'<a href="/fiche/(revue-[a-z]+)\?jeton=[^"]*">(.*?)</a>', technique, re.S)}
        pages = {i: page_fiche(s, i).lisible for i in ("revue-ancienne", "revue-limite")}
        return ({i: "revue à faire" in v for i, v in liens.items()}, {i: "revue à faire" in v for i, v in pages.items()})

    # horloge au 2026-12-16 : 184 jours (à revoir) et 183 jours (encore bon)
    assert verdicts() == ({"revue-ancienne": True, "revue-limite": False}, {"revue-ancienne": True, "revue-limite": False})
    s.horloge["t"] += timedelta(days=1)  # horloge injectable : un jour plus tard, la seconde passe aussi
    assert verdicts() == ({"revue-ancienne": True, "revue-limite": True}, {"revue-ancienne": True, "revue-limite": True})


@pytest.mark.parametrize("chemin", ["/fiche/../x", "/fiche/%2e%2e%2fsecret", "/fiche/..%2Fsecret", "/fiche/%2e%2e",
                                    "/fiche/Fiche-Test", "/fiche/fiche_test", "/fiche/inconnue", "/fiche/", "/fiche/a/b",
                                    "/fiche/secret", "/fiche/fiche-test.md"])
def test_KD4_chemins_refuses(s, chemin):
    poser(fiches_de(s), TEST)
    ecrire_fiche(s.donnees, "secret.md", fiche_texte("secret", "Titre secret"))  # une vraie fiche, hors du dossier
    assert get(s, "/fiche/fiche-test").status == 200  # témoin
    r = get(s, chemin)
    assert r.status == 404 and "Titre secret" not in r.lisible, chemin


def test_KD4_lien_symbolique_refuse(s, tmp_path):
    cible = tmp_path / "cible.md"
    cible.write_bytes(fiche_texte("lien", "Titre via lien").encode("utf-8"))
    fiches_de(s).mkdir()
    try:
        os.symlink(cible, fiches_de(s) / "lien.md")
    except (OSError, NotImplementedError):
        pytest.skip("liens symboliques indisponibles ici (Windows sans mode développeur) : testé en CI")
    r = get(s, "/fiche/lien")
    assert r.status == 404 and "lien symbolique refusé" in r.lisible and "Titre via lien" not in r.lisible
    liste = get(s, "/fiches").lisible
    assert "Fiche illisible : lien.md : lien symbolique refusé" in liste and "Titre via lien" not in liste


def test_KD4_hote_refuse(s):
    poser(fiches_de(s), TEST)
    for chemin in ("/fiches", "/fiche/fiche-test"):
        assert get(s, chemin, host="evil.example").status == 400, chemin


def test_KD5_liste_des_fiches(s):
    d = poser(fiches_de(s), TEST, PIXEL, VIDEO)
    ecrire_fiche(d, "cassee.md", "Pas d'en-tête.\n")
    r = get(s, "/fiches")
    assert r.status == 200
    page = r.lisible
    for attendu in (TITRE_TEST, TITRE_PIXEL, TITRE_VIDEO, "2026-12-17", "Meta Pixel", "GA4", "TikTok", "youtube.com",
                    "vimeo.com", "Fiche illisible : cassee.md : en-tête absent"):
        assert attendu in page, attendu
    for ident in ("fiche-test", "pixel-app-officielle", "video-integree"):
        assert f'href="/fiche/{ident}?jeton={s.jeton}"' in r.texte
    assert f'href="/fiches?jeton={s.jeton}"' in get(s, "/").texte  # lien depuis l'accueil


# ---------- KE : étanchéité client ----------

def imports_de(fichier):
    arbre = ast.parse((ROOT / "src" / "shopify_consent" / "web" / fichier).read_text(encoding="utf-8"))
    noms = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.ImportFrom):
            noms.add(n.module or "")
            noms.update(a.name for a in n.names)
        elif isinstance(n, ast.Import):
            noms.update(a.name for a in n.names)
    return noms


def test_KE1_aucune_trace_de_fiche_chez_le_client(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), INTERNE)
    assert ajouter(s, dossier, nom="Pixel LinkedIn", categorie="publicite", situation="avant",
                   fiche="fiche-interne").status == 303
    # témoins : la fiche est bien liée dans la vue technique, et lisible sur sa page
    technique = page_technique(s, dossier)
    assert TITRE_INTERNE in technique and liens_fiches(bloc_technique(technique, K_META)) == ["fiche-interne"]
    assert liens_fiches(bloc_technique(technique, "m1")) == ["fiche-interne"]
    assert "FICHE-INTERNE-XYZ" in page_fiche(s, "fiche-interne").lisible
    # deux vues du même rapport : l'aperçu et l'export
    assert post_form(s, dossier, "exporter").status == 303
    vues = {"aperçu": page_client(s, dossier),
            "export": next((dossier / "exports").iterdir()).read_text(encoding="utf-8")}
    for nom, vue in vues.items():
        for interdit in ("FICHE-INTERNE-XYZ", TITRE_INTERNE, "Fiches", "fiche-interne"):
            assert interdit not in vue, (nom, interdit)
    assert "Pixel LinkedIn" in vues["aperçu"]  # l'outil manuel, lui, est bien là


def test_KE1_client_et_exports_n_importent_pas_les_fiches():
    for fichier in ("client.py", "exports.py"):
        noms = imports_de(fichier)
        assert not noms & {"fiches", "rendu_fiche", "pages"}, (fichier, noms)


def entete_de_fiche(octets):
    """Le fichier commence-t-il par un en-tête de fiche (--- puis une ligne s_applique_a: avant le --- suivant) ?"""
    lignes = octets[:4096].decode("utf-8", errors="ignore").lstrip("﻿").replace("\r\n", "\n").split("\n")
    if not lignes or lignes[0].strip() != "---":
        return False
    for ligne in lignes[1:]:
        if ligne.strip() == "---":
            return False
        if ligne.startswith("s_applique_a:"):
            return True
    return False


def fichiers_du_depot():
    try:
        p = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=60)
        if p.returncode == 0 and p.stdout:
            return [ROOT / n for n in p.stdout.decode("utf-8").split("\0") if n]
    except (OSError, subprocess.SubprocessError):
        pass
    return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]  # sans git : l'arborescence


def test_KE2_aucune_fiche_dans_le_depot_hors_tests():
    assert entete_de_fiche((FIX / TEST).read_bytes())  # témoins du détecteur
    assert not entete_de_fiche(b"# Titre\n\n---\ns_applique_a: x\n---\n")
    assert not entete_de_fiche(b"---\nname: x\n---\ns_applique_a: x\n")
    fichiers = [p for p in fichiers_du_depot() if p.is_file() and p.relative_to(ROOT).parts[0] != "tests"]
    assert len(fichiers) > 10
    trouves = [p.relative_to(ROOT).as_posix() for p in fichiers if entete_de_fiche(p.read_bytes())]
    assert not trouves, f"fichier(s) avec un en-tête de fiche hors de tests/ : {trouves}"


def test_KE2_les_fiches_de_test_sont_fictives():
    fichiers = sorted(FIX.glob("*.md"))
    assert {p.name for p in fichiers} == {TEST, PIXEL, VIDEO, INTERNE, RENDU}
    for p in fichiers:
        assert "Fiche fictive de test." in p.read_text(encoding="utf-8"), p.name


# ---------- KF : non-régression ----------

def instantane(racine):
    return {p.relative_to(racine).as_posix(): (p.read_bytes() if p.is_file() else None)
            for p in sorted(Path(racine).rglob("*"))}


def test_KF2_les_pages_a_fiches_n_ecrivent_rien(s, tmp_path):
    dossier = analyser(s, kamato(tmp_path))
    poser(fiches_de(s), TEST, PIXEL, VIDEO, INTERNE, RENDU)
    ajouter(s, dossier, nom="Pixel LinkedIn", categorie="publicite", situation="avant", fiche="pixel-app-officielle")
    avant = instantane(s.donnees)
    for chemin in ("/", "/nouveau", "/fiches", base(dossier), base(dossier) + "/client", "/fiche/fiche-test",
                   "/fiche/rendu", "/fiche/inconnue"):
        get(s, chemin)
    assert instantane(s.donnees) == avant
    assert {"Client/" + dossier.name + "/analyse.json", "Client/" + dossier.name + "/rapport.json",
            "Client/" + dossier.name + "/annotations.json"} <= set(avant)  # les trois fichiers sont bien comparés


def test_KF3_readme():
    readme = (ROOT / "README.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    web = section(readme, "Interface web")
    for mot in ("fiches/", "--fiches", "s_applique_a", "hotes", "revue", "/fiches"):
        assert mot in web, mot
    limites = section(readme, "Limites connues")
    for mot in ("nom exact", "domaine principal", "Markdown", "sauvegarde"):
        assert mot in limites, mot
