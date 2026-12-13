"""Critères V2.3.4 (IA) : scripts/lire_page.py lit les PDF.

IA1 : un PDF contenant un snippet : sortie = le texte tel quel, code 0.
IA2 : PDF sans texte (scanné), corrompu ou tronqué : code 2 et message clair, sortie vide.
IA3 : non-régression : sans PDF la sortie est inchangée ; pypdf n'est importé que pour un PDF (jamais en tête de
      fichier, un HTML se lit même sans pypdf) ; 401/403/délai inchangés.

Les PDF sont fabriqués par le test (fabriquer_pdf) et passent par le faux ouvreur en processus, comme
test_lire_page_v21 : LIRE_PAGE_HOTE_TEST n'ouvre l'hôte local qu'avec --navigateur (test_lire_page_v23, R2), donc
le mode statique ne peut pas lire un serveur HTTP de test. La couche HTTP est vérifiée à part (en-tête Accept).
Les tests qui ont besoin de pypdf portent le marqueur « pdf ».
"""
import ast
import importlib.util
import io
import sys
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "lire_page.py"
URL = "https://example.com/doc/Pixel.pdf"

SNIPPET = [
    "<!-- Exemple Pixel Code -->",
    "<script>",
    "!function(q,e,v,n,t,s){if(q.qp) return;",
    "qp('init', 'ID_DU_PIXEL', {a: \"b\"});",
    "qp('track', 'PageView');",
    "</script>",
    "<!-- End Exemple Pixel Code -->",
]
SNIPPET_TEXTE = "".join(ligne + "\n" for ligne in SNIPPET)


def echapper(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def fabriquer_pdf(pages):
    """PDF minimal valide. pages : liste de pages, chacune liste de lignes ASCII ; une page vide (liste vide)
    ne contient qu'un tracé, aucun texte (comme un scan). Objets : 1 catalogue, 2 pages, 3 police, puis page
    4+2i et flux 5+2i."""
    objets = {1: b"<< /Type /Catalog /Pages 2 0 R >>",
              3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>"}
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objets[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode()
    for i, lignes in enumerate(pages):
        if lignes:
            flux = ("BT /F1 10 Tf 12 TL 40 750 Td "
                    + " ".join(f"({echapper(l)}) Tj T*" for l in lignes) + " ET").encode("latin-1")
        else:
            flux = b"0 0 m 10 10 l S"
        objets[4 + 2 * i] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {5 + 2 * i} 0 R "
                             "/Resources << /Font << /F1 3 0 R >> >> >>").encode()
        objets[5 + 2 * i] = b"<< /Length %d >>\nstream\n" % len(flux) + flux + b"\nendstream"
    sortie = bytearray(b"%PDF-1.4\n")
    positions = {}
    for num in sorted(objets):
        positions[num] = len(sortie)
        sortie += b"%d 0 obj\n" % num + objets[num] + b"\nendobj\n"
    debut_xref = len(sortie)
    n = max(objets) + 1
    sortie += b"xref\n0 %d\n0000000000 65535 f \n" % n
    for num in range(1, n):
        sortie += b"%010d 00000 n \n" % positions[num]
    sortie += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (n, debut_xref)
    return bytes(sortie)


def charger():
    assert SCRIPT.is_file(), "scripts/lire_page.py absent"
    spec = importlib.util.spec_from_file_location("lire_page_v234", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def lp():
    return charger()


class Reponse:
    def __init__(self, corps=b"", type_="application/pdf", url=URL):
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


@pytest.fixture
def lancer(lp, capsys):
    """lancer(argv, corps, type_, leve) -> (code, stdout en octets, stderr)."""
    def _lancer(argv, corps=b"", type_="application/pdf", url=None, leve=None):
        def faux(u, delai):
            if leve is not None:
                raise leve
            return Reponse(corps, type_, url or u)

        sortie = io.BytesIO()
        code = lp.main(argv, sortie=sortie, ouvreur=faux)
        return code, sortie.getvalue(), capsys.readouterr().err
    return _lancer


# ---------- IA1 : le texte d'un PDF, tel quel ----------

@pytest.mark.pdf
def test_IA1_pdf_avec_snippet_texte_tel_quel(lancer):
    code, out, err = lancer([URL], fabriquer_pdf([SNIPPET]))
    assert code == 0, err
    assert out == SNIPPET_TEXTE.encode("utf-8")


@pytest.mark.pdf
def test_IA1_pdf_reconnu_aux_octets_meme_en_octet_stream(lancer):
    code, out, err = lancer([URL], fabriquer_pdf([SNIPPET]), type_="application/octet-stream")
    assert code == 0, err
    assert out == SNIPPET_TEXTE.encode("utf-8")


@pytest.mark.pdf
def test_IA1_pdf_sans_content_type_reconnu_aux_octets(lancer):
    code, out, err = lancer([URL], fabriquer_pdf([SNIPPET]), type_=None)
    assert code == 0, err
    assert out == SNIPPET_TEXTE.encode("utf-8")


@pytest.mark.pdf
def test_IA1_plusieurs_pages_dans_l_ordre(lancer):
    code, out, err = lancer([URL], fabriquer_pdf([["Premiere page", "ligne 2"], ["Deuxieme page"]]))
    assert code == 0, err
    texte = out.decode("utf-8")
    assert texte.index("Premiere page") < texte.index("ligne 2") < texte.index("Deuxieme page")
    assert texte.endswith("\n")


@pytest.mark.pdf
def test_IA1_chaine_json_sur_un_pdf(lancer):
    ligne = '{"snippet": "<script>\\nqp(\\"x\\");\\n</script>"}'
    code, out, err = lancer([URL, "--chaine-json", "snippet"], fabriquer_pdf([[ligne]]))
    assert code == 0, err
    assert out == b'<script>\nqp("x");\n</script>\n'


# ---------- IA2 : PDF illisible ou sans texte ----------

@pytest.mark.pdf
def test_IA2_pdf_sans_texte_code_2_message_clair(lancer):
    code, out, err = lancer([URL], fabriquer_pdf([[], []]))
    assert code == 2
    assert out == b""
    assert "PDF" in err and "sans texte" in err
    assert "Traceback" not in err


@pytest.mark.pdf
@pytest.mark.parametrize("nom,octets", [
    ("corrompu", b"%PDF-1.4\nce n'est pas un document PDF\n"),
    ("entete seul", b"%PDF-"),
    ("tronque", fabriquer_pdf([SNIPPET])[:300]),
    ("octets quelconques", b"%PDF-1.7\n" + bytes(range(256)) * 4),
])
def test_IA2_pdf_corrompu_ou_tronque_code_2_message_clair(lancer, nom, octets):
    code, out, err = lancer([URL], octets)
    assert code == 2, nom
    assert out == b"", nom
    assert err.strip() and "PDF" in err, (nom, err)
    assert "Traceback" not in err, (nom, err)


@pytest.mark.pdf
def test_IA2_trop_de_pages_refuse(lp, lancer):
    n = lp.PAGES_PDF_MAX + 1
    code, out, err = lancer([URL], fabriquer_pdf([["x"]] * n))
    assert code == 2
    assert out == b""
    assert "PDF" in err and "page" in err


def test_IA2_pypdf_absent_code_2_message_pip(lancer, monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)  # import pypdf -> ImportError
    code, out, err = lancer([URL], fabriquer_pdf([SNIPPET]))
    assert code == 2
    assert out == b""
    assert "pypdf" in err and "pip install" in err
    assert "Traceback" not in err


def test_IA2_pypdf_absent_aussi_pour_un_pdf_reconnu_aux_octets(lancer, monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)
    code, out, err = lancer([URL], fabriquer_pdf([SNIPPET]), type_="application/octet-stream")
    assert code == 2 and out == b"" and "pypdf" in err


# ---------- IA3 : non-régression ----------

def test_IA3_aucun_import_de_pypdf_en_tete_de_fichier():
    arbre = ast.parse(SCRIPT.read_bytes().decode("utf-8"))
    for noeud in arbre.body:
        if isinstance(noeud, ast.Import):
            assert all(a.name.split(".")[0] != "pypdf" for a in noeud.names), "import pypdf en tête de fichier"
        elif isinstance(noeud, ast.ImportFrom):
            assert (noeud.module or "").split(".")[0] != "pypdf", "from pypdf en tête de fichier"
    assert "pypdf" in SCRIPT.read_bytes().decode("utf-8")  # importé quelque part : dans la fonction PDF


def test_IA3_le_module_se_charge_sans_pypdf(monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)
    charger()


HTML = ("<!doctype html><html><head><style>p{}</style></head><body><h1>Titre</h1>"
        "<pre>a  b\n\tc</pre><script>var x=1;</script><p>fin</p></body></html>")


def test_IA3_une_page_html_se_lit_sans_pypdf(lancer, monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)
    code, out, err = lancer(["https://example.com/page"], HTML.encode("utf-8"), type_="text/html; charset=utf-8")
    assert code == 0, err
    assert out == b"Titre\na  b\n\tc\nfin\n"


def test_IA3_un_texte_brut_se_lit_sans_pypdf(lancer, monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)
    code, out, err = lancer(["https://example.com/a.txt"], "a\r\nb".encode("utf-8"), type_="text/plain; charset=utf-8")
    assert code == 0, err
    assert out == b"a\nb\n"


def test_IA3_autres_types_non_textuels_toujours_refuses(lancer):
    code, out, err = lancer([URL], b"\x89PNG\r\n\x1a\n...", type_="image/png")
    assert code == 2 and out == b""
    assert "non textuel" in err and "image/png" in err


def test_IA3_octet_stream_qui_n_est_pas_un_pdf_refuse(lancer):
    code, out, err = lancer([URL], b"PK\x03\x04 ... pas un PDF", type_="application/octet-stream")
    assert code == 2 and out == b""
    assert "non textuel" in err


def test_IA3_liens_sur_un_pdf_sortie_vide_code_0(lancer):
    code, out, err = lancer([URL, "--liens"], fabriquer_pdf([SNIPPET]))
    assert code == 0, err
    assert out == b""
    assert "aucun lien" in err


@pytest.mark.parametrize("code_http", [401, 403, 404])
def test_IA3_refus_http_inchanges_sur_une_url_de_pdf(lancer, code_http):
    erreur = urllib.error.HTTPError(URL, code_http, "refus", Message(), io.BytesIO(b""))
    code, out, err = lancer([URL], leve=erreur)
    assert code == 2 and out == b""
    assert f"HTTP {code_http}" in err


def test_IA3_delai_depasse_inchange_sur_une_url_de_pdf(lancer):
    code, out, err = lancer([URL], leve=TimeoutError("timed out"))
    assert code == 2 and out == b""
    assert err.strip() and "Traceback" not in err


def test_IA3_url_refusee_sans_requete_meme_pour_un_pdf(lp):
    appels = []

    def faux(u, delai):
        appels.append(u)
        return Reponse(fabriquer_pdf([SNIPPET]))

    for url in ("http://example.com/a.pdf", "https://127.0.0.1/a.pdf", "https://localhost/a.pdf"):
        assert lp.main([url], sortie=io.BytesIO(), ouvreur=faux) == 2
    assert appels == []


def test_IA3_en_tete_accept_demande_aussi_les_pdf(lp, monkeypatch):
    requetes = []

    class FauxOuvreur:
        def open(self, req, timeout=None):
            requetes.append(req)
            return Reponse(b"", "text/html")

    monkeypatch.setattr(urllib.request, "build_opener", lambda *gestionnaires: FauxOuvreur())
    lp.ouvrir("https://example.com/a.pdf", 5)
    accept = requetes[0].get_header("Accept")
    assert "application/pdf" in accept
    for type_ in ("text/html", "application/xhtml+xml", "application/json", "text/plain"):
        assert type_ in accept, accept
