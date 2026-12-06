"""Vérifie qu'aucun chemin protégé n'a changé depuis le commit de tests, puis lance pytest.

Usage : python scripts/verifier.py <commit_tests> [--sans-reseau]
Opère sur le dépôt git du dossier courant.
Codes : 0 pytest vert ; 1 chemin protégé modifié ou pytest rouge ;
2 usage / dépôt invalide / référence qui n'est pas un commit « tests: ».
"""
import argparse
import subprocess
import sys
from pathlib import Path

PROTEGES = ("tests/", "scripts/verifier.py", "pyproject.toml")
PREFIXE_REFERENCE = "tests:"
SORTIE = "resultat-tests.txt"


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def erreur(msg):
    print(f"erreur : {msg}", file=sys.stderr)
    return 2


def main(argv=None):
    ap = argparse.ArgumentParser(prog="verifier.py", description=__doc__.splitlines()[0])
    ap.add_argument("commit_tests", help="commit où les tests ont été figés")
    ap.add_argument("--sans-reseau", action="store_true", help='passe -m "not reseau" à pytest')
    args = ap.parse_args(argv)

    try:
        top = git("rev-parse", "--show-toplevel", cwd=".")
    except FileNotFoundError:
        return erreur("git est introuvable")
    if top.returncode != 0:
        return erreur("le dossier courant n'est pas un dépôt git")
    root = top.stdout.strip()

    ok = git("rev-parse", "--verify", "--quiet", f"{args.commit_tests}^{{commit}}", cwd=root)
    if ok.returncode != 0:
        return erreur(f"commit introuvable : {args.commit_tests}")
    commit = ok.stdout.strip()

    sujet = git("log", "-1", "--format=%s", commit, cwd=root).stdout.strip()
    if not sujet.startswith(PREFIXE_REFERENCE):
        return erreur(f"la référence {commit[:7]} (« {sujet} ») n'est pas un commit « {PREFIXE_REFERENCE} » : "
                      "la référence doit être le dernier commit de tests de la version, pas un commit d'implémentation")

    diff = git("diff", "--name-only", commit, "--", *PROTEGES, cwd=root)
    new = git("ls-files", "--others", "--exclude-standard", "--", *PROTEGES, cwd=root)
    if diff.returncode != 0 or new.returncode != 0:
        return erreur("lecture du dépôt impossible : " + (diff.stderr + new.stderr).strip())
    changed = sorted(set(diff.stdout.split("\n") + new.stdout.split("\n")) - {""})
    if changed:
        print(f"Fichiers protégés modifiés depuis {commit[:7]} :", file=sys.stderr)
        print("\n".join(changed))
        return 1

    cmd = [sys.executable, "-m", "pytest", "-v"]
    if args.sans_reseau:
        cmd += ["-m", "not reseau"]
    proc = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (Path(root) / SORTIE).write_bytes(proc.stdout)
    sys.stdout.flush()
    sys.stdout.buffer.write(proc.stdout)
    sys.stdout.buffer.flush()
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
