"""Contrôle puis extraction d'un zip de thème : tout est vérifié avant la première écriture."""
import io
import re
import zipfile
import zlib
from pathlib import Path

LIMITE_OCTETS = 200 * 1024 * 1024  # taille décompressée maximale
MAX_ENTREES = 20000


class Refus(Exception):
    """Refus d'une demande, avec un message destiné à l'utilisateur."""


def _raison_dangereuse(info):
    nom = info.filename.replace("\\", "/")
    if "\x00" in nom:
        return "caractère nul"
    if nom.startswith("/"):
        return "chemin absolu"
    if re.match(r"[A-Za-z]:", nom):
        return "lettre de lecteur"
    if ":" in nom:
        return "caractère « : »"
    if ".." in nom.split("/"):
        return "segment « .. »"
    if info.create_system == 3 and ((info.external_attr >> 16) & 0o170000) == 0o120000:
        return "lien symbolique"
    if info.flag_bits & 0x1:
        return "entrée chiffrée"
    return None


def verifier(z):
    infos = z.infolist()
    if len(infos) > MAX_ENTREES:
        raise Refus(f"zip refusé : plus de {MAX_ENTREES} entrées")
    total = 0
    for info in infos:
        raison = _raison_dangereuse(info)
        if raison:
            raise Refus(f"zip refusé : entrée dangereuse « {info.filename} » ({raison})")
        total += info.file_size
    if total > LIMITE_OCTETS:
        raise Refus("zip refusé : taille décompressée supérieure à 200 Mo")


def extraire(octets, dossier):
    """Décompresse `octets` dans `dossier` ; retourne le dossier racine du thème (IC2 : un dossier unique est descendu)."""
    try:
        z = zipfile.ZipFile(io.BytesIO(octets))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, EOFError, ValueError):
        raise Refus("fichier zip invalide") from None
    with z:
        verifier(z)
        dossier = Path(dossier)
        ecrits = 0
        try:
            dossier.mkdir(parents=True)
            base = dossier.resolve()
            for info in z.infolist():
                parties = [p for p in info.filename.replace("\\", "/").split("/") if p not in ("", ".")]
                if not parties:
                    continue
                cible = dossier.joinpath(*parties)
                if not cible.resolve().is_relative_to(base):
                    raise Refus(f"zip refusé : entrée dangereuse « {info.filename} » (hors du dossier)")
                if info.is_dir():
                    cible.mkdir(parents=True, exist_ok=True)
                    continue
                cible.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as source, open(cible, "wb") as sortie:
                    while True:
                        bloc = source.read(65536)
                        if not bloc:
                            break
                        ecrits += len(bloc)
                        if ecrits > LIMITE_OCTETS:  # l'en-tête du zip peut mentir sur la taille
                            raise Refus("zip refusé : taille décompressée supérieure à 200 Mo")
                        sortie.write(bloc)
        except OSError as e:
            raise Refus(f"zip refusé : extraction impossible ({e.strerror or e})") from None
        except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError):
            raise Refus("fichier zip invalide ou corrompu") from None
    return racine_theme(dossier)


def racine_theme(dossier):
    """Dossier du thème : `dossier` s'il a layout/ ; sinon son unique sous-dossier (hors __MACOSX) qui a layout/
    (zip ou dossier extrait dans un dossier du même nom) ; sinon `dossier`."""
    dossier = Path(dossier)
    if (dossier / "layout").is_dir():
        return dossier
    entrees = [p for p in dossier.iterdir() if p.name != "__MACOSX"]  # __MACOSX : ajouté par le Finder de macOS
    if len(entrees) == 1 and entrees[0].is_dir() and (entrees[0] / "layout").is_dir():
        return entrees[0]
    return dossier
