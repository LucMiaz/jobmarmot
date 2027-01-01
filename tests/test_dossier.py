"""The texts sent with the applications: reading files, storing, the annex and the answer of an AI."""

import datetime as dt
import json
import zipfile
from io import BytesIO

import pytest

from jobmarmot import coverletters, dossier, form, latex
from jobmarmot.dossier import Dossier, new_document, references
from jobmarmot.models import Application
from jobmarmot.posts import Post, Version

BODY = ["Votre annonce m'intéresse beaucoup, car je travaille depuis dix ans avec des collections et que "
        "je connais bien le catalogage, la conservation et le prêt entre bibliothèques.",
        "J'apporte aussi l'habitude des visites guidées & des ateliers."]
HEADER = ["Lina Muster\tÀ l'attention de:", "Rue Exemple 1\tMadame Anna Beispiel",
          "2000 Neuchâtel\tMusée Exemple", "lina@example.org\t3000 Berne", "Référence: 2026-117",
          "Concerne: Postulation au poste de bibliothécaire"]
CLOSING = "Je vous prie d'agréer, Madame, Monsieur, mes salutations distinguées."
EXPECTED = "\n\n".join(["Madame, Monsieur,", *BODY, CLOSING])


def word(path, paragraphs):
    def line(text):
        text = text.replace("&", "&amp;").replace("\t", "</w:t><w:tab/><w:t>")
        return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f"<w:document>{''.join(map(line, paragraphs))}</w:document>")
    return path


def pdf(path, paragraphs):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate
    style = getSampleStyleSheet()["Normal"]
    SimpleDocTemplate(str(path)).build(
        [Paragraph(p.replace("&", "&amp;").replace("\t", "   "), style) for p in paragraphs])
    return path


LETTER = [*HEADER, "Madame, Monsieur,", *BODY, CLOSING, "Lina Muster", "Neuchâtel, le 4 décembre 2026",
          "Annexe: CV"]


@pytest.mark.parametrize("make, name", [(word, "a.docx"), (pdf, "a.pdf")])
def test_main_text_of_a_letter(tmp_path, make, name):
    assert dossier.read_file(make(tmp_path / name, LETTER)) == EXPECTED


@pytest.mark.parametrize("source", [
    r"""\documentclass{letter}\address{Rue 1\\2000 Neuch\^atel}\signature{Lina Muster}
    \newcommand{\job}{catalogage}
    \begin{document}\begin{letter}{Mus\'ee Exemple\\3000 Berne}\opening{Madame, Monsieur,}%TEXT%
    \closing{%CLOSING%}\encl{CV}\end{letter}\end{document}""",
    # moderncv defines both before the text.
    r"""\documentclass{moderncv}\name{Lina}{Muster}\newcommand{\job}{catalogage}
    \begin{document}\recipient{Mus\'ee Exemple}{3000 Berne}\date{4 d\'ecembre}
    \opening{Madame, Monsieur,}\closing{%CLOSING%}\enclosure[Annexe]{CV}\makelettertitle
    %TEXT%
    \makeletterclosing\end{document}""",
    # No letter class: plain text with an address.
    r"""\documentclass{article}\newcommand{\job}{catalogage}\begin{document}
    Mus\'ee Exemple\\ 3000 Berne

    Madame, Monsieur,

    %TEXT%

    %CLOSING%

    Lina Muster\end{document}"""])
def test_latex(tmp_path, source):
    text = "\n\n".join(BODY).replace("catalogage", r"\job{}").replace("é", r"\'e").replace(
        "&", r"\&").replace("dix ans", "\\emph{dix} % une remarque\n    ans")
    path = tmp_path / "a.tex"
    path.write_text(source.replace("%TEXT%", text).replace("%CLOSING%", CLOSING), encoding="utf-8")
    assert dossier.read_file(path) == EXPECTED


def test_latex_in_several_files(tmp_path):
    (tmp_path / "body.tex").write_text("Le texte.", encoding="utf-8")
    path = tmp_path / "a.tex"
    path.write_text(r"\begin{document}\input{body}\input{../secret}\end{document}", encoding="utf-8")
    assert latex.to_text(latex.read_source(path)) == "Le texte."


@pytest.mark.parametrize("opening, closing", [
    ("Sehr geehrte Frau Beispiel", "Freundliche Grüsse"), ("Liebe Frau Beispiel", "Mit freundlichen Grüßen"),
    ("Dear Ms Beispiel,", "Yours sincerely,"), ("Gentile Signora Beispiel,", "Cordiali saluti")])
def test_letters_in_other_languages(opening, closing):
    lines = ["Anna Beispiel", "3003 Bern", opening, "Text.", closing, "Lina Muster", "Beilagen"]
    assert dossier.main_text(lines) == f"{opening}\n\nText.\n\n{closing}"


def test_nothing_is_cut_without_a_sign():
    lines = ["Première phrase d'un texte libre.", "Meilleures salutations", *["Encore du texte." * 20] * 3]
    assert dossier.main_text(lines) == "\n\n".join(lines)


def test_unreadable_files_are_told(tmp_path):
    (tmp_path / "a.docx").write_text("no Word file")
    (tmp_path / "a.doc").write_text("old")
    for name in ("a.docx", "a.doc", "missing.pdf"):
        with pytest.raises(ValueError, match=name):
            dossier.read_file(tmp_path / name)


def test_an_application_is_found_under_its_other_names():
    typed = Application(company="Musée", title="Poste", date=dt.date(2026, 12, 4))
    texts = Dossier([new_document(typed.key(), "letter", "x")])
    typed.uid = "excel:1"  # given by the synchronisation
    assert texts.of(references(typed))
    post = Post("site:1", "s", {"fr": Version("Poste", "Musée", "", "https://jobs.example/1?utm_source=a")})
    saved = Application(url="https://jobs.example/1")
    assert references(post) & references(saved)


def test_what_the_user_wrote_is_never_replaced():
    texts, names = Dossier(), {"a"}
    assert texts.put(new_document("a", "letter", "AI", "", "ai"), names)
    assert texts.put(new_document("a", "letter", "file", "l.docx", "file"), names)
    assert [d.text for d in texts.of(names)] == ["file"]  # it is what was sent
    assert not texts.put(new_document("a", "letter", "AI 2", "", "ai"), names)
    assert not texts.put(new_document("a", "letter", "file", "l.docx", "file"), names)
    texts.put(new_document("a", "letter", "corrected", "l.docx"), names)
    assert not texts.put(new_document("a", "letter", "file 2", "l.docx", "file"), names)
    texts.remove(texts.of(names)[0])
    assert not texts.of(names) and not texts.put(new_document("a", "letter", "f", "l.docx", "file"), names)


def test_letters_of_the_workbook(tmp_path):
    word(tmp_path / "l.docx", LETTER)
    pdf(tmp_path / "l.pdf", LETTER)
    texts = Dossier()
    apps = [Application(company="A", title="B", letter="l.pdf"), Application(company="C", letter="no.pdf")]
    (document, names), = dossier.read_letters(apps, tmp_path, texts)
    assert document.source == "l.docx" and document.text == EXPECTED  # the source of the PDF
    texts.put(document, names)
    assert dossier.read_letters(apps, tmp_path, texts) == []


def test_answer_of_an_ai():
    entries = [{"id": "url:a", "kind": "letter", "file": "C:\\x\\l.docx",
                "text": "Anna\n3003 Bern\nMadame,\n\nTexte.\n\nCordialement\nLina"},
               {"id": "url:a", "kind": "?", "text": "x"}, {"id": 3, "text": "x"}, {"id": "b"}, "x"]
    answer = json.dumps({"format": dossier.ANSWER_FORMAT, "version": 1, "texts": entries})
    first, second = dossier.read_answer(f"Voici:\n```json\n{answer}\n```")
    assert (first.source, first.text, first.origin) == ("l.docx", "Madame,\n\nTexte.\n\nCordialement", "ai")
    assert second.kind == "letter"
    for wrong in ('{"format": "jobmarmot-texts", "texts": 3}', '{"format": "x"}', "?"):
        with pytest.raises(ValueError):
            dossier.read_answer(wrong)


def test_answer_is_read_once(home):
    folder = coverletters.letters_folder()
    folder.mkdir(parents=True)
    assert coverletters.new_answer(0) is None
    (folder / dossier.ANSWER).write_text("x", encoding="utf-8")
    text, time = coverletters.new_answer(0)
    assert text == "x" and coverletters.new_answer(time) is None


@pytest.mark.parametrize("lang, heading", [("fr", "Lettre de motivation"), ("de", "Motivationsschreiben")])
def test_texts_are_printed_in_the_annex(lang, heading):
    from pypdf import PdfReader
    app = Application(date=dt.date(2026, 12, 4), company="A", title="B", description="Annonce.")
    def printed():
        data = form.build_annex([app], "2026-12", {}, lang)
        return "\n".join(p.extract_text() for p in PdfReader(BytesIO(data)).pages)
    assert heading not in printed()
    app.documents = (new_document("a", "letter", "Madame,\n\nMon <texte> & moi."),)
    assert heading in printed() and "Mon <texte> & moi." in printed()
