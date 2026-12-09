"""Tokenizer Liquid minimal : vérifie l'équilibre des blocs, sans rien exécuter."""
import re


class LiquidSyntaxError(Exception):
    pass


BLOCKS = {
    "if", "unless", "case", "for", "capture", "form", "paginate", "tablerow",
    "schema", "style", "javascript", "stylesheet", "comment", "raw",
}
TAG_RE = re.compile(r"\{%-?\s*(\w+)(.*?)-?%\}", re.S)


def _line(text, pos):
    return text.count("\n", 0, pos) + 1


def check_blocks(text):
    """Lève LiquidSyntaxError si un bloc est mal fermé. Gère comment/raw (contenu opaque)."""
    stack = []  # (nom, ligne)
    pos = 0
    while True:
        m = TAG_RE.search(text, pos)
        if not m:
            break
        name, rest = m.group(1), m.group(2)
        pos = m.end()
        if name == "liquid":
            tags, _, open_idx = _scan_liquid_body(rest)
            if open_idx is not None:
                raise LiquidSyntaxError(
                    f"bloc 'comment' non fermé (ligne {_line(text, m.start(2)) + open_idx})")
        else:
            tags = [name]
        for tag in tags:
            if tag in ("comment", "raw"):
                end = re.compile(r"\{%-?\s*end" + tag + r"\s*-?%\}")
                e = end.search(text, pos)
                if not e:
                    raise LiquidSyntaxError(f"bloc '{tag}' non fermé (ligne {_line(text, m.start())})")
                pos = e.end()
                break
            if tag in BLOCKS:
                stack.append((tag, _line(text, m.start())))
            elif tag.startswith("end") and tag[3:] in BLOCKS:
                if not stack:
                    raise LiquidSyntaxError(f"'{tag}' sans ouverture (ligne {_line(text, m.start())})")
                opened, _ = stack[-1]
                if opened != tag[3:]:
                    raise LiquidSyntaxError(
                        f"'{tag}' ligne {_line(text, m.start())} ferme '{opened}' ouvert ligne {stack[-1][1]}")
                stack.pop()
    if stack:
        name, line = stack[-1]
        raise LiquidSyntaxError(f"bloc '{name}' ouvert ligne {line} jamais fermé")


def _scan_liquid_body(body):
    """Parcourt le corps d'une balise {% liquid %} (une instruction par ligne). Retourne
    (tags vivants, plages (début, fin) des lignes comment … endcomment, bornes incluses,
    index de la ligne `comment` la plus externe non fermée ou None). Index relatifs au corps."""
    tags, ranges = [], []
    depth, start = 0, None
    for i, raw in enumerate(body.split("\n")):
        parts = raw.strip().split(None, 1)
        if not parts:
            continue
        tag = parts[0]
        if tag == "comment":
            if depth == 0:
                start = i
            depth += 1
        elif depth:
            if tag == "endcomment":
                depth -= 1
                if depth == 0:
                    ranges.append((start, i))
        else:
            tags.append(tag)
    return tags, ranges, (start if depth else None)


def mask_liquid_comments(text):
    """Remplace par des espaces (offsets et sauts de ligne conservés) les zones comment/raw-comment,
    y compris les comment … endcomment écrits dans une balise {% liquid %}."""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    text = re.sub(r"\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}", blank, text, flags=re.S)

    def blank_in_liquid(m):
        body = m.group(2)
        lines = body.split("\n")
        for a, b in _scan_liquid_body(body)[1]:
            for k in range(a, b + 1):
                lines[k] = re.sub(r"[^\n]", " ", lines[k])
        return m.group(0)[:m.start(2) - m.start()] + "\n".join(lines) + m.group(0)[m.end(2) - m.start():]
    return TAG_RE.sub(lambda m: blank_in_liquid(m) if m.group(1) == "liquid" else m.group(0), text)
