"""Cover letters that JobMarmot writes: fields, templates and files.

The files are read again with :mod:`jobmarmot.dossier`, and the PDF is only made where LibreOffice or
LaTeX is installed. Word itself is never used here.
"""

import datetime as dt
import io
import subprocess
import zipfile
from xml.dom import minidom

import pytest

from jobmarmot import dossier, letterfields, letterfiles, letters, lettertemplates
from jobmarmot.letterfields import DEFAULT_PARTS, Letter, salutation, subject, values
from jobmarmot.models import Application

SENDER = {"name": "Lina Muster", "street": "Rue de l’Exemple 4", "town": "1700 Fribourg",
          "email": "lina@example.org", "phone": "+41 26 000 00 00"}
BODY = ("Votre poste de {{title}} m’intéresse: R&D, 50 % de CO₂ [voir] _ici_.\n\n"
        "- un\n- deux\n\nMeilleures salutations")


def letter(**changes) -> Letter:
    """A complete letter."""
    a = Application(company="Exemple SA", address="Rue du Marché 1, 1700 Fribourg",
                    contact="Mme Claire Dupont", title="Spécialiste en sols", rate="80",
                    ref="JRQ$540-12345", url="https://example.org/a_b/1?x=2")
    made = letterfields.from_application(a, "fr", dt.date(2026, 12, 4))
    made.body = BODY
    for name, value in changes.items():
        setattr(made, name, value)
    return made


def word(paragraphs: str, more: dict[str, str] | None = None) -> bytes:
    """A Word file with these paragraphs, in XML."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(lettertemplates.builtin_word())) as old, \
            zipfile.ZipFile(out, "w") as new:
        for name in old.namelist():
            text = old.read(name).decode()
            if name == "word/document.xml":
                head, _, rest = text.partition("<w:body>")
                text = f"{head}<w:body>{paragraphs}{rest[rest.index('<w:sectPr>'):]}"
            new.writestr(name, text)
        for name, text in (more or {}).items():
            new.writestr(name, text)
    return out.getvalue()


def lines(data: bytes, tmp_path) -> list[str]:
    """The paragraphs of a Word file."""
    path = tmp_path / "x.docx"
    path.write_bytes(data)
    return letters.docx_paragraphs(path)


# ── Fields ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("contact, language, expected", [
    ("", "de", "Sehr geehrte Damen und Herren"),
    ("Frau Dr. Anna Beispiel", "de", "Sehr geehrte Frau Dr Beispiel"),
    ("Herr Beispiel", "fr", "Monsieur Beispiel,"),
    ("M. Jean Exemple, chef du service", "fr", "Monsieur Exemple,"),
    ("Sig.ra Rossi", "it", "Gentile Signora Rossi,"),
    ("Anna Beispiel", "de", "Sehr geehrte Damen und Herren"),  # the first name says nothing
    ("jobs@example.org", "en", "Dear Sir or Madam,")])
def test_salutation_uses_what_is_known(contact, language, expected):
    assert salutation(contact, language) == expected


def test_every_salutation_is_found_again():
    """The text is cut there when a letter is read, so both sides must agree."""
    for language in letterfields.LANGUAGES:
        for contact in ("", "Mme Claire Dupont", "M. Paul Dupont", "Prof. Anna Beispiel"):
            greeting = salutation(contact, language)
            assert dossier.split_salutation(f"{greeting}\n\nTexte") == (greeting, "Texte")


def test_subject_follows_the_grammar():
    assert subject("Archiviste", "", "fr") == "Postulation au poste d’Archiviste"
    assert subject("Data Scientist", "80-100", "fr") == \
        "Postulation au poste de Data Scientist (80–100\u00a0%)"
    assert subject("", "80", "de") == "Bewerbung"


def test_parts_left_out_leave_no_hole():
    """Lines of an address move up, so that a template with two columns stays whole."""
    found = values(letter(), SENDER, set(DEFAULT_PARTS) - {"contact", "sender_address", "ref"})
    assert found["recipient"] == "Exemple SA\nRue du Marché 1\n1700 Fribourg"
    assert found["recipient1"] == "Exemple SA" and found["recipient4"] == ""
    assert found["sender2"] == "lina@example.org"
    assert found["reference"] == "" and found["contact"] == ""
    assert found["place_date"] == "Fribourg, le 4 décembre 2026"
    assert found["body"].startswith("Votre poste de Spécialiste en sols")


# ── Word ──────────────────────────────────────────────────────────────

def test_word_letter_is_read_again(tmp_path):
    """The letter goes back into the reader that completes the workbook."""
    data = lettertemplates.fill_word(lettertemplates.builtin_word(),
                                     values(letter(), SENDER, DEFAULT_PARTS))
    path = tmp_path / "20261204_x.docx"
    path.write_bytes(data)
    found = letters.read_letter(path)
    assert (found.company, found.contact, found.ref) == ("Exemple SA", "Mme Claire Dupont",
                                                         "JRQ$540-12345")
    assert found.date == dt.date(2026, 12, 4)
    text = dossier.read_file(path)
    assert text.startswith("Madame Dupont,\n\nVotre poste")
    assert text.endswith("Meilleures salutations")  # neither date nor signature
    assert not any("{{" in line for line in lines(data, tmp_path))


def test_field_cut_by_word_is_filled(tmp_path):
    """Word splits a word into pieces when it was corrected or checked."""
    data = word('<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Chez {{com</w:t></w:r><w:r><w:t>pany}}, </w:t>'
                '</w:r><w:r><w:t>{{ town }}</w:t></w:r></w:p>')
    filled = lettertemplates.fill_word(data, {"company": "A <&> B", "town": "Berne"})
    assert lines(filled, tmp_path) == ["Chez A <&> B, Berne"]


def test_empty_lines_go_but_sentences_stay(tmp_path):
    def p(text, after=""):
        space = f'<w:pPr><w:spacing w:after="{after}"/></w:pPr>' if after else ""
        cells = "<w:tab/>".join(f"<w:t>{t}</w:t>" for t in text.split("\t"))
        return f"<w:p>{space}<w:r>{cells}</w:r></w:p>"
    data = word(p("{{company}}", "0") + p("Tél. {{phone}}", "240") + p("{{phone}}\tBerne")
                + p("Cette phrase du modèle reste, même sans {{phone}} à la fin.") + p("{{unknown}}"))
    filled = lettertemplates.fill_word(data, {"company": "Exemple", "phone": ""})
    assert lines(filled, tmp_path) == [
        "Exemple", "\tBerne", "Cette phrase du modèle reste, même sans  à la fin.", "{{unknown}}"]
    with zipfile.ZipFile(io.BytesIO(filled)) as file:  # the space below the block is kept
        doc = minidom.parseString(file.read("word/document.xml"))
    assert doc.getElementsByTagName("w:spacing")[0].getAttribute("w:after") == "240"


def test_namespaces_survive():
    """Word refuses a file whose mc:Ignorable names a prefix that is no longer declared."""
    data = word("<w:p><w:r><w:t>{{body}}</w:t></w:r></w:p>")
    with zipfile.ZipFile(io.BytesIO(data)) as file:
        content = {n: file.read(n).decode() for n in file.namelist()}
    content["word/document.xml"] = content["word/document.xml"].replace(
        "<w:document ", '<w:document xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/'
        '2006" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14" ')
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as file:
        for name, text in content.items():
            file.writestr(name, text)
    with zipfile.ZipFile(io.BytesIO(lettertemplates.fill_word(out.getvalue(), {"body": "x"}))) as file:
        text = file.read("word/document.xml").decode()
    assert "xmlns:w14=" in text and 'mc:Ignorable="w14"' in text


def test_template_loses_comments_and_changes(tmp_path):
    """What a friend has written in the margin must not reach an employer."""
    source = tmp_path / "Mon modèle.docx"
    source.write_bytes(word(
        '<w:p><w:del><w:r><w:delText>ancien</w:delText></w:r></w:del><w:ins><w:r><w:t>{{body}}</w:t>'
        '</w:r></w:ins><w:r><w:commentReference w:id="1"/></w:r></w:p>',
        {"word/comments.xml": '<w:comments xmlns:w="w"><w:comment>secret</w:comment></w:comments>'}))
    added = lettertemplates.add(source)
    data = added.template.read()
    with zipfile.ZipFile(io.BytesIO(data)) as file:
        text = "".join(file.read(n).decode() for n in file.namelist())
    assert "secret" not in text and "ancien" not in text and "commentReference" not in text
    assert lines(data, tmp_path) == ["{{body}}"]
    assert lettertemplates.chosen("word", "Mon modèle").path == added.template.path
    lettertemplates.remove(added.template)
    assert lettertemplates.chosen("word", "Mon modèle").name == ""


# ── LaTeX ─────────────────────────────────────────────────────────────

def test_latex_letter_is_read_again(tmp_path):
    source = lettertemplates.fill_latex(
        lettertemplates.LATEX_FILE.read_text(encoding="utf-8"),
        values(letter(), SENDER, [*DEFAULT_PARTS, "url"]))
    assert "{{" not in "\n".join(l for l in source.split("\n") if not l.startswith("%"))
    path = tmp_path / "x.tex"
    path.write_text(source, encoding="utf-8")
    text = dossier.read_file(path)
    assert "R&D, 50 % de CO" in text and "[voir] _ici_" in text
    assert text.startswith("Madame Dupont,") and text.endswith("Meilleures salutations")


def test_latex_template_brings_its_files(tmp_path):
    (tmp_path / "logo.png").write_bytes(b"x")
    (tmp_path / "my.cls").write_text(r"\RequirePackage{mine}")
    (tmp_path / "mine.sty").write_text("")
    (tmp_path.parent / "outside.tex").write_text("x")
    source = tmp_path / "Lettre.tex"
    source.write_text("\\documentclass{my}\n\\includegraphics[width=1cm]{logo}\n% \\input{none}\n"
                      "\\input{../outside}\n{{body}} {{bodi}}")
    added = lettertemplates.add(source)
    assert added.unknown == ["bodi"]
    assert sorted(f.name for f in lettertemplates.companions(added.template)) == [
        "logo.png", "mine.sty", "my.cls"]
    assert [t.label for t in lettertemplates.available("latex")] == ["Modèle de JobMarmot", "Lettre"]


@pytest.mark.parametrize("name, content", [("a.tex", b"Bonjour"), ("a.docx", b"no zip"), ("a.odt", b"")])
def test_files_that_are_no_templates_are_refused(tmp_path, name, content):
    (tmp_path / name).write_bytes(content)
    with pytest.raises(ValueError):
        lettertemplates.add(tmp_path / name)
    assert not lettertemplates.folder().exists()


# ── Files ─────────────────────────────────────────────────────────────

def order(tmp_path, way, formats=("word", "latex", "pdf"), **changes):
    return letterfiles.Order(
        tmp_path / "out", "Lettre 1.2", formats, way, lettertemplates.chosen("word", ""),
        lettertemplates.chosen("latex", ""), values(letter(**changes), SENDER, [*DEFAULT_PARTS, "url"]))


@pytest.mark.parametrize("language", letterfields.LANGUAGES)
@pytest.mark.parametrize("way", letterfiles.PDF_WAYS)
def test_pdf_holds_the_letter(tmp_path, way, language):
    if not letterfiles.programs(way):
        pytest.skip(f"no program for {way}")
    files = letterfiles.create(order(tmp_path, way, language=language))
    assert [p.name for p in files.values()] == ["Lettre 1.2.docx", "Lettre 1.2.tex", "Lettre 1.2.pdf"]
    text = " ".join(" ".join(letters.pdf_paragraphs(files["pdf"])).split())
    for expected in ("Exemple SA", "Lina Muster", "JRQ$540-12345", "R&D", "- deux"):
        assert expected in text


def test_nothing_is_written_if_the_pdf_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(letterfiles, "programs", lambda way: (("pdflatex", "pdflatex"),))
    monkeypatch.setattr(letterfiles, "_run", lambda *_a, **_k: subprocess.CompletedProcess(
        [], 1, "This is pdfTeX\n! Undefined control sequence.\n<recently read>\nl.12 \\nonsense", ""))
    with pytest.raises(letterfiles.LetterError, match=r"Undefined control sequence\. l\.12"):
        letterfiles.create(order(tmp_path, "latex"))
    assert not (tmp_path / "out").exists()


def test_latex_cannot_start_programs(tmp_path, monkeypatch):
    """A template may come from anywhere."""
    seen = []
    monkeypatch.setattr(letterfiles, "programs", lambda way: (("pdflatex", "pdflatex"),))
    monkeypatch.setattr(letterfiles, "_run", lambda command, *_a, **_k: seen.append(command) or
                        subprocess.CompletedProcess([], 1, "", ""))
    with pytest.raises(letterfiles.LetterError):
        letterfiles.create(order(tmp_path, "latex"))
    assert all("-no-shell-escape" in command for command in seen) and seen


def test_names_of_files():
    assert letterfiles.check_name(" Lettre.pdf ") == "Lettre"
    for bad in ("", "a/b", "..", "a:b"):
        with pytest.raises(ValueError):
            letterfiles.check_name(bad)


def test_options_are_completed():
    found = letterfiles.options({"parts": ["title", "nonsense"], "pdf": "x", "sender": {"name": "L"}})
    assert found["parts"] == ["title"] and found["pdf"] == "word" and found["sender"]["street"] == ""
    assert letterfiles.options(None)["parts"] == list(DEFAULT_PARTS)
