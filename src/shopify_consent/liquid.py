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
            tags = _liquid_tag_lines(rest, _line(text, m.start()))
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


def _liquid_tag_lines(body, line):
    """Tags d'une balise {% liquid %}, un par ligne (premier mot). Les zones `comment` … `endcomment`
    (syntaxe sans {% %}, fermée dans la même balise) sont sautées ; non fermées : LiquidSyntaxError."""
    out = []
    depth = 0
    for raw in body.splitlines():
        parts = raw.strip().split(None, 1)
        if not parts:
            continue
        tag = parts[0]
        if tag == "comment":
            depth += 1
        elif depth:
            if tag == "endcomment":
                depth -= 1
        else:
            out.append(tag)
    if depth:
        raise LiquidSyntaxError(f"bloc 'comment' non fermé (ligne {line})")
    return out


def mask_liquid_comments(text):
    """Remplace par des espaces (offsets et sauts de ligne conservés) les zones comment/raw-comment."""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    return re.sub(r"\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}", blank, text, flags=re.S)
