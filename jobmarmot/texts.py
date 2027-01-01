"""Words printed on the documents, in German, French, Italian and English."""

from __future__ import annotations

#: Languages of the documents, with the name shown in the window.
LANGUAGES: dict[str, str] = {"fr": "français", "de": "allemand", "it": "italien", "en": "anglais"}

#: Names of the months, January first.
MONTHS: dict[str, list[str]] = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
           "septembre", "octobre", "novembre", "décembre"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
           "September", "Oktober", "November", "Dezember"],
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
           "settembre", "ottobre", "novembre", "dicembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"],
}

_ORDER = ("fr", "de", "it", "en")

#: Key → text in the order French, German, Italian, English.
_WORDS: dict[str, tuple[str, str, str, str]] = {
    "report": ("Recherches d'emploi", "Arbeitsbemühungen", "Ricerche di lavoro",
               "Record of job applications"),
    "name": ("Nom et prénoms", "Name und Vorname", "Cognome e nome", "Name"),
    "person_id": ("No d'assuré", "Versicherten-Nr.", "N. d'assicurato", "Personal number"),
    "month": ("Mois et année", "Monat und Jahr", "Mese e anno", "Month and year"),
    "date": ("Date", "Datum", "Data", "Date"),
    "company": ("Entreprise, adresse\nPersonne contactée, téléphone",
                "Firma, Adresse\nKontaktperson, Telefon",
                "Ditta, indirizzo\nPersona di contatto, telefono",
                "Employer, address\nContact, telephone"),
    "job": ("Description du poste", "Stellenbezeichnung", "Descrizione del posto", "Position"),
    "workload": ("Activité", "Pensum", "Attività", "Hours"),
    "full_time": ("à plein temps", "Vollzeit", "a tempo pieno", "full time"),
    "part_time": ("à temps partiel (%)", "Teilzeit (%)", "a tempo parziale (%)", "part time (%)"),
    "mode": ("Candidature", "Bewerbung", "Candidatura", "Applied"),
    "written": ("par écrit / en ligne", "schriftlich / online", "per iscritto / online",
                "in writing / online"),
    "visit": ("visite", "persönlich", "di persona", "in person"),
    "telephone": ("par téléphone", "telefonisch", "per telefono", "by telephone"),
    "result": ("Résultat", "Ergebnis", "Risultato", "Result"),
    "pending": ("en suspens", "noch offen", "in sospeso", "pending"),
    "interview": ("entretien", "Gespräch", "colloquio", "interview"),
    "hired": ("engagement", "Anstellung", "assunzione", "hired"),
    "rejected": ("négatif", "Absage", "negativo", "rejected"),
    "reason": ("Motif", "Grund", "Motivo", "Reason"),
    "signature": ("Signature", "Unterschrift", "Firma", "Signature"),
    "page": ("page", "Seite", "pagina", "page"),
    "annex": ("Annexe — descriptions des postes", "Beilage — Stellenbeschriebe",
              "Allegato — descrizioni dei posti", "Annex — job descriptions"),
    "annex_note": ("Annexe: descriptions des postes", "Beilage: Stellenbeschriebe",
                   "Allegato: descrizioni dei posti", "Annex: job descriptions"),
    "applied_on": ("Date de postulation", "Bewerbungsdatum", "Data della candidatura",
                   "Date of application"),
    "place": ("Lieu", "Ort", "Luogo", "Place"),
    "no_text": ("(description non enregistrée)", "(keine Beschreibung gespeichert)",
                "(descrizione non salvata)", "(description not saved)"),
    # The types of texts of jobmarmot.dossier.KINDS.
    "kind_letter": ("Lettre de motivation", "Motivationsschreiben", "Lettera di motivazione",
                    "Cover letter"),
    "kind_email": ("E-mail", "E-Mail", "E-mail", "E-mail"),
    "kind_answers": ("Réponses au formulaire", "Antworten im Formular", "Risposte al modulo",
                     "Answers to the form"),
    "kind_cv": ("CV", "Lebenslauf", "CV", "CV"),
    "kind_other": ("Autre texte", "Anderer Text", "Altro testo", "Other text"),
}


def word(key: str, lang: str) -> str:
    """One text in one language.

    Examples
    --------
    >>> word("reason", "de")
    'Grund'
    """
    return _WORDS[key][_ORDER.index(lang)]


def month_name(month: str, lang: str) -> str:
    """A month written out.

    Parameters
    ----------
    month : str
        ``"YYYY-MM"``.
    lang : str
        Key of :data:`LANGUAGES`.

    Examples
    --------
    >>> month_name("2026-12", "de")
    'Dezember 2026'
    """
    year, number = month.split("-")
    return f"{MONTHS[lang][int(number) - 1]} {year}"


#: Result of the workbook → key of the text.
RESULT_KEYS: dict[str, str] = {"en suspens": "pending", "entretien": "interview",
                               "engagement": "hired", "négatif": "rejected"}

#: Way of applying of the workbook → key of the text.
MODE_KEYS: dict[str, str] = {"électronique": "written", "lettre": "written",
                             "visite": "visit", "téléphone": "telephone"}

#: Workload of the workbook → key of the text.
ACTIVITY_KEYS: dict[str, str] = {"plein temps": "full_time", "temps partiel": "part_time"}
