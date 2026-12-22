# The application

![The main window](images/window.png)

## Importing

**Importer de l'extension Firefox** copies the posts to the Excel file. With *À chaque
ouverture* ticked, this happens each time the window opens. Close the Excel file first.

For each cell, the application remembers what the extension said last time:

- if you have not changed the cell, it follows the extension;
- if you have changed or emptied it in Excel, your version stays, and the log tells you
  once that the extension says something else;
- a row you deleted does not come back.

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

## The form

Choose the month and click **Générer le PDF**. The form has 14 rows; more applications
give a second form. The annex holds the full descriptions. Check and sign it before
sending it.

| Status in the extension | Box of the form |
| --- | --- |
| Applied | en suspens |
| Interview | entretien |
| Hired | engagement |
| Rejected | négatif |
| Withdrawn | négatif, with the reason "Candidature retirée" |

If a newer edition of the form is published with the same field names, put it next to
the Excel file under its original name; it is then used instead of the one shipped.

## Command line

Available when installed with `pip`.

```console
jobmarmot status
jobmarmot sync --xlsx path/to/file.xlsx
jobmarmot pdf 2026-12 --out path/to/folder
```

## Files

| File | Place |
| --- | --- |
| Settings, SQLite file, log of the bridge | `%APPDATA%\JobMarmot` (Windows), `~/Library/Application Support/JobMarmot` (macOS), `~/.config/JobMarmot` (Linux) |
| Excel file, PDF, letters | Where you choose, at the top of the window |
