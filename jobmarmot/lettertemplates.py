r"""
Templates of cover letters, in Word and in LaTeX.

A template is an ordinary document that holds fields such as ``{{subject}}`` or ``{{body}}``, which
:mod:`jobmarmot.letterfields` explains. :func:`fill_word` and :func:`fill_latex` replace them.
Both follow the same rules:

- A line whose fields are all empty is left out, with the words beside them. Nobody then
  reads "Phone:" without a number. In LaTeX this is a line of the source.
- ``{{body}}`` becomes as many paragraphs as the text has.
- The look of a field is the one of its first character in Word.

JobMarmot has one template of each kind. The user can add others, or change a copy of these two.
They are in :func:`folder`.

A Word file is a ZIP archive with XML inside. It is read with ``xml.dom.minidom`` since
``ElementTree`` renames the namespaces, after which Word calls the file damaged.
"""

from __future__ import annotations

import io
import re
import shutil
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from xml.dom import minidom
from xml.parsers.expat import ExpatError

from . import config
from .i18n import mark, tr
from .letterfields import FIELD, FIELDS, MOST_LINES

#: The template of JobMarmot for LaTeX. The one for Word is made by :func:`builtin_word`.
LATEX_FILE = Path(__file__).resolve().parent / "data" / "letters" / "letter.tex"

#: Kind of template → ending of its file.
SUFFIX: dict[str, str] = {"word": ".docx", "latex": ".tex"}

#: Name of the templates of JobMarmot, which is "" in the settings.
BUILTIN = mark("Modèle de JobMarmot")

#: Largest template, in bytes. One with a photo has some hundred kilobytes.
LARGEST = 20_000_000


@dataclass(frozen=True)
class Template:
    """A template.

    Parameters
    ----------
    kind : str
        ``"word"`` or ``"latex"``.
    name : str
        Its name in the list, "" for the one of JobMarmot.
    path : pathlib.Path or None
        Its file; None for the Word template of JobMarmot.
    """

    kind: str
    name: str
    path: Path | None

    @property
    def label(self) -> str:
        """The name for the user."""
        return self.name or tr(BUILTIN)

    def read(self) -> bytes:
        """The content of the file."""
        return self.path.read_bytes() if self.path else builtin_word()


def folder() -> Path:
    """Where the templates of the user are, each in a folder of its own."""
    return config.config_dir() / "letter-templates"


def available(kind: str) -> list[Template]:
    """The templates of one kind, the one of JobMarmot first."""
    own = []
    if folder().is_dir():
        own = [Template(kind, path.stem, path) for path in sorted(
            folder().glob(f"*/*{SUFFIX[kind]}"), key=lambda p: p.stem.casefold())
               # Word leaves "~$name.docx" beside an open file, and LaTeX files may come in several.
               if path.stem == path.parent.name]
    return [Template(kind, "", LATEX_FILE if kind == "latex" else None), *own]


def chosen(kind: str, name: str) -> Template:
    """The template of this name, or the one of JobMarmot if it is gone."""
    found = available(kind)
    return next((t for t in found if t.name == name), found[0])


def remove(template: Template) -> None:
    """Delete a template of the user, with the files copied along."""
    if template.name and template.path and template.path.parent.parent == folder():
        shutil.rmtree(template.path.parent)


@dataclass
class Added:
    """What :func:`add` has done.

    Attributes
    ----------
    template : Template
        The new template.
    unknown : list of str
        Names in double braces that are no fields. They stay in the letter as they are.
    """

    template: Template
    unknown: list[str]


def _free_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*{}#%$~^&\x00-\x1f]+', " ", name).strip(" .")[:80] or "Modèle"
    found, n = name, 2
    while (folder() / found).exists():
        found, n = f"{name} {n}", n + 1
    return found


def add(path: Path, name: str = "") -> Added:
    """Copy a template of the user.

    Parameters
    ----------
    path : pathlib.Path
        A Word file (``.docx`` or ``.dotx``) or a LaTeX file, with fields. At least
        ``{{body}}`` is needed.
    name : str, optional
        Name in the list; by default the one of the file.

    Raises
    ------
    ValueError
        If it is no usable template; the message is for the user.
    OSError
        If it cannot be read or copied.
    """
    suffix = path.suffix.lower()
    if suffix not in (".docx", ".dotx", ".tex"):
        raise ValueError(tr("{name}: un modèle est un fichier Word (.docx, .dotx) ou LaTeX (.tex).").format(
            name=path.name))
    if path.stat().st_size > LARGEST:
        raise ValueError(tr("{name}: ce fichier est trop grand.").format(name=path.name))
    companions = []
    if suffix == ".tex":
        kind, text = "latex", decoded(path.read_bytes())
        names = _names(_without_comments(text))
        data = text.encode("utf-8")
        companions = _companions(text, path.parent)
    else:
        kind = "word"
        try:
            data, names = _prepare_word(path.read_bytes())
        except (zipfile.BadZipFile, KeyError, ExpatError) as exc:
            raise ValueError(tr("{name}: lecture impossible. {error}").format(
                name=path.name, error=exc)) from exc
    if "body" not in names:
        raise ValueError(tr("{name}: il manque le champ {field}, qui reçoit le texte de la lettre. "
                            "Ajoutez-le dans votre fichier, ou partez d'une copie du modèle de JobMarmot.").format(
                                name=path.name, field="{{body}}"))
    name = _free_name(name or path.stem)
    target = folder() / name
    target.mkdir(parents=True)
    (target / f"{name}{SUFFIX[kind]}").write_bytes(data)
    for file in companions:
        copy = target / file.relative_to(path.parent)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, copy)
    return Added(Template(kind, name, target / f"{name}{SUFFIX[kind]}"),
                 [n for n in names if not _is_field(n)])


def duplicate(template: Template) -> Template:
    """A copy of the template of JobMarmot, which the user can change."""
    name = _free_name(tr("Mon modèle"))
    path = folder() / name / f"{name}{SUFFIX[template.kind]}"
    path.parent.mkdir(parents=True)
    path.write_bytes(template.read())
    return Template(template.kind, name, path)


def _is_field(name: str) -> bool:
    return name in FIELDS or bool(re.fullmatch(rf"(?:recipient|sender)[1-{MOST_LINES}]", name))


def _names(text: str) -> list[str]:
    """The names in double braces, each once."""
    return list(dict.fromkeys(m[1] for m in FIELD.finditer(text)))


# ── LaTeX ─────────────────────────────────────────────────────────────

#: Signs that LaTeX would take for commands, or that not every font has.
_SPECIAL = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
    "%": r"\%", "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
    # After "\\", a bracket would be taken for a distance and a star for a part of the command.
    "[": "{[}", "]": "{]}", "*": "{*}", "<": r"\textless{}", ">": r"\textgreater{}",
    "\u00a0": "~", "\u202f": r"\,", "\u2009": r"\,", "\u00ad": r"\-", "\u2011": r"\mbox{-}",
    "€": r"\texteuro{}", "…": r"\dots{}", "•": r"\textbullet{}", "\u200b": "", "\ufeff": "",
    **{chr(0x2080 + n): rf"\textsubscript{{{n}}}" for n in range(10)},
    **{sign: rf"\textsuperscript{{{n}}}" for n, sign in enumerate("⁰¹²³⁴⁵⁶⁷⁸⁹")}}


def escape(text: str) -> str:
    r"""A text as LaTeX prints it unchanged.

    Examples
    --------
    >>> escape("R&D, 80 %: JRQ$540_1")
    'R\\&D, 80 \\%: JRQ\\$540\\_1'
    """
    out = "".join(_SPECIAL.get(c, c) for c in text)
    # A long address runs over the margin if it cannot be broken. French also puts a space before
    # a colon and a question mark, unless they are only characters.
    return re.sub(r"https?://\S+", lambda m: re.sub(
        r"(?<=[^/:])([/=])", r"\1\\allowbreak{}", re.sub(
            "[:;!?]", lambda sign: rf"\string{sign[0]}", m[0])), out)


def _latex_value(text: str) -> str:
    """A value with its paragraphs, and a forced break for each single line break."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return "\n\n".join(" \\\\\n".join(escape(line.strip()) for line in p.split("\n") if line.strip())
                       for p in paragraphs)


def fill_latex(source: str, values: dict[str, str]) -> str:
    r"""Fill in a LaTeX template.

    Parameters
    ----------
    source : str
        The template. Lines that begin with ``%`` stay as they are.
    values : dict of str to str
        From :func:`jobmarmot.letterfields.values`.

    Examples
    --------
    >>> fill_latex("\\textbf{{{company}}}\nTel. {{sender_phone}}\n{{body}}",
    ...            {"company": "A & B", "sender_phone": "", "body": "x"})
    '\\textbf{A \\& B}\nx'
    """
    out = []
    for line in source.replace("\r\n", "\n").split("\n"):
        names = [] if line.lstrip().startswith("%") else [
            m[1] for m in FIELD.finditer(line) if m[1] in values]
        if names and not any(values[name] for name in names):
            continue
        if names:
            line = FIELD.sub(lambda m: _latex_value(values[m[1]]) if m[1] in values else m[0], line)
        out.append(line)
    return "\n".join(out)


def decoded(data: bytes) -> str:
    """The text of a LaTeX file, which is UTF-8 or, if it is old, Windows-1252."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _without_comments(text: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", text)


def _companions(source: str, home: Path) -> list[Path]:
    """The files beside a LaTeX file that it uses: pictures, classes and packages."""
    endings = {"includegraphics": ("", ".pdf", ".png", ".jpg", ".jpeg"), "documentclass": (".cls",),
               "LoadClass": (".cls",), "usepackage": (".sty",), "RequirePackage": (".sty",),
               "input": ("", ".tex"), "include": (".tex",)}
    found: dict[Path, None] = {}
    waiting = [source]
    while waiting:
        for command, names in re.findall(
                rf"\\({'|'.join(endings)})\*?\s*(?:\[[^\]]*\])?\s*\{{([^}}]*)\}}",
                _without_comments(waiting.pop())):
            for name in names.split(","):
                # Nothing is taken from outside the folder, such as "../other/file".
                if not name.strip() or ".." in name or Path(name.strip()).is_absolute():
                    continue
                file = next((f for end in endings[command]
                             if (f := home / (name.strip() + end)).is_file()), None)
                if file and file not in found:
                    found[file] = None
                    if file.suffix.lower() in (".tex", ".cls", ".sty"):
                        waiting.append(decoded(file.read_bytes()))
    return list(found)


def companions(template: Template) -> list[Path]:
    """The files that were copied with a template."""
    if not template.name or not template.path:
        return []
    return [f for f in template.path.parent.rglob("*") if f.is_file() and f != template.path
            and not f.name.startswith("~$")]


# ── Word: the text of a paragraph ─────────────────────────────────────

def _pieces(paragraph) -> list:
    """The elements that hold the text of a paragraph, without those of a text box inside it."""
    found = []

    def walk(node):
        for child in node.childNodes:
            tag = getattr(child, "tagName", "")
            if tag in ("w:t", "w:tab", "w:br", "w:cr"):
                found.append(child)
            elif tag not in ("w:p", "w:pPr", "w:rPr", "w:del"):
                walk(child)
    walk(paragraph)
    return found


def _piece_text(piece) -> str:
    if piece.tagName == "w:t":
        return "".join(n.data for n in piece.childNodes if n.nodeType == n.TEXT_NODE)
    return "\t" if piece.tagName == "w:tab" else "\n"


def _text(paragraph) -> str:
    """Its text. A tab and a line break count as one character each."""
    return "".join(map(_piece_text, _pieces(paragraph)))


def _write(piece, text: str) -> None:
    """Change the text of a ``w:t``. Line breaks become elements of their own after it."""
    doc = piece.ownerDocument
    while piece.firstChild:
        piece.removeChild(piece.firstChild)
    lines = text.split("\n")
    piece.appendChild(doc.createTextNode(lines[0]))
    piece.setAttribute("xml:space", "preserve")
    after = piece.nextSibling
    for line in lines[1:]:
        more = doc.createElement("w:t")
        more.setAttribute("xml:space", "preserve")
        more.appendChild(doc.createTextNode(line))
        for new in (doc.createElement("w:br"), more):
            piece.parentNode.insertBefore(new, after)


def _replace(paragraph, start: int, end: int, text: str) -> None:
    """Replace characters of :func:`_text`. The new ones look like the first one replaced."""
    at, written = 0, False
    for piece in _pieces(paragraph):
        old = _piece_text(piece)
        first, last = max(start - at, 0), min(end - at, len(old))
        at += len(old)
        if first >= last:
            continue
        if piece.tagName != "w:t":
            piece.parentNode.removeChild(piece)
        elif written:
            _write(piece, old[:first] + old[last:])
        else:
            _write(piece, old[:first] + text + old[last:])
            written = True


def _paragraphs_of(doc) -> list:
    return list(doc.getElementsByTagName("w:p"))


def _clone(paragraph):
    """A copy of a paragraph, without the identities that Word wants to be unique."""
    copy = paragraph.cloneNode(True)
    for node in [copy, *copy.getElementsByTagName("*")]:
        for name in ("w14:paraId", "w14:textId"):
            if node.hasAttribute(name):
                node.removeAttribute(name)
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for node in list(copy.getElementsByTagName(tag)):
            node.parentNode.removeChild(node)
    return copy


def _child(node, tag: str):
    return next((c for c in node.childNodes if getattr(c, "tagName", "") == tag), None)


def _spacing(paragraph):
    look = _child(paragraph, "w:pPr")
    return _child(look, "w:spacing") if look else None


def _leave_out(paragraph) -> None:
    """Remove a line. Where a paragraph has to stay, only its text goes."""
    parent = paragraph.parentNode
    look = _child(paragraph, "w:pPr")
    alone = sum(getattr(c, "tagName", "") == "w:p" for c in parent.childNodes) == 1
    if alone or look and _child(look, "w:sectPr"):
        _replace(paragraph, 0, len(_text(paragraph)), "")
        return
    # The last line of an address has the space below the block, which then goes to the one before.
    before = paragraph.previousSibling
    space, older = _spacing(paragraph), None
    if before is not None and getattr(before, "tagName", "") == "w:p":
        older = _spacing(before)
    if space and older and space.hasAttribute("w:after"):
        older.setAttribute("w:after", space.getAttribute("w:after"))
    elif space and space.hasAttribute("w:after") and before is not None \
            and getattr(before, "tagName", "") == "w:p" and (old := _child(before, "w:pPr")):
        # The order of these elements is fixed: the space stands before these.
        later = ("w:ind", "w:contextualSpacing", "w:mirrorIndents", "w:jc", "w:textAlignment",
                 "w:outlineLvl", "w:rPr", "w:sectPr")
        old.insertBefore(space.cloneNode(True), next(
            (c for c in old.childNodes if getattr(c, "tagName", "") in later), None))
    parent.removeChild(paragraph)


# ── Word: filling in ──────────────────────────────────────────────────

#: Longest text beside an empty field that goes with it. More is a sentence, which stays.
_LABEL = 40


def _fill_paragraph(paragraph, values: dict[str, str]) -> None:
    text = _text(paragraph)
    found = [m for m in FIELD.finditer(text) if m[1] in values]
    if not found:
        return
    if text.strip() == found[0][0] and found[0][1] == "body" and values["body"]:
        for part in re.split(r"\n\s*\n", values["body"]):
            copy = _clone(paragraph)
            paragraph.parentNode.insertBefore(copy, paragraph)
            _replace(copy, 0, len(text), part.strip().replace("\t", " "))
        paragraph.parentNode.removeChild(paragraph)
        return
    if not any(values[m[1]] for m in found):
        # Beside a tab there may be another column, which does not belong to the field.
        other = any(cell.strip() and not FIELD.search(cell) for cell in text.split("\t"))
        if not other and len(FIELD.sub("", text).strip()) <= _LABEL:
            _leave_out(paragraph)
            return
    for m in reversed(found):
        _replace(paragraph, m.start(), m.end(), values[m[1]].replace("\t", " "))


#: Parts of a Word file that hold text of the letter.
_TEXT_PARTS = re.compile(r"word/(?:document|header\d*|footer\d*|footnotes)\.xml")


def _rewrite(data: bytes, change: Callable[[str, bytes], bytes]) -> bytes:
    """A copy of a ZIP archive in which *change* gives the content of each file."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as old, \
            zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new:
        for entry in old.infolist():
            new.writestr(entry.filename, change(entry.filename, old.read(entry)))
    return out.getvalue()


def _xml(doc) -> bytes:
    return doc.toxml(encoding="UTF-8")


def fill_word(data: bytes, values: dict[str, str]) -> bytes:
    """Fill in a Word template.

    Parameters
    ----------
    data : bytes
        The ``.docx`` file.
    values : dict of str to str
        From :func:`jobmarmot.letterfields.values`.

    Returns
    -------
    bytes
        The letter, a ``.docx`` file.
    """
    # XML allows none of these, and a text pasted from a PDF may hold them.
    values = {k: re.sub(r"[\x00-\x08\x0b-\x1f]", "", v) for k, v in values.items()}

    def change(name: str, content: bytes) -> bytes:
        if not _TEXT_PARTS.fullmatch(name):
            return content
        doc = minidom.parseString(content)
        for paragraph in _paragraphs_of(doc):
            _fill_paragraph(paragraph, values)
        return _xml(doc)
    return _rewrite(data, change)


# ── Word: a template of the user ───────────────────────────────────────

def _accept_changes(doc) -> None:
    """Accept the tracked changes and drop the comments, which no employer should receive."""
    for tag in ("w:del", "w:moveFrom", "w:rPrChange", "w:pPrChange", "w:sectPrChange",
                "w:commentRangeStart", "w:commentRangeEnd", "w:commentReference",
                "w:moveFromRangeStart", "w:moveFromRangeEnd", "w:moveToRangeStart",
                "w:moveToRangeEnd"):
        for node in list(doc.getElementsByTagName(tag)):
            if node.parentNode:
                node.parentNode.removeChild(node)
    for tag in ("w:ins", "w:moveTo"):
        for node in list(doc.getElementsByTagName(tag)):
            while node.firstChild:
                node.parentNode.insertBefore(node.firstChild, node)
            node.parentNode.removeChild(node)


def _prepare_word(data: bytes) -> tuple[bytes, list[str]]:
    """A Word file as it is kept, and the names in double braces that it holds."""
    names: list[str] = []
    with zipfile.ZipFile(io.BytesIO(data)) as file:
        docs = {name: minidom.parseString(file.read(name)) for name in file.namelist()
                if _TEXT_PARTS.fullmatch(name)}
    for doc in docs.values():
        _accept_changes(doc)
        names += _names("\n".join(map(_text, _paragraphs_of(doc))))

    def change(name: str, content: bytes) -> bytes:
        if name in docs:
            return _xml(docs[name])
        if name == "[Content_Types].xml":  # a .dotx is the same file with another type
            return content.replace(b"wordprocessingml.template.main+xml",
                                   b"wordprocessingml.document.main+xml")
        if re.fullmatch(r"word/(?:comments\w*|people)\.xml", name):
            doc = minidom.parseString(content)
            while doc.documentElement.firstChild:
                doc.documentElement.removeChild(doc.documentElement.firstChild)
            return _xml(doc)
        return content
    return _rewrite(data, change), list(dict.fromkeys(names))


# ── The Word template of JobMarmot ────────────────────────────────────

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


def builtin_word() -> bytes:
    """The Word template of JobMarmot: recipient on the left, sender on the right.

    It is made here rather than shipped, so that its content can be read and reviewed. It has the
    same layout as ``data/letters/letter.tex``. Word takes another font if EB Garamond is not
    installed.
    """
    def line(text: str, bold: bool = False, after: int = 0, right: bool = False,
             columns: bool = False) -> str:
        look = ('<w:tabs><w:tab w:val="right" w:pos="8789"/></w:tabs>' if columns else "") + (
            f'<w:spacing w:after="{after}"/><w:ind w:left="284" w:right="237"/>') + (
                '<w:jc w:val="right"/>' if right else "")
        run = "<w:rPr><w:b/></w:rPr>" if bold else ""
        cells = "<w:tab/>".join(f"<w:t>{cell}</w:t>" for cell in text.split("\t"))
        return f"<w:p><w:pPr>{look}</w:pPr><w:r>{run}{cells}</w:r></w:p>"
    content = [line("{{attention}}\t{{sender1}}", bold=True, columns=True)]
    content += [line(f"{{{{recipient{n}}}}}\t{{{{sender{n + 1}}}}}", columns=True,
                     after=240 if n == MOST_LINES - 1 else 0) for n in range(1, MOST_LINES)]
    content += [line("{{reference}}", bold=True), line("{{post_link}}"),
                line("{{subject}}", bold=True, after=240), line("{{salutation}}", after=240),
                line("{{body}}", after=240), line("{{place_date}}", after=240),
                line("{{sender_name}}", right=True)]
    fonts = 'w:ascii="EB Garamond" w:hAnsi="EB Garamond" w:cs="EB Garamond"'
    files = {
        "[Content_Types].xml":
            f'<Types xmlns="{_PACKAGE}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
            'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            + "".join(f'<Override PartName="/word/{part}.xml" ContentType="application/vnd.'
                      f'openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>'
                      for part, kind in (("document", "document.main"), ("styles", "styles")))
            + "</Types>",
        "_rels/.rels":
            f'<Relationships xmlns="{_PACKAGE}/relationships"><Relationship Id="rId1" '
            f'Type="{_OFFICE}/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels":
            f'<Relationships xmlns="{_PACKAGE}/relationships"><Relationship Id="rId1" '
            f'Type="{_OFFICE}/styles" Target="styles.xml"/></Relationships>',
        "word/styles.xml":
            f'<w:styles xmlns:w="{_W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts {fonts}/>'
            '<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault/>'
            '</w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
            '<w:name w:val="Normal"/></w:style></w:styles>',
        "word/document.xml":
            f'<w:document xmlns:w="{_W}"><w:body>{"".join(content)}<w:sectPr>'
            '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
            'w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body>'
            "</w:document>"}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as file:
        for name, text in files.items():
            file.writestr(name, _HEAD + text)
    return out.getvalue()
