"""Lance le scanner de boutique, programme installé à part, en arrière-plan et une visite à la fois.

C'est le seul endroit où l'interface provoque un accès au réseau, et seulement à la demande explicite de l'utilisateur.
Le scanner écrit lui-même sa source dans le dossier du rapport ; en code 2 il n'écrit rien et son message est gardé.
"""
import json
import os
import shlex
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from . import stockage, visite

COMMANDE = "scanner-boutique"
PAYS = "FR"
DUREE_MAX = 20 * 60  # secondes ; une visite avec ses quatre scénarios dure 8 à 9 min (estimation)
ABSENT = "scanner-boutique introuvable : installez-le (voir README)"
VARIABLE_BOUTIQUE, VARIABLE_MOT_DE_PASSE = "SCANNER_BOUTIQUE_DEV", "SCANNER_MOT_DE_PASSE"


def decouper(commande):
    """Commande du scanner en liste d'arguments ; un chemin de fichier existant, même avec des espaces, est pris entier."""
    if not isinstance(commande, str):
        return list(commande)
    commande = commande.strip()
    if Path(commande.strip('"')).is_file():
        return [commande.strip('"')]
    try:
        morceaux = shlex.split(commande, posix=os.name != "nt")  # sous Windows, « \ » n'est pas un échappement
    except ValueError:
        return [commande]
    return [m[1:-1] if len(m) > 1 and m[0] == m[-1] == '"' else m for m in morceaux] or [COMMANDE]


@dataclass
class Visite:
    client: str
    boutique: str
    adresse: str
    debut: object
    dossier: Path | None = None  # rapport à compléter, ou None (prospect : le rapport naît de la visite)
    en_cours: bool = True
    message: str = ""  # panne : rien n'a été gardé dans un rapport
    echec: dict | None = None  # visite impossible (code 2)
    a_un_resultat: bool = False  # la page du rapport dit tout


class Visites:
    def __init__(self, donnees, commande, verrou, maintenant):
        self.donnees, self.commande = Path(donnees), decouper(commande or COMMANDE)
        self.verrou, self.maintenant = verrou, maintenant  # verrou : celui des écritures du serveur
        self.courante = None
        self._place = threading.Lock()  # protège `courante`, `_reservee` et `_processus`
        self._reservee = False
        self._processus = None
        self._arret = False

    @property
    def occupee(self):
        return self._reservee

    def reserver(self):
        """Prend la seule place ; False si une visite est déjà en cours."""
        with self._place:
            if self._reservee:
                return False
            self._reservee = True
            return True

    def liberer(self):
        with self._place:
            self._reservee = False

    def demarrer(self, v):
        """Lance la visite `v` ; la place doit être réservée, elle est rendue à la fin."""
        self.courante = v
        threading.Thread(target=self._suivre, args=(v,), daemon=True).start()

    def arreter(self):
        with self._place:
            self._arret = True
            if self._processus is not None:
                self._processus.terminate()

    def _suivre(self, v):
        try:
            self._visiter(v)
        except Exception as e:  # une visite ne doit jamais faire tomber l'interface
            v.message = f"erreur pendant la visite : {type(e).__name__} : {e}"
        finally:
            v.en_cours = False
            self.liberer()

    def _visiter(self, v):
        programme = shutil.which(self.commande[0])
        if programme is None:
            v.message = ABSENT
            return
        travail = stockage.dossier_de_travail(self.donnees) if v.dossier is None else None
        try:
            code, sortie, erreurs = self._executer([programme, *self.commande[1:]], v, travail or v.dossier)
            if self._arret:
                return
            scan = _lire_sortie(sortie)
            if code == 2 and scan and scan["code_sortie"] == 2:
                message = scan["erreurs"][0]
                if visite.panne_du_poste(message):
                    v.message = f"le scanner n'a pas pu démarrer : {message}"
                    return
                self._garder_echec(v, visite.echec(scan))
                return
            if code is None:
                self._garder_echec(v, {"adresse": v.adresse, "pays": PAYS,
                                       "date": self.maintenant().isoformat(timespec="seconds"), "raison": "delai",
                                       "message": f"visite arrêtée après {DUREE_MAX // 60} minutes"})
                return
            entree = stockage.lire_rapport(travail or v.dossier)
            if code not in (0, 1) or entree.rapport is None or entree.dynamique is None:
                derniere = (erreurs.strip().splitlines() or ["aucun message"])[-1].removeprefix("erreur : ")
                v.message = f"le scanner n'a pas rendu de visite (code {code}) : {derniere}"
                return
            if travail is None:
                stockage.oublier_echec(v.dossier)
            else:
                v.dossier = stockage.placer(self.donnees, self.verrou, travail, v.client, v.boutique, v.debut)
            v.a_un_resultat = True
        finally:
            if travail is not None:
                shutil.rmtree(travail, ignore_errors=True)

    def _garder_echec(self, v, echec):
        v.echec = echec
        if v.dossier is not None:
            stockage.garder_echec(v.dossier, echec)
            v.a_un_resultat = True

    def _executer(self, commande, v, dossier):
        """(code ou None si la durée maximale est dépassée, sortie, erreurs)."""
        env = dict(os.environ, PYTHONUTF8="1")
        mot_de_passe = env.pop(VARIABLE_MOT_DE_PASSE, "")
        # --pays=FR et non --pays FR : une valeur saisie qui commence par « - » n'est jamais prise pour une option.
        args = [v.adresse, "--json", f"--pays={PAYS}", f"--rapport={dossier}", f"--client={v.client}",
                f"--boutique={v.boutique}"]
        sienne = env.get(VARIABLE_BOUTIQUE, "").strip().lower()
        if mot_de_passe and sienne and sienne == (urlsplit(v.adresse).hostname or ""):
            env[VARIABLE_MOT_DE_PASSE] = mot_de_passe  # sa boutique de développement, jamais celle d'un client
            args.append("--boutique-protegee")
        with self._place:
            if self._arret:
                return None, b"", ""
            p = self._processus = subprocess.Popen(commande + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                   stderr=subprocess.PIPE, env=env)
        try:
            sortie, erreurs = p.communicate(timeout=DUREE_MAX)
            code = p.returncode
        except subprocess.TimeoutExpired:
            p.kill()
            sortie, erreurs = p.communicate()
            code = None
        finally:
            with self._place:
                self._processus = None
        return code, sortie, erreurs.decode("utf-8", "replace")


def _lire_sortie(sortie):
    try:
        return visite.lire(json.loads(sortie.decode("utf-8")))
    except (ValueError, RecursionError):
        return None
