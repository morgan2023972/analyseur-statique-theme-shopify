"""Installe le hook git commit-msg : refuse un message avec un mot-clé de fermeture GitHub suivi d'un numéro d'issue
(scripts/controle_message.py), puis lance scripts/verifier.py pour les commits non « tests: ».

Usage : python scripts/installer_hook.py
Opère sur le dépôt git du dossier courant. Relancer remplace le hook proprement ;
un hook commit-msg étranger est sauvegardé en commit-msg.avant-installation.
Codes : 0 installé ; 2 pas un dépôt git ou installation impossible.
"""
import os
import shlex
import subprocess
import sys
from pathlib import Path

MARQUEUR = "# installe par scripts/installer_hook.py"

HOOK = """#!/bin/sh
{marqueur}
# Refuse un commit non « tests: » si scripts/verifier.py n'est pas vert.
# Contournement interdit par CLAUDE.md : pas de --no-verify.
PY={py}
export PYTHONUTF8=1
if [ ! -x "$PY" ]; then
  echo "interpreteur Python introuvable : $PY" >&2
  echo "relance : python scripts/installer_hook.py" >&2
  exit 1
fi
sujet=$(sed -e '/^#/d' -e '/^[[:space:]]*$/d' "$1" | head -n 1)
# Un message ne ferme jamais d'issue : mot-clé de fermeture suivi d'un numéro réel refusé, quel que soit le préfixe.
controle() {{
  if [ -f scripts/controle_message.py ]; then
    "$PY" scripts/controle_message.py "$1"
  else
    echo "scripts/controle_message.py absent : mots-clés de fermeture non contrôlés" >&2
  fi
}}
case "$sujet" in
  "tests: ajouter "*)
    "$PY" scripts/hook_tests_ajouter.py "$1" || exit $?
    controle "$1"
    exit $? ;;
esac
controle "$1" || exit $?
case "$sujet" in
  tests:*) exit 0 ;;
esac
if ! git diff --quiet; then
  echo "commit refusé : des fichiers suivis ont des modifications non indexees (indexe ou git stash) :" >&2
  git diff --name-only >&2
  exit 1
fi
"$PY" scripts/verifier.py --sans-reseau --rapide
code=$?
if [ "$code" -ne 0 ]; then
  echo "commit refusé par scripts/verifier.py (code $code)." >&2
fi
exit "$code"
"""


def git(*args, cwd="."):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def erreur(msg):
    print(f"erreur : {msg}", file=sys.stderr)
    return 2


def main():
    try:
        top = git("rev-parse", "--show-toplevel")
    except FileNotFoundError:
        return erreur("git est introuvable")
    if top.returncode != 0:
        return erreur("le dossier courant n'est pas un dépôt git")
    root = top.stdout.strip()
    chemin = git("rev-parse", "--git-path", "hooks", cwd=root)
    if chemin.returncode != 0:
        return erreur("dossier des hooks introuvable : " + chemin.stderr.strip())
    dossier = Path(root) / chemin.stdout.strip()  # absolu si git renvoie un chemin absolu
    dossier.mkdir(parents=True, exist_ok=True)
    hook = dossier / "commit-msg"

    # Interpréteur : chemin absolu de celui qui lance l'installateur, avec des « / » pour sh.
    py = shlex.quote(Path(sys.executable).as_posix())
    contenu = HOOK.format(marqueur=MARQUEUR, py=py).encode("utf-8")

    if hook.exists():
        lignes = hook.read_bytes().decode("utf-8", "replace").splitlines()
        if len(lignes) < 2 or lignes[1] != MARQUEUR:
            os.replace(hook, dossier / "commit-msg.avant-installation")
            print("hook existant sauvegardé : commit-msg.avant-installation")

    tmp = dossier / "commit-msg.tmp"
    tmp.write_bytes(contenu)  # octets : LF seuls, un \r casserait sh
    os.chmod(tmp, 0o755)
    os.replace(tmp, hook)
    print(f"hook installé : {hook}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
