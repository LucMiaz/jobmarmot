"""
Read the cover letters of a "Postulations" folder and link them to tracker rows.

Each letter is a Word file (``.docx``) or, when no Word twin exists, a PDF. The
recipient block, the reference line, the subject line and the place-and-date
line are parsed into a :class:`CoverLetter`. The letters are then matched to
the rows of the tracking workbook (one letter per row at most) to fill the
contact person, the employer's address, the job reference (e.g. the federal
``JRQ$540-12345``) and the application date.

Layout conventions recognised
-----------------------------
The header is a two-column block separated by a tab: the sender on one side,
the recipient on the other, the recipient side starting with
"À l'attention de :", "To the attention of:" or "z. Hd.". Either side may be
on the left. Below it come "Référence :" / "Reference:" and
"Concerne :" / "Subject:" / "Betreff:" lines, the salutation and the body.
The date is read, in this order of preference, from

1. the place-and-date line ("Fribourg, le 15 mars 2025",
   "Fribourg, 15 March 2025", "Freiburg, 15. März 2025");
2. the ``YYYYMMDD_`` prefix of the file name;
3. the file's modification time.

Matching
--------
A letter and a row are compared on the employer and on the job title. The
employer score is 1 when both names map to the same entry of
:data:`EMPLOYER_ALIASES` (e.g. "OFROU" and "Federal Roads Office"), and the
word overlap otherwise. The title score is the larger of the character
similarity and the Dice coefficient of the title words. A reference found in
the row's text settles the match on its own.

Public functions
----------------
:func:`scan_folder`, :func:`read_letter`, :func:`match_letters`,
:func:`fill_from_letter`, :func:`is_junk_location`.

Only the standard library and ``pypdf`` (already needed for the form) are used.
"""

from __future__ import annotations

import datetime as dt
import difflib
import html
import re
import unicodedata
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .i18n import mark

# ── Vocabulary ────────────────────────────────────────────────────────

#: Month names in French, English and German, mapped to their number.
MONTHS: dict[str, int] = {
    **{m: i for i, m in enumerate(
        ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout",
         "septembre", "octobre", "novembre", "decembre"], start=1)},
    **{m: i for i, m in enumerate(
        ["january", "february", "march", "april", "may", "june", "july", "august",
         "september", "october", "november", "december"], start=1)},
    **{m: i for i, m in enumerate(
        ["januar", "februar", "marz", "april", "mai", "juni", "juli", "august",
         "september", "oktober", "november", "dezember"], start=1)},
}

#: Swiss public employers that appear under several names (French, German,
#: English, acronyms). Each tuple is one employer, sorted by its first name
#: within federal offices, universities and institutes, then hospitals. The
#: Swiss Health Observatory shares the entry of the FSO, which hosts it and
#: posts its jobs. Acronyms that are also common words (ARE, BAR) are left out,
#: since an acronym matches any whole word of a name.
EMPLOYER_ALIASES: tuple[tuple[str, ...], ...] = (
    ("afc", "estv", "administration federale des contributions",
     "federal tax administration", "eidg. steuerverwaltung"),
    ("armasuisse", "office federal de l'armement", "bundesamt fur rustung"),
    ("fedlex", "chancellerie federale", "federal chancellery", "bundeskanzlei"),
    ("fedpol", "office federal de la police", "federal office of police"),
    ("meteosuisse", "meteoswiss", "meteoschweiz"),
    ("ofac", "foca", "bazl", "office federal de l'aviation civile",
     "federal office of civil aviation", "bundesamt fur zivilluftfahrt"),
    ("ofag", "foag", "blw", "office federal de l'agriculture",
     "federal office for agriculture", "bundesamt fur landwirtschaft"),
    ("ofas", "fsio", "bsv", "office federal des assurances sociales",
     "federal social insurance office", "bundesamt fur sozialversicherungen"),
    ("ofc", "foc", "office federal de la culture", "federal office of culture",
     "bundesamt fur kultur"),
    ("ofcom", "bakom", "office federal de la communication",
     "federal office of communications", "bundesamt fur kommunikation"),
    ("ofen", "sfoe", "bfe", "office federal de l'energie",
     "swiss federal office of energy", "bundesamt fur energie"),
    ("ofev", "foen", "bafu", "office federal de l'environnement",
     "federal office for the environment", "bundesamt fur umwelt"),
    ("ofj", "foj", "office federal de la justice", "federal office of justice",
     "bundesamt fur justiz"),
    ("ofpp", "focp", "babs", "office federal de la protection de la population",
     "federal office for civil protection", "bundesamt fur bevolkerungsschutz"),
    ("ofrou", "fedro", "astra", "office federal des routes", "federal roads office",
     "bundesamt fur strassen"),
    ("ofs", "fso", "bfs", "office federal de la statistique",
     "federal statistical office", "bundesamt fur statistik", "obsan",
     "observatoire suisse de la sante", "swiss health observatory"),
    ("ofsp", "foph", "bag", "office federal de la sante publique",
     "federal office of public health", "bundesamt fur gesundheit"),
    ("oft", "fot", "bav", "office federal des transports", "federal office of transport",
     "bundesamt fur verkehr"),
    ("osav", "fsvo", "blv", "federal food safety and veterinary office",
     "office federal de la securite alimentaire", "bundesamt fur lebensmittelsicherheit"),
    ("seco", "secretariat d'etat a l'economie", "state secretariat for economic affairs",
     "staatssekretariat fur wirtschaft"),
    ("sem", "secretariat d'etat aux migrations", "state secretariat for migration",
     "staatssekretariat fur migration"),
    ("swisstopo", "office federal de topographie", "federal office of topography",
     "bundesamt fur landestopografie"),

    ("agroscope",),
    ("bfh", "haute ecole specialisee bernoise", "berner fachhochschule",
     "bern university of applied sciences"),
    ("eawag", "institut federal suisse des sciences et technologies de l'eau"),
    ("empa", "eidg. materialprufungs"),
    ("epfl", "ecole polytechnique federale de lausanne"),
    ("ethz", "eth zurich", "ecole polytechnique federale de zurich"),
    ("fhnw", "university of applied sciences and arts northwestern switzerland",
     "fachhochschule nordwestschweiz"),
    ("hes-so", "haute ecole specialisee de suisse occidentale"),
    ("ost", "ostschweizer fachhochschule", "eastern switzerland university of applied sciences"),
    ("psi", "paul scherrer institut", "institut paul scherrer"),
    ("sib", "swiss institute of bioinformatics", "institut suisse de bioinformatique"),
    ("slf", "institut pour l'etude de la neige et des avalanches",
     "institut fur schnee- und lawinenforschung"),
    ("supsi", "scuola universitaria professionale della svizzera italiana"),
    ("vogelwarte", "station ornithologique suisse", "swiss ornithological institute"),
    ("wsl", "institut federal de recherches wsl", "eidg. forschungsanstalt wsl"),
    ("zhaw", "zurcher hochschule fur angewandte wissenschaften",
     "zurich university of applied sciences"),

    ("chuv", "centre hospitalier universitaire vaudois", "lausanne university hospital"),
    ("hug", "hopitaux universitaires de geneve", "geneva university hospitals"),
    ("insel", "inselspital", "insel gruppe", "bern university hospital"),
    ("kispi", "universitats-kinderspital zurich", "university children's hospital zurich"),
    ("ukbb", "university children's hospital basel", "universitats-kinderspital beider basel"),
    ("usb", "university hospital basel", "universitatsspital basel",
     "hopital universitaire de bale"),
    ("usz", "universitatsspital zurich", "university hospital zurich"),
)

#: Words that mark a line of the recipient block as an organisation.
_ORG_WORDS = re.compile(
    r"\b(office|bundesamt|amt|universit\w*|hochschule|school|ecole|institut\w*|"
    r"hospital|spital|hopital|observatoire|observatory|fondation|foundation|stiftung|"
    r"station|museum|musee|canton|kanton|ville|stadt|commune|gemeinde|departement|"
    r"service|sa|ag|gmbh|sarl|ltd|inc|plc|eth|epfl)\b", re.I)

#: Courtesy titles that start a person's name.
_PERSON = re.compile(r"^(mme|mmes|m\.|mr\.?|mrs\.?|ms\.?|frau|herr|dr\.?|prof\.?|madame|monsieur)\s",
                     re.I)

#: Swiss postcode line, e.g. "3003 Berne" or "CH-7000 Coire".
_POSTCODE = re.compile(r"^(?:CH-)?\d{4}\s+\S")

#: Federal job reference as printed on jobs.admin.ch, e.g. "JRQ$540-12345".
_JRQ = re.compile(r"JRQ\s*\$?\s*-?\s*(\d{3})\s*-\s*(\d{4,6})", re.I)

#: Recipient-side labels that open the address block.
_ATTENTION = re.compile(r"^(à|a)\s+l.attention\s+de|^to\s+the\s+attention\s+of|^z\.\s*hd\.|"
                        r"^zuhanden|^attn", re.I)

#: Subject line and the phrases that precede the job title in it.
_SUBJECT = re.compile(r"^(concerne|objet|subject|re|betreff)\s*:\s*", re.I)
_TITLE_LEAD = re.compile(
    r"^(postulation|candidature|application|bewerbung)\s*"
    r"(au poste de|pour le poste de|comme|en tant que|for the position of|for the role of|"
    r"as|als|für die stelle als|für die stelle|um die stelle als)?\s*", re.I)

#: Reference line ("Référence : …", "Reference: …", "Ref.: …").
_REFERENCE = re.compile(r"^(r[ée]f[ée]rence|reference|ref\.?|referenz|kennziffer)\s*:\s*(.+)$", re.I)

#: Words of a LinkedIn "location" that is really page debris (another job's
#: title, a "See more jobs" link, a workload). The Job Tracker extension
#: sometimes reads the wrong element of the page.
_JUNK_LOCATION = re.compile(
    r"%|\||see more|jobs like|\(m/w/d\)|\(w/m/d\)|\(f/m/d\)|\(h/f|engineer|scientist|"
    r"analyst|researcher|specialist|manager|developer|lead\b|expert|leader|postdoc|"
    r"consultant|officer|assistant|intern", re.I)

#: Words ignored when comparing employer names or job titles.
_STOPWORDS = frozenset(
    "de la le les des du d l et and of the for in en au aux a à pour sur dans"
    " the und der die das für im am zu f m w d h x".split())


# ── Data structure ────────────────────────────────────────────────────

@dataclass
class CoverLetter:
    """Facts read from one cover letter.

    Parameters
    ----------
    path : pathlib.Path
        The letter file (``.docx`` or ``.pdf``).
    date : datetime.date or None
        Application date, see the module docstring for its sources.
    date_origin : str
        Where *date* comes from: ``"lettre"``, ``"nom du fichier"`` or
        ``"fichier"`` (modification time). Empty when *date* is None.
    company : str
        Employer as written in the recipient block.
    contact : str
        Person the letter is addressed to, with courtesy title, or "".
    contact_role : str
        That person's function or unit, or "".
    address : str
        Street and postcode/town, comma-separated, or "".
    title : str
        Job title from the subject line, without "Postulation au poste de".
    ref : str
        Job reference (``JRQ$540-12345`` style when federal), or "".

    Examples
    --------
    >>> CoverLetter(Path("x.docx"), None, "", "OFROU", "", "", "3003 Berne", "Spécialiste", "")
    ... # doctest: +ELLIPSIS
    CoverLetter(path=...x.docx...)
    """

    path: Path
    date: dt.date | None
    date_origin: str
    company: str
    contact: str
    contact_role: str
    address: str
    title: str
    ref: str


# ── Reading files ─────────────────────────────────────────────────────

def docx_paragraphs(path: Path) -> list[str]:
    """The paragraphs of a Word file as plain text, tabs and line breaks kept.

    Parameters
    ----------
    path : pathlib.Path
        A ``.docx`` file.

    Returns
    -------
    list of str
        One string per ``<w:p>`` of the main document, in order. Tabs are
        ``"\\t"`` and manual line breaks ``"\\n"``.

    Raises
    ------
    zipfile.BadZipFile
        If *path* is not a Word file (e.g. an old ``.doc``).
    """
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    out = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        parts = re.findall(r"<w:t[^>]*>([^<]*)</w:t>|(<w:tab/>)|(<w:br/>)|(<w:cr/>)", p)
        # A piece without any text is empty, not a line break.
        text = "".join("\t" if tab else "\n" if br or cr else t for t, tab, br, cr in parts)
        out.append(html.unescape(text))
    return out


def pdf_paragraphs(path: Path) -> list[str]:
    """The text lines of a PDF letter, read with pypdf.

    pypdf flattens the two header columns into one line, so the recipient
    block is less reliable than from Word; the subject, reference and date
    lines come out fine.

    Parameters
    ----------
    path : pathlib.Path
        A PDF file.

    Returns
    -------
    list of str
        Text lines of all pages; empty when the PDF has no text layer.
    """
    from pypdf import PdfReader  # optional at import time: only PDFs need it
    lines: list[str] = []
    for page in PdfReader(str(path)).pages:
        lines += (page.extract_text() or "").splitlines()
    return lines


# ── Parsing ───────────────────────────────────────────────────────────

def _fold(s: str) -> str:
    """Lower-case *s* and strip accents, for comparisons only."""
    s = unicodedata.normalize("NFKD", s.replace("’", "'"))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def parse_long_date(text: str) -> dt.date | None:
    """Read "22 septembre 2026", "4 December 2026" or "21. Dezember 2026".

    Parameters
    ----------
    text : str
        Any text; the first date written with a month name is used.

    Returns
    -------
    datetime.date or None
        None when no such date is found.

    Examples
    --------
    >>> parse_long_date("Fribourg, le 15 mars 2025")
    datetime.date(2025, 3, 15)
    >>> parse_long_date("Fribourg, 15 March 2025")
    datetime.date(2025, 3, 15)
    """
    for day, month, year in re.findall(r"(\d{1,2})\.?\s*(?:er)?\s+([A-Za-zÀ-ÿ]+)\s+(\d{4})", text):
        m = MONTHS.get(_fold(month))
        if m:
            try:
                return dt.date(int(year), m, int(day))
            except ValueError:
                continue
    return None


def normalise_ref(text: str) -> str:
    """Write a federal reference as ``JRQ$540-12345``; other text is stripped.

    Examples
    --------
    >>> normalise_ref("JRQ-540-12346")
    'JRQ$540-12346'
    >>> normalise_ref("Ref. 2026-117")
    'Ref. 2026-117'
    """
    m = _JRQ.search(text or "")
    return f"JRQ${m.group(1)}-{m.group(2)}" if m else (text or "").strip()


def _recipient_lines(header: list[str]) -> list[str]:
    """The recipient column of the two-column header, label excluded.

    The column is the one holding the "À l'attention de" label. Without a
    label (some PDFs), the column without the sender's e-mail and phone is
    taken, which is the left one when nothing else is known.
    """
    rows = [h.split("\t") for h in header]
    col = None
    for cells in rows:
        for i, c in enumerate(cells):
            if _ATTENTION.search(c.strip()):
                col = i
                break
        if col is not None:
            break
    if col is None:
        sender_cols = {i for cells in rows for i, c in enumerate(cells)
                       if re.search(r"@|\+41|\b0\d{2}\s\d{3}", c)}
        col = 1 if 0 in sender_cols else 0
    out = []
    for cells in rows:
        c = cells[col].strip() if col < len(cells) else ""
        # The label and its colon may share the cell with nothing else.
        c = _ATTENTION.sub("", c).strip(" :\u00a0")
        if c:
            out.append(c)
    return out


def _split_recipient(lines: list[str]) -> tuple[str, str, str, str]:
    """Split recipient lines into (company, contact, role, address).

    The postcode line ends the block; a street line may precede it. Above
    that, a line starting with a courtesy title is the contact person, a
    line with an organisation word is the employer, and the remaining lines
    are the person's function or unit.
    """
    pc = next((i for i, l in enumerate(lines) if _POSTCODE.match(l)), None)
    address, head = [], lines
    if pc is not None:
        head = lines[:pc]
        address = [lines[pc]]
        if head and re.search(r"\d|strasse|rue |route|chemin|platz|weg|avenue|espace|"
                              r"case postale|postfach", head[-1], re.I) \
                and not _ORG_WORDS.search(head[-1]):
            address.insert(0, head.pop())
    contact = head.pop(0) if head and _PERSON.match(head[0]) else ""
    org_idx = [i for i, l in enumerate(head) if _ORG_WORDS.search(_fold(l))]
    # The employer is the last organisation line: units ("Section Sols")
    # come above it in Swiss federal letters, but a unit line that contains
    # an organisation word (e.g. "Institute of Examples FHNW") is still
    # the best employer name we have.
    i = org_idx[-1] if org_idx else (len(head) - 1 if head else None)
    company = head.pop(i) if i is not None else ""
    return company, contact, ", ".join(head), ", ".join(address)


def read_letter(path: Path) -> CoverLetter | None:
    """Parse one cover letter; None when the file is not a cover letter.

    A file counts as a cover letter when it has a subject line
    ("Concerne :", "Subject:", "Betreff:") or an attention label in its
    first 20 paragraphs. Job posts saved as PDF have neither.

    Parameters
    ----------
    path : pathlib.Path
        A ``.docx`` or ``.pdf`` file.

    Returns
    -------
    CoverLetter or None
        None for unreadable files and for files that are not letters.
    """
    try:
        paras = docx_paragraphs(path) if path.suffix.lower() == ".docx" else pdf_paragraphs(path)
    except Exception:  # noqa: BLE001 - a broken or locked file must not stop the scan
        return None
    # Manual line breaks inside one paragraph count as separate lines.
    lines = [l for p in paras for l in p.split("\n")]
    top = [l.strip() for l in lines[:20]]
    subject_i = next((i for i, l in enumerate(top) if _SUBJECT.match(l)), None)
    has_attention = any(_ATTENTION.search(c.strip()) for l in top for c in l.split("\t"))
    if subject_i is None and not has_attention:
        return None

    # The header ends at the reference or subject line.
    end = next((i for i, l in enumerate(top) if _REFERENCE.match(l) or _SUBJECT.match(l)),
               len(top))
    company, contact, role, address = _split_recipient(_recipient_lines(lines[:end]))

    title = ""
    if subject_i is not None:
        title = _TITLE_LEAD.sub("", _SUBJECT.sub("", top[subject_i])).strip(" .")
        title = title[:1].upper() + title[1:]
    ref = ""
    for l in top:
        m = _REFERENCE.match(l)
        if m:
            ref = normalise_ref(m.group(2))
            break
    if not ref and _JRQ.search(path.name):
        ref = normalise_ref(path.name)

    date, origin = None, ""
    for l in reversed(lines):
        if re.search(r",?\s(le\s+)?\d{1,2}(er|\.)?\s+\w+\s+\d{4}\s*$", l, re.I):
            date = parse_long_date(l)
            if date:
                origin = "lettre"
                break
    if date is None:
        m = re.match(r"(\d{4})(\d{2})(\d{2})_", path.name)
        if m:
            try:
                date, origin = dt.date(*map(int, m.groups())), mark("nom du fichier")
            except ValueError:
                pass
    if date is None:
        date = dt.date.fromtimestamp(path.stat().st_mtime)
        origin = "fichier"
    return CoverLetter(path, date, origin, company, contact, role, address, title, ref)


def scan_folder(folder: Path, recursive: bool = False) -> list[CoverLetter]:
    """Read every cover letter of *folder*.

    A PDF is read only when no ``.docx`` of the same name exists, because
    the Word file keeps the two header columns apart. Word lock files
    (``~$…``) are skipped.

    Parameters
    ----------
    folder : pathlib.Path
        The "Postulations" folder.
    recursive : bool, default False
        Also read sub-folders. Off by default so that an ``archives``
        sub-folder with letters from earlier years is left out.

    Returns
    -------
    list of CoverLetter
        Sorted by date, then file name.

    Examples
    --------
    >>> scan_folder(Path("Postulations"))  # doctest: +SKIP
    [CoverLetter(path=...20260110_OFX_JRQ_540-12345.docx, ...), ...]
    """
    folder = Path(folder)
    if not folder.is_dir():
        return []
    files = folder.rglob("*") if recursive else folder.iterdir()
    files = [f for f in files if f.is_file() and not f.name.startswith(("~$", "."))]
    docx_stems = {(f.parent, f.stem) for f in files if f.suffix.lower() == ".docx"}
    letters = []
    for f in sorted(files):
        ext = f.suffix.lower()
        if ext == ".docx" or (ext == ".pdf" and (f.parent, f.stem) not in docx_stems):
            letter = read_letter(f)
            if letter:
                letters.append(letter)
    return sorted(letters, key=lambda l: (l.date or dt.date.min, l.path.name))


# ── Matching ──────────────────────────────────────────────────────────

def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", _fold(s)) if w not in _STOPWORDS and len(w) > 1}


def employer_key(name: str) -> str:
    """The alias group of an employer name, or its folded name.

    Examples
    --------
    >>> employer_key("Office fédéral des routes OFROU")
    'ofrou'
    >>> employer_key("Federal Roads Office FEDRO")
    'ofrou'
    """
    f = _fold(name)
    for group in EMPLOYER_ALIASES:
        for alias in group:
            # Acronyms must match a whole word, long names a substring.
            if (len(alias) <= 5 and re.search(rf"\b{re.escape(alias)}\b", f)) or \
                    (len(alias) > 5 and alias in f):
                return group[0]
    return f.strip()


def employer_score(a: str, b: str) -> float:
    """Similarity of two employer names in [0, 1]; 1 for the same alias group."""
    if not a or not b:
        return 0.0
    if employer_key(a) == employer_key(b):
        return 1.0
    wa, wb = _words(a), _words(b)
    return len(wa & wb) / min(len(wa), len(wb)) if wa and wb else 0.0


def title_score(a: str, b: str) -> float:
    """Similarity of two job titles in [0, 1].

    The larger of the character similarity (difflib ratio) and the Dice
    coefficient of the two sets of words. Workloads and gender
    markers ("80 %", "(m/w/d)", "/trice") are removed first, so that the
    LinkedIn title "Éducateur/trice spécialisé" matches the letter's
    "éducateur spécialisé".

    Examples
    --------
    >>> round(title_score("Event logistics planner", "Event Logistics Planner"), 2)
    1.0
    """
    def clean(s: str) -> str:
        s = _fold(s)
        s = re.sub(r"\d{2,3}\s*(?:-|–|à|bis)?\s*\d{0,3}\s*%|\((?:[mwfdhx]/?){2,}\)|/[a-z]{1,5}\b",
                   " ", s)
        return re.sub(r"\s+", " ", s).strip()
    ca, cb = clean(a), clean(b)
    if not ca or not cb:
        return 0.0
    ratio = difflib.SequenceMatcher(None, ca, cb).ratio()
    wa, wb = _words(ca), _words(cb)
    # Dice coefficient rather than containment: with containment, a generic
    # title ("Éducateur spécialisé") scores 1.0 against every longer
    # title that contains it, and letters get swapped between posts.
    overlap = 2 * len(wa & wb) / (len(wa) + len(wb)) if wa and wb else 0.0
    return max(ratio, overlap)


@dataclass
class LetterMatch:
    """One letter and the tracker row it belongs to.

    Parameters
    ----------
    letter : CoverLetter
        The letter.
    row_index : int or None
        Index into the list of applications given to :func:`match_letters`,
        or None when no row is close enough.
    score : float
        Match score; see :func:`match_letters`.
    """

    letter: CoverLetter
    row_index: int | None
    score: float


def match_letters(letters: list[CoverLetter], apps: list, min_score: float = 0.6
                  ) -> list[LetterMatch]:
    """Pair each letter with at most one application row, and vice versa.

    For every pair, with E the employer score and T the title score,

        score = 0.5 * E + 0.5 * T        (+ 1 when the letter's reference
                                           appears in the row's link, ID,
                                           reference or description)

    minus a date penalty, and pairs with E < 0.5 are dropped unless the
    reference matched. The date penalty is 0 within 21 days of the row's
    date and grows by 0.05 per 10 days after that, up to 0.3; it keeps a
    letter from an earlier round of applications off a newer post with a
    similar title. The pairs are then assigned greedily from the highest
    score, so a row is never given two letters.

    Parameters
    ----------
    letters : list of CoverLetter
        Letters from :func:`scan_folder`.
    apps : list of jobmarmot.models.Application
        Rows of the workbook (attributes ``company``, ``title``, ``url``,
        ``uid``, ``ref``, ``description``, ``date``, ``added``, ``letter``).
    min_score : float, default 0.6
        Smallest score accepted as a match. 0.6 needs the same employer and
        a title at least 20 % similar, or a strong title match with a
        partly matching employer.

    Returns
    -------
    list of LetterMatch
        One entry per letter, in the order of *letters*.
    """
    pairs = []
    for li, l in enumerate(letters):
        for ri, a in enumerate(apps):
            # A row already linked to another letter file keeps that link.
            linked = getattr(a, "letter", "")
            if linked and linked != l.path.name:
                continue
            haystack = " ".join([a.url, a.uid, getattr(a, "ref", ""), a.description[:4000]])
            row_refs = {f"JRQ${m.group(1)}-{m.group(2)}" for m in _JRQ.finditer(haystack)}
            ref_hit = bool(l.ref) and (l.ref in row_refs or l.ref in haystack)
            e = employer_score(l.company, a.company)
            if e < 0.5 and not ref_hit and linked != l.path.name:
                continue
            s = 0.5 * e + 0.5 * title_score(l.title, a.title) + (1.0 if ref_hit else 0.0)
            if linked == l.path.name:
                s += 2.0
            row_date = a.date or a.added
            if l.date and row_date:
                # Three weeks of slack (a post is often saved, then applied to
                # later), then 0.05 per 10 days, capped at 0.3.
                gap = abs((row_date - l.date).days)
                s -= min(0.3, max(0, gap - 21) / 200)
            if s >= min_score:
                pairs.append((s, li, ri))
    pairs.sort(reverse=True)
    used_l, used_r, best = set(), set(), {}
    for s, li, ri in pairs:
        if li in used_l or ri in used_r:
            continue
        used_l.add(li)
        used_r.add(ri)
        best[li] = (ri, s)
    return [LetterMatch(l, *best.get(i, (None, 0.0))) for i, l in enumerate(letters)]


# ── Filling rows ──────────────────────────────────────────────────────

def is_junk_location(text: str) -> bool:
    """Whether a location string is LinkedIn page debris rather than a place.

    Examples
    --------
    >>> is_junk_location("See more jobs like this")
    True
    >>> is_junk_location("Chur, Graubünden, Switzerland")
    False
    """
    t = (text or "").strip()
    if not t:
        return False
    # A pipe-separated headline or a "See more jobs" link is debris even when
    # it ends with a real place ("… | Zurich, Switzerland").
    if re.search(r"\||see more|jobs like", t, re.I):
        return True
    if re.search(r"switzerland|suisse|schweiz|svizzera|metropolitan|remote|hybrid", t, re.I):
        return False
    return bool(_JUNK_LOCATION.search(t))


def fill_from_letter(app, letter: CoverLetter) -> list[str]:
    """Fill the empty fields of *app* from *letter*; return the fields set.

    Never overwrites a value the user typed. The location counts as empty
    when :func:`is_junk_location` says it is debris, or when it has no
    postcode while the letter gives a postal address (an imported LinkedIn
    location such as "Chur, Graubünden, Switzerland"). The date is only set
    when empty: a different existing date is left alone and reported by the
    caller, because the user may have corrected it by hand.

    Parameters
    ----------
    app : jobmarmot.models.Application
        Row to complete, modified in place.
    letter : CoverLetter
        Its letter.

    Returns
    -------
    list of str
        Names of the attributes that changed.
    """
    changed = []

    def put(attr: str, value) -> None:
        if value and not getattr(app, attr, None):
            setattr(app, attr, value)
            changed.append(attr)

    if is_junk_location(app.address):
        app.locate("")
    # A LinkedIn-style location ("Chur, Graubünden, Switzerland", "Chur") has
    # no postcode; the letter's postal address is better for the ORP form.
    # Addresses typed by hand nearly always carry a postcode, so they stay.
    if app.address and not re.search(r"\d{4}", app.address) and _POSTCODE.search(
            letter.address.split(", ")[-1] if letter.address else ""):
        app.locate("")
    put("date", letter.date)
    put("contact", letter.contact)
    if letter.address and not app.address:
        app.locate(letter.address)
        changed.append("address")
    put("ref", letter.ref)
    put("letter", letter.path.name)
    put("company", letter.company)
    put("title", letter.title)
    return changed
