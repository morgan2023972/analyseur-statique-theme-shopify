from dataclasses import dataclass

CONDITIONNE = "conditionne"
NON_CONDITIONNE = "non_conditionne"
INCONNU = "tiers non identifié"
GOOGLE_NON_IDENTIFIE = "Google (balise non identifiée)"


@dataclass(frozen=True)
class Finding:
    fichier: str
    ligne: int
    url_ou_signature: str
    traceur: str
    statut: str


@dataclass(frozen=True)
class Unanalyzed:
    fichier: str
    raison: str
