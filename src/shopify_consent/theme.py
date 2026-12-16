"""Validation du dossier thème et lecture des fichiers .liquid."""
from pathlib import Path

DIRS = ("layout", "sections", "snippets", "templates")


class ThemeError(Exception):
    pass


def collect(root):
    root = Path(root)
    if not root.exists():
        raise ThemeError(f"le chemin n'existe pas : {root}")
    if not root.is_dir():
        raise ThemeError(f"le chemin n'est pas un dossier : {root}")
    files = []
    for d in DIRS:
        base = root / d
        if base.is_dir():
            files.extend(p for p in base.rglob("*.liquid") if p.is_file())
    files.sort(key=lambda p: p.relative_to(root).as_posix())
    if not files:
        raise ThemeError("aucun fichier .liquid trouvé dans layout/, sections/, snippets/, templates/")
    if not (root / "layout" / "theme.liquid").is_file():
        raise ThemeError("ce n'est pas un thème Shopify : layout/theme.liquid est introuvable")
    return files


def collect_assets(root):
    """Fichiers JavaScript du thème : assets/*.js et assets/*.js.liquid (non récursif, rien d'autre)."""
    base = Path(root) / "assets"
    if not base.is_dir():
        return []
    files = [p for p in base.iterdir() if p.is_file() and p.name.lower().endswith((".js", ".js.liquid"))]
    files.sort(key=lambda p: p.relative_to(root).as_posix())
    return files


def is_liquid_asset(path):
    return Path(path).name.lower().endswith(".liquid")


def rel(root, path):
    return Path(path).relative_to(root).as_posix()
