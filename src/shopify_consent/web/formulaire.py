"""Décodage de multipart/form-data sans le module cgi (retiré de Python 3.13) : email.parser, sur la requête entière."""
from email import policy
from email.parser import BytesParser


class FormulaireInvalide(ValueError):
    pass


def decoder(corps, content_type):
    """Retourne ({client, boutique, chemin}, zip) ; zip vaut None ou (nom du fichier, octets)."""
    if not content_type or not content_type.lower().lstrip().startswith("multipart/form-data"):
        raise FormulaireInvalide("formulaire multipart/form-data attendu")
    try:
        msg = BytesParser(policy=policy.HTTP).parsebytes(
            b"Content-Type: " + content_type.encode("utf-8", "replace") + b"\r\n\r\n" + corps)
        if not msg.is_multipart():
            raise FormulaireInvalide("corps multipart introuvable")
        champs = {"client": "", "boutique": "", "chemin": ""}
        fichier_zip = None
        for partie in msg.iter_parts():
            nom = partie.get_param("name", header="content-disposition")
            if not isinstance(nom, str):
                continue
            donnees = partie.get_payload(decode=True) or b""
            if nom == "zip":
                nom_fichier = partie.get_filename() or ""
                if nom_fichier or donnees:  # nom vide et fichier vide : aucun fichier choisi
                    fichier_zip = (nom_fichier, donnees)
            elif nom in champs:
                champs[nom] = donnees.decode("utf-8")
    except FormulaireInvalide:
        raise
    except Exception as e:  # corps indécodable
        raise FormulaireInvalide(f"formulaire illisible : {e}") from None
    return champs, fichier_zip
