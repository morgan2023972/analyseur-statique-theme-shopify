from dataclasses import dataclass

CONDITIONNE = "conditionne"
NON_CONDITIONNE = "non_conditionne"
INCONNU = "tiers non identifié"
GOOGLE_NON_IDENTIFIE = "Google (balise non identifiée)"
GOOGLE_ADS = "Google Ads"
BIBLIOTHEQUE = "bibliothèque (CDN public)"
CMP_COOKIEBOT = "CMP (Cookiebot)"
CMP_ONETRUST = "CMP (OneTrust)"
CMPS = frozenset({CMP_COOKIEBOT, CMP_ONETRUST})  # script de la CMP elle-même : listé, hors code 1
APP_CMP = "app_cmp_a_verifier"


@dataclass(frozen=True)
class Finding:
    fichier: str
    ligne: int
    url_ou_signature: str
    traceur: str
    statut: str
    condition: str | None = None  # APP_CMP si le statut vient d'une app de bannière cookies

    def as_json(self):
        d = {"fichier": self.fichier, "ligne": self.ligne, "url_ou_signature": self.url_ou_signature,
             "traceur": self.traceur, "statut": self.statut}
        if self.condition is not None:
            d["condition"] = self.condition
        return d


@dataclass(frozen=True)
class Unanalyzed:
    fichier: str
    raison: str
