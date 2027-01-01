r"""
The text of a LaTeX letter, without its commands.

This is no LaTeX: it knows the commands that letters use (``letter``, ``scrlttr2``, ``moderncv``),
the accents, lists and short commands without argument that the author defined. Of any other
command it keeps the argument, since losing a word is worse than an extra one.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

#: Accent commands and the combining character of each.
ACCENTS = {"'": "\u0301", "`": "\u0300", "^": "\u0302", '"': "\u0308", "~": "\u0303",
           "=": "\u0304", ".": "\u0307", "c": "\u0327", "v": "\u030c", "u": "\u0306",
           "H": "\u030b", "k": "\u0328", "r": "\u030a"}

#: Commands that stand for a text.
SIGNS = {"ss": "ß", "oe": "œ", "OE": "Œ", "ae": "æ", "AE": "Æ", "o": "ø", "O": "Ø", "aa": "å",
         "AA": "Å", "l": "ł", "L": "Ł", "i": "i", "j": "j", "euro": "€", "EUR": "€", "dots": "…",
         "ldots": "…", "textendash": "–", "textemdash": "—", "textbackslash": "\\", "LaTeX": "LaTeX",
         "TeX": "TeX", "og": "« ", "fg": " »", "textquoteright": "’", "textbullet": "•", "S": "§",
         "textasciitilde": "~", "quad": " ", "qquad": " ", "newline": "\n", "par": "\n\n",
         "item": "\n- ", "glqq": "„", "grqq": "“", "flqq": "«", "frqq": "»", "textdegree": "°"}

#: Commands whose arguments are no text: layout, files, and the sender's own details.
SILENT = frozenset("""
    address recipient signature name date subject place telephone phone email homepage social
    vspace hspace vskip hskip setlength addtolength includegraphics input include label ref cite
    pagestyle thispagestyle usepackage documentclass color fontsize selectfont setkomavar
    newcommand renewcommand providecommand def makeatletter makeatother enclosure encl cc
    rule selectlanguage definecolor photo title bibliography bibliographystyle fontfamily
    """.split())

#: Of these, only the last argument is a text: ``\href{address}{text}``.
LAST_ONLY = frozenset(("href", "textcolor", "colorbox", "parbox", "foreignlanguage", "raisebox"))


def _group(text: str, at: int, pair: str = "{}") -> tuple[str, int] | None:
    """The content of the braces that open at *at*, or after spaces there, and where they end."""
    while at < len(text) and text[at] in " \t\n":
        at += 1
    if at >= len(text) or text[at] != pair[0]:
        return None
    depth, i = 0, at
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        depth += (text[i] == pair[0]) - (text[i] == pair[1])
        if not depth:
            return text[at + 1:i], i + 1
        i += 1
    return None


def _arguments(text: str, at: int) -> tuple[list[str], int]:
    """Every argument from *at*, and where they end; the optional ones are left out."""
    found = []
    while True:
        # An argument follows at once; what comes after a line break is text.
        if at < len(text) and text[at] == "[" and (option := _group(text, at, "[]")):
            at = option[1]
        elif at < len(text) and text[at] == "{" and (group := _group(text, at)):
            found.append(group[0])
            at = group[1]
        else:
            return found, at


def _expand(source: str) -> str:
    """Replace the commands without argument that the author has defined, e.g. ``\\company``."""
    own = {}
    for m in re.finditer(r"\\(?:(?:re)?newcommand\*?\s*\{?\\([A-Za-z]+)\}?|def\s*\\([A-Za-z]+))(?=\s*\{)",
                         source):
        if group := _group(source, m.end()):
            own[m[1] or m[2]] = group[0]
    for _ in range(3):  # one may use another
        for name, value in own.items():
            source = re.sub(rf"(?<!\\def)(?<!command\{{)(?<!command)\\{name}(?![A-Za-z])(\{{\}}|\\?[ ](?=\S))?",
                            lambda m, v=value: v + (" " if (m[1] or "").endswith(" ") else ""), source)
    return source


def _plain(text: str) -> str:
    """A piece of LaTeX as plain text."""
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c != "\\":
            out.append("" if c in "{}$" else "\u00a0" if c == "~" else c)
            i += 1
            continue
        m = re.match(r"\\([A-Za-z]+\*?|.|\n)", text[i:])
        if not m:
            break
        name, i = m[1].rstrip("*") or m[1], i + m.end()
        if name in ACCENTS and (not name.isalpha() or text[i:i + 1] in ("{", " ")):
            group = _group(text, i) or (text[i:].lstrip()[:1], i + 1 + len(text[i:]) - len(text[i:].lstrip()))
            letter = _plain(group[0])
            out.append(unicodedata.normalize("NFC", letter[:1] + ACCENTS[name]) + letter[1:])
            i = group[1]
        elif name in SIGNS:
            out.append(SIGNS[name])
            i += text[i:i + 2] == "{}" and 2
            if name == "item" and (option := _group(text, i, "[]")) and text[i:i + 1] == "[":
                out.append(_plain(option[0]) + " ")
                i = option[1]
            elif name.isalpha() and name not in ("og", "fg"):
                i += len(text[i:]) - len(text[i:].lstrip(" "))  # spaces after a command do not count
        elif name == "\\":
            out.append("\n")
            i = option[1] if text[i:i + 1] == "[" and (option := _group(text, i, "[]")) else i
        elif name in ("begin", "end"):
            out.append("\n\n" if name == "end" else "")
            i = _arguments(text, i)[1]
        elif name.isalpha():
            found, i = _arguments(text, i)
            if name not in SILENT:
                found = found[-1:] if name in LAST_ONLY else found
                out.append(" ".join(_plain(part) for part in found))
            if not found:
                i += len(text[i:]) - len(text[i:].lstrip(" "))
        else:
            out.append({",": "\u00a0", ";": "\u00a0", " ": " ", "-": "", "/": "", "@": "",
                        "\n": " "}.get(name, name))
    return "".join(out)


def _tidy(text: str) -> str:
    """Typography, and one line for each paragraph."""
    for sign, real in (("---", "—"), ("--", "–"), ("``", "“"), ("''", "”"), ("<<", "«"), (">>", "»")):
        text = text.replace(sign, real)
    blocks = []
    for block in re.split(r"\n\s*\n", text):
        # A single line break in the source is a space, one before an item is not.
        block = re.sub(r"[ \t]*\n[ \t]*(?!- )", " ", block)
        block = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in block.split("\n"))
        if block.strip():
            blocks.append(block.strip())
    return "\n\n".join(blocks)


def read_source(path: Path) -> str:
    """A LaTeX file, with the files that it includes from its own folder."""
    def load(file: Path) -> str:
        data = file.read_bytes()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")
        return re.sub(r"(?<!\\)%.*", "", text)

    def include(m: re.Match) -> str:
        file = path.parent / Path(m[1].strip()).name
        file = file if file.suffix else file.with_suffix(".tex")
        return load(file) if file.is_file() and file.suffix.lower() == ".tex" else ""
    return re.sub(r"\\(?:input|include)\{([^}]*)\}", include, load(path))


def to_text(source: str) -> str:
    r"""The text of a letter.

    With ``\opening`` and ``\closing``, it goes from one to the other, so that addresses are
    left out.

    Examples
    --------
    >>> to_text(r"\begin{document}\opening{Madame,} J'ai \textbf{dix} ann\'ees\closing{Salutations}\end{document}")
    "Madame,\n\nJ'ai dix années\n\nSalutations"
    """
    source = _expand(source)
    if m := re.search(r"\\begin\{document\}", source):
        source = source[m.end():]
    source = source.split(r"\end{document}")[0]
    parts = [source]
    if (m := re.search(r"\\opening(?=\s*\{)", source)) and (opening := _group(source, m.end())):
        body = source[opening[1]:]
        parts = [opening[0], body]
        if (m := re.search(r"\\closing(?=\s*\{)", body)) and (closing := _group(body, m.end())):
            before = body[:m.start()]
            # moderncv wants the closing defined before the text.
            parts = [opening[0], before if _tidy(_breaks(before)) else body[closing[1]:], closing[0]]
    return "\n\n".join(t for part in parts if (t := _tidy(_breaks(part))))


def _breaks(source: str) -> str:
    """Plain text in which a forced line break is not taken for one of the source."""
    return _plain(re.sub(r"\\\\(\*|\[[^\]]*\])?", lambda _: "\n\n", source))
