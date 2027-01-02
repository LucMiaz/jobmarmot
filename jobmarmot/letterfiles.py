"""
Write a cover letter as Word, LaTeX and PDF files.

The PDF is made from the Word file by Microsoft Word or LibreOffice, or from the LaTeX file by a
LaTeX program. JobMarmot has none of them: :func:`programs` says what this computer has.
Microsoft Word is only used on Windows. On macOS it may open files in its own folder alone, and asks
the user each time, so LibreOffice is needed there.

LaTeX runs without the right to start other programs (``-no-shell-escape``), since a template may
come from anywhere.
"""

from __future__ import annotations

import datetime as dt
import functools
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from . import lettertemplates
from .i18n import mark, tr
from .letterfields import DEFAULT_PARTS, PARTS, SENDER
from .lettertemplates import Template

#: Files that can be made → name for the user.
FORMATS: dict[str, str] = {"word": "Word (.docx)", "latex": "LaTeX (.tex)", "pdf": "PDF"}

#: Ways to a PDF → name for the user. The keys are those of the templates.
PDF_WAYS: dict[str, str] = {"word": mark("à partir de Word"), "latex": mark("à partir de LaTeX")}

#: Programs for LaTeX, in the order in which they are tried. The first one is the most common.
LATEX = ("pdflatex", "xelatex", "lualatex", "tectonic")

#: Longest time for one program, in seconds. MiKTeX downloads packages the first time.
PATIENCE = 300

#: What Word does, in PowerShell. The paths come through the environment, so that no
#: character of a name can be taken for a command. 17 is the number of the PDF format.
_WORD_SCRIPT = """
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
try {
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $word.AutomationSecurity = 3
  $letter = $word.Documents.Open($env:JOBMARMOT_FROM, $false, $true, $false)
  $letter.ExportAsFixedFormat($env:JOBMARMOT_TO, 17)
  $letter.Close(0)
} finally { $word.Quit(0) }
"""


class LetterError(Exception):
    """A letter could not be made; the message is for the user."""


def _places() -> list[str]:
    """Folders of programs that are often missing from the search path."""
    if sys.platform == "win32":
        programs = [os.environ.get(name, "") for name in ("ProgramFiles", "ProgramFiles(x86)")]
        own = os.environ.get("LOCALAPPDATA", "")
        found = [rf"{p}\LibreOffice\program" for p in programs if p]
        found += [rf"{p}\MiKTeX\miktex\bin\x64" for p in programs if p]
        found += [rf"{own}\Programs\MiKTeX\miktex\bin\x64"] if own else []
        return found + [str(p) for p in sorted(Path(r"C:\texlive").glob("*/bin/win*"), reverse=True)]
    # Programs opened from the Finder do not see what the shell adds to the path.
    return ["/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin",
            "/Applications/LibreOffice.app/Contents/MacOS"]


def _find(name: str) -> str:
    return shutil.which(name) or shutil.which(name, path=os.pathsep.join(_places())) or ""


def _has_word() -> bool:
    """Whether Microsoft Word can be asked to make a PDF."""
    if sys.platform != "win32":
        return False
    import winreg  # Windows only
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
    except OSError:
        return False
    return bool(_find("powershell"))


@functools.lru_cache(maxsize=1)
def _known_programs() -> dict[str, tuple[tuple[str, str], ...]]:
    writer = _find("soffice") or _find("libreoffice")
    return {"word": ((("word", _find("powershell")),) if _has_word() else ())
            + ((("libreoffice", writer),) if writer else ()),
            "latex": tuple((name, path) for name in LATEX if (path := _find(name)))}


def programs(way: str, again: bool = False) -> tuple[tuple[str, str], ...]:
    """The programs of this computer that make a PDF.

    Parameters
    ----------
    way : str
        Key of :data:`PDF_WAYS`.
    again : bool, default False
        Look again, as one may have been installed since.

    Returns
    -------
    tuple of (str, str)
        Name and path of each, the preferred one first.
    """
    if again:
        _known_programs.cache_clear()
    return _known_programs()[way]


def _run(command: list[str], folder: Path, **variables: str) -> subprocess.CompletedProcess:
    """Run a program in a folder, without a window of its own."""
    env = {**os.environ, **variables}
    if getattr(sys, "frozen", False) and "LD_LIBRARY_PATH" in env:
        # The packaged Linux program points to its own libraries, which would stop the others.
        env["LD_LIBRARY_PATH"] = env.get("LD_LIBRARY_PATH_ORIG", "")
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    try:
        return subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                              timeout=PATIENCE, check=False, **options)
    except subprocess.TimeoutExpired as exc:
        raise LetterError(tr("{program} n'a pas répondu à temps.").format(
            program=Path(command[0]).stem)) from exc
    except OSError as exc:
        raise LetterError(str(exc)) from exc


def _pdf_from_word(data: bytes, folder: Path) -> Path:
    source, target = folder / "letter.docx", folder / "letter.pdf"
    source.write_bytes(data)
    problem = ""
    for name, path in programs("word"):
        try:
            if name == "word":
                done = _run([path, "-NoProfile", "-NonInteractive", "-Command", _WORD_SCRIPT],
                            folder, JOBMARMOT_FROM=str(source), JOBMARMOT_TO=str(target))
            else:
                # With a profile of its own it also works while the user has LibreOffice open.
                done = _run([path, f"-env:UserInstallation={(folder / 'profile').as_uri()}",
                             "--headless", "--convert-to", "pdf", "--outdir", str(folder),
                             str(source)], folder)
        except LetterError as exc:
            problem = problem or str(exc)
            continue
        if target.is_file():
            return target
        problem = problem or (done.stderr or done.stdout).strip()[-300:]
    raise LetterError(tr("Le PDF n'a pas pu être fait à partir de Word. {error}").format(error=problem))


def latex_order(source: str) -> tuple[str, ...]:
    """The LaTeX programs to try for a source, the best one first.

    A line ``% !TEX program = xelatex``, which editors know too, leaves only that one.

    Examples
    --------
    >>> latex_order("% !TEX program = xelatex")
    ('xelatex',)
    >>> latex_order(r"\\usepackage{fontspec}")[0]
    'xelatex'
    """
    if m := re.search(r"^%\s*!TEX\s+(?:TS-)?program\s*=\s*(\w+)", source, re.I | re.M):
        if m[1].lower() in LATEX:
            return (m[1].lower(),)
    if re.search(r"\{[^}]*(?:fontspec|unicode-math|luacode)[^}]*\}|\\setmainfont", source):
        return ("xelatex", "lualatex", "tectonic")
    return LATEX


def _pdf_from_latex(source: str, template: Template, folder: Path) -> Path:
    (folder / "letter.tex").write_text(source, encoding="utf-8", newline="\n")
    copy_companions(template, folder)
    here = dict(programs("latex"))
    order = latex_order(source)
    if not any(name in here for name in order):
        raise LetterError(tr("Ce modèle demande {program}, qui n'est pas installé.").format(
            program=order[0]))
    problem = ""
    for name in order:
        if name not in here:
            continue
        if name == "tectonic":
            commands = [[here[name], "--untrusted", "letter.tex"]]
        else:
            commands = [[here[name], "-no-shell-escape", "-interaction=nonstopmode",
                         "-halt-on-error", "letter.tex"]]
        target = folder / "letter.pdf"
        target.unlink(missing_ok=True)
        try:
            done = _run(commands[0], folder)
            # References such as the number of pages need a second run.
            if done.returncode == 0 and "Rerun" in done.stdout:
                done = _run(commands[0], folder)
        except LetterError as exc:
            problem = problem or str(exc)
            continue
        if done.returncode == 0 and target.is_file():
            return target
        problem = problem or _latex_error(done.stdout + "\n" + done.stderr)
    raise LetterError(tr("Le PDF n'a pas pu être fait à partir de LaTeX. {error}").format(
        error=problem))


def _latex_error(log: str) -> str:
    """The first error of a log, with the line of the source that LaTeX names."""
    lines = log.splitlines()
    for n, line in enumerate(lines):
        if line.startswith("!") or line.startswith("error:"):
            where = next((l for l in lines[n + 1:n + 12] if re.match(r"l\.\d+", l)), "")
            return " ".join(f"{line} {where}".split())[:300]
    return log.strip()[-300:]


def copy_companions(template: Template, folder: Path) -> None:
    """Copy pictures and classes of a LaTeX template beside a letter. Files there are kept."""
    for file in lettertemplates.companions(template):
        target = folder / file.relative_to(template.path.parent)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)


def file_name(company: str, job: str, day: dt.date) -> str:
    """A name for the files of a letter, without ending.

    Parameters
    ----------
    company : str
        The employer.
    job : str
        The reference of the post, or its title.
    day : datetime.date
        Date of the letter. :func:`jobmarmot.letters.read_letter` reads it in the name too.

    Examples
    --------
    >>> file_name("Office de l'eau", "JRQ$540-12345", dt.date(2026, 12, 4))
    '20261204_Office_de_l_eau_JRQ540-12345'
    """
    def clean(text: str, most: int) -> str:
        text = unicodedata.normalize("NFC", text).replace("$", "")
        text = re.sub(r"[^\w-]+", "_", text).strip("_-")
        return text if len(text) <= most else text[:most].rpartition("_")[0] or text[:most]
    return "_".join(filter(None, (day.strftime("%Y%m%d"), clean(company, 40), clean(job, 60))))


def options(saved: dict | None) -> dict:
    """The defaults of the letters, from the settings, with what is missing or unknown replaced.

    Parameters
    ----------
    saved : dict or None
        What was kept under ``letters``, see :data:`jobmarmot.userdata.SHARED`.

    Returns
    -------
    dict
        ``sender`` (dict by the keys of :data:`jobmarmot.letterfields.SENDER`), ``parts`` and
        ``formats`` (lists of keys), ``pdf`` (key of :data:`PDF_WAYS`), ``word`` and ``latex``
        (names of templates, "" for the one of JobMarmot).
    """
    saved = saved if isinstance(saved, dict) else {}

    def keys(name: str, known, default) -> list[str]:
        given = saved.get(name)
        return [k for k in known if k in (given if isinstance(given, list) else default)]
    sender = saved.get("sender")
    sender = sender if isinstance(sender, dict) else {}
    return {"sender": {key: str(sender.get(key) or "") for key in SENDER},
            "parts": keys("parts", PARTS, DEFAULT_PARTS),
            "formats": keys("formats", FORMATS, ("word", "pdf")),
            "pdf": saved.get("pdf") if saved.get("pdf") in PDF_WAYS else "word",
            **{kind: str(saved.get(kind) or "") for kind in ("word", "latex")}}


@dataclass
class Order:
    """What to write.

    Attributes
    ----------
    folder : pathlib.Path
        Where the files go.
    name : str
        Their name, without ending.
    formats : collection of str
        Keys of :data:`FORMATS`.
    pdf_way : str
        Key of :data:`PDF_WAYS`.
    word, latex : Template
        The templates.
    values : dict of str to str
        From :func:`jobmarmot.letterfields.values`.
    """

    folder: Path
    name: str
    formats: Collection[str]
    pdf_way: str
    word: Template
    latex: Template
    values: dict[str, str]

    def targets(self) -> dict[str, Path]:
        """The files that will be written, by format."""
        endings = {"word": ".docx", "latex": ".tex", "pdf": ".pdf"}
        # Not with_suffix(), as a name may hold a dot.
        return {key: self.folder / (self.name + end) for key, end in endings.items()
                if key in self.formats}


def check_name(name: str) -> str:
    """The name for the files as it can be used.

    Raises
    ------
    ValueError
        If no file can have it; the message is for the user.
    """
    name = re.sub(r"\.(?:docx|tex|pdf)$", "", name.strip(), flags=re.I).strip(" .")
    if not name or re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or len(name) > 150:
        raise ValueError(tr("Ce nom de fichier n'est pas possible: {name}").format(name=name or "—"))
    return name


def create(order: Order) -> dict[str, Path]:
    """Write a letter. Existing files of the same name are replaced.

    The PDF is made first, so that nothing is written if that fails.

    Returns
    -------
    dict of str to pathlib.Path
        The files, by format.

    Raises
    ------
    LetterError
        If a file cannot be made or written; the message is for the user.
    """
    targets = order.targets()
    made: dict[str, bytes] = {}
    needed = {"word", "latex"} & ({*order.formats} | ({order.pdf_way} if "pdf" in targets else set()))
    try:
        if "word" in needed:
            made["word"] = lettertemplates.fill_word(order.word.read(), order.values)
        if "latex" in needed:
            source = lettertemplates.fill_latex(lettertemplates.decoded(order.latex.read()),
                                                order.values)
            made["latex"] = source.encode("utf-8")
    except Exception as exc:  # noqa: BLE001 - the user may have damaged the template since
        raise LetterError(tr("Le modèle n'a pas pu être rempli. {error}").format(error=exc)) from exc
    if "pdf" in targets:
        # Windows may still hold a file of Word for a moment; it is removed later by the system.
        with tempfile.TemporaryDirectory(prefix="jobmarmot-", ignore_cleanup_errors=True) as place:
            folder = Path(place).resolve()
            made["pdf"] = (_pdf_from_word(made["word"], folder) if order.pdf_way == "word" else
                           _pdf_from_latex(source, order.latex, folder)).read_bytes()
    try:
        order.folder.mkdir(parents=True, exist_ok=True)
        for key, path in targets.items():
            path.write_bytes(made[key])
        if "latex" in targets:
            copy_companions(order.latex, order.folder)
    except PermissionError as exc:
        raise LetterError(tr("{name} est ouvert ailleurs: fermez-le, puis recommencez.").format(
            name=Path(exc.filename or order.name).name)) from exc
    except OSError as exc:
        raise LetterError(str(exc)) from exc
    return targets
