"""Mots-clés de fermeture GitHub dans un message de commit (appelé par le hook commit-msg).

Usage : python scripts/controle_message.py <fichier_message>
GitHub ferme une issue quand un commit poussé sur la branche par défaut contient un mot-clé de fermeture (close,
closes, closed, fix, fixes, fixed, resolve, resolves, resolved, sans tenir compte de la casse) suivi de #n ou de
propriétaire/dépôt#n. Le contrôle refuse tout message qui en contient un avec un numéro réel ; les numéros de test
0 et 99999 sont tolérés. Les lignes de commentaire git (« # ... ») ne sont pas lues.
neutraliser(texte) remplace le « # » qui suit un mot-clé par « ＃ » (U+FF03) : c'est ce que le hook applique à la
sortie pytest qu'il recopie dans le message.
Codes : 0 message accepté ; 1 refusé (lignes fautives sur stderr).
"""
import re
import sys
from pathlib import Path

DIESE_PLEINE = "＃"
NUMEROS_DE_TEST = {"0", "99999"}
MOT_CLE = r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b[ \t]*:?[ \t]*(?:[\w.-]+/[\w.-]+)?"
FERMETURE = re.compile(f"({MOT_CLE})#[ \\t]*(\\d+)", re.I)
A_NEUTRALISER = re.compile(f"({MOT_CLE})#(?=[ \\t]*\\d)", re.I)


def neutraliser(texte):
    """« Closes #18 » devient « Closes ＃18 » (dièse pleine chasse) : GitHub ne le lit plus comme une fermeture."""
    return A_NEUTRALISER.sub(lambda m: m.group(1) + DIESE_PLEINE, texte)


def fautes(message):
    """[(numéro de ligne, ligne)] des lignes qui portent un mot-clé de fermeture suivi d'un numéro réel."""
    trouvees = []
    for i, ligne in enumerate(message.splitlines(), 1):
        if ligne.startswith("#"):
            continue  # commentaire git, retiré du message
        if any(m.group(2) not in NUMEROS_DE_TEST for m in FERMETURE.finditer(ligne)):
            trouvees.append((i, ligne))
    return trouvees


def main(argv):
    message = Path(argv[1]).read_text(encoding="utf-8", errors="replace")
    trouvees = fautes(message)
    if not trouvees:
        return 0
    print("commit refusé : le message contient un mot-clé de fermeture suivi d'un numéro d'issue "
          "(GitHub fermerait l'issue au push sur master) :", file=sys.stderr)
    for i, ligne in trouvees:
        print(f"  ligne {i} : {ligne}", file=sys.stderr)
    print("Retire le mot-clé ou le numéro, ou écris un numéro de test (99999 ou 0). "
          "Seul le corps de la PR de l'usine (pr-body.md) porte « Closes #n ».", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
