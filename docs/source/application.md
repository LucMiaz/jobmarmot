# The application

![The main window](images/window.png)

## Importing

**Synchroniser avec l'extension** brings the Excel file and the extension to the same
state. With *À chaque ouverture* ticked, this happens each time the window opens and after
an import. Close the Excel file first.

- Every application of the Excel file appears in the extension, under **My applications**,
  and every application of the extension in the Excel file.
- What you change on one side reaches the other. If both sides changed the same value,
  the one of Excel stays, and the log tells you once.
- An application deleted on one side stays on the other, and is not created again. Delete
  it on both.
- *Activité* only exists in Excel; the extension keeps the rate instead.

Posts without a date of application are counted in the log but not copied, unless a
cover letter gives the date.

**Importer un CSV…** reads the file written by the extension, and the exports of
ApplyTrack and Job Tracker.

**Compléter depuis les lettres** reads the Word letters of the folder set above. It
takes the contact person, address, reference and date from each letter, finds the
matching row, and fills its empty cells. A letter without a row makes a new one. Name
the letters `YYYYMMDD_Employer_reference.docx`.

**Récupérer les descriptions LinkedIn** completes rows that have a LinkedIn address but
no description.

## Changing an application

Choose a row of the table.

- The buttons **En suspens**, **Entretien**, **Engagement**, **Négatif** and **Retirée**
  change its status at once. Several rows can be chosen with Ctrl or Shift.
- **Modifier…** or a double-click opens a window with every value, the notes and the
  description. **Ctrl+S** saves.
- **Ouvrir l'annonce** opens the job post.

A right-click on a row offers the same.

![The window of an application](images/editor.png)

A refusal or a contract without date gets the one of today. If you then choose another
status, that date is erased, and the log shows what it was. Add the date of an interview
yourself.

Changes are written in the Excel file, which must be closed, and then sent to the
extension if *À chaque ouverture* is ticked. Applications without a date are not in the
table; change them in the extension or in Excel.

## The document of the month

Choose the month, your canton and the document, then click **Générer le PDF**. The annex
holds the full descriptions. Check the PDF before sending it.

| Document | For |
| --- | --- |
| *Formulaire ORP 716.007* | The unemployment insurance, in French, German or Italian |
| *Liste simple, tous pays* | Any office that has no form of its own |
| *Mon formulaire* | A PDF form you have added |

The form 716.007 is the same in all of Switzerland, so the canton only chooses its
language. In the cantons with two languages, change the document if your ORP uses the
other one. The form has 14 rows; more applications give a second form.

Only the French form is shipped. The first time you choose the German or the Italian one,
JobMarmot opens the page of the unemployment insurance. Save the form 716.007 there and
choose the file; this is needed once.

| Status in the extension | Box of the form |
| --- | --- |
| Applied | en suspens |
| Interview | entretien |
| Hired | engagement |
| Rejected | négatif |
| Withdrawn | négatif, with the reason "Candidature retirée" |

If a newer edition of the form is published with the same field names, put it next to
the Excel file under its original name; it is then used instead of the one shipped.

### Signature

Click **Signature…** and sign in the frame with the mouse, a finger or a pen, or choose
the photo of a signature on white paper. Tick **Signer** to put it on the PDF. The
picture is kept in the settings folder of your computer as `signature.png`, and nowhere
else.

This is a picture of your signature, not a qualified electronic signature. Ask your
adviser if you are not sure that it is accepted.

### A form of your own

**Mes formulaires → Ajouter un formulaire PDF…** adds a PDF that can be filled in, for
example the one of an office in another country.

![What goes into each field](images/fields.png)

1. JobMarmot lists the fields, with the text printed next to them, and proposes what to
   write in each. The columns of a table are one line of the list.
2. Correct the lines, above all those marked *à vérifier*. **Montrer les numéros dans le
   PDF** opens the form with the number of its line in each field.
3. Choose the language and the format of the dates, look at the **Aperçu**, and click
   **Confirmer et enregistrer**.

The form is then in the list of documents. It can be changed or deleted from the same
menu. A scanned form has no fields and cannot be filled; use the plain list with it.

## Job-Room

The Job-Room takes the applications one by one and has no import of a file. **Préparer
Job-Room** therefore hands the month to the extension, which fills the form of the
website for you. See [The extension](extension.md#job-room).

## Updates

JobMarmot asks GitHub once a day whether a newer version was released. The box at the
bottom of **Extension et base de données…** turns this off, and **Mises à jour…** checks
at any time. With the Windows installer, JobMarmot downloads the new version, compares it
with the checksum published with it, closes, and starts its installer. Otherwise it opens
the download page.

## Command line

Available when installed with `pip`.

```console
jobmarmot status
jobmarmot sync --xlsx path/to/file.xlsx
jobmarmot pdf 2026-12 --out path/to/folder
jobmarmot pdf 2026-12 --document list:de --signed
jobmarmot jobroom 2026-12
jobmarmot update
```

## Files

| File | Place |
| --- | --- |
| Settings, SQLite file, signature, added forms, log of the bridge | `%APPDATA%\JobMarmot` (Windows), `~/Library/Application Support/JobMarmot` (macOS), `~/.config/JobMarmot` (Linux) |
| Excel file, PDF, letters | Where you choose, at the top of the window |
