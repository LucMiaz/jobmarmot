# The application

![The main window](en/images/window.png)

The window has two tabs: **My applications**, and **Posts found** with the
[new job posts](job_posts.md). This page follows the work of a month. [The menus](en/menus.md) lists every entry of the menu
bar.

## The first start

An assistant asks for the language, the files, your name, AVS number and canton, the database,
the [job posts](job_posts.md) to look for, the sites to read, and the browser. Without words to
find, no site is read. Each page is saved when you click **Next**. **Later** closes the assistant;
the values it proposes work.

![The assistant](en/images/assistant_language.png)

Every answer can be changed in the menu **Settings**. The Windows installer also asks for a
language, and the application starts with it.

The application, the installer and the extension speak French, German, Italian and English.
The extension follows the language of the browser. The Excel file stays French in all of
them, since the form 716.007 takes its values from there.

## Adding an application

Applications usually come from the extension. To type one yourself, click **Add…** above the
table, or press Ctrl+N. The date of today is proposed; an employer or a position is enough
to save. JobMarmot refuses an application that is already in the list.

## Importing

Everything here is in the menu **Import**.

**Synchronise with the extension** brings the Excel file and the extension to the same
state. With **Synchronise at each start** ticked, this happens each time the window
opens, after an import, and when you record an application in the browser. Close the Excel
file first.

A post saved with the extension appears in an open window by itself, under **Kept** in the tab
*Posts found*, whether the box is ticked or not.

- Every application of the Excel file appears in the extension, under **My applications**,
  and every application of the extension in the Excel file.
- What you change on one side reaches the other. If both sides changed the same value,
  the one of Excel stays, and the log tells you once.
- An application deleted on one side stays on the other, and is not created again. Delete
  it on both.
- *Hours* only exists in Excel; the extension keeps the rate instead.

Posts without a date of application are counted in the log but not copied. A letter
in your folder does not change that, since it may be a draft: say yourself when you have applied.

**Import a CSV file…** reads the file written by the extension, and the exports of
ApplyTrack and Job Tracker.

**Complete from the letters** reads the Word letters of the folder set under **Files
and folders…**. It takes the contact person, address, reference and date from each letter,
finds the matching row, and fills its empty cells. A letter without a row makes a new one.
Name the letters `YYYYMMDD_Employer_reference.docx`.

**Fetch the LinkedIn descriptions** completes rows that have a LinkedIn address but
no description.

## Changing an application

Choose a row of the table.

- The buttons **Pending**, **Interview**, **Hired**, **Rejected** and **Withdrawn**
  change its status at once. Several rows can be chosen with Ctrl or Shift.
- **Edit…** or a double-click opens a window with every value, the notes and the
  description. **Ctrl+S** saves.
- **Open the job post** opens the job post.

- **Back to the kept posts** is for a post you have not applied to after all, for example because a date
  was entered by mistake. The application loses its dates and its result, leaves the month, and the post
  is again under **Kept** in the tab *Posts found*. Its row stays in the Excel file, and is completed when
  you apply. The log shows the dates that were erased.

A right-click on a row offers the same.

![The window of an application](en/images/editor.png)

A refusal or a contract without date gets the one of today. If you then choose another
status, that date is erased, and the log shows what it was. Add the date of an interview
yourself.

Changes are written in the Excel file, which must be closed, and then sent to the
extension if **Import → Synchronise at each start** is ticked. Applications without
a date are not in the table; change them in the extension or in Excel.

(texts)=
## The texts of an application

**Texts of the application…** below the table, or in the menu of the right button, opens the texts sent with the
chosen application. For a post that is not applied to yet, **Texts…** in the list **In preparation** opens
the same window, and the texts follow the post into the application.

**Add a file…** reads Word (`.docx`), PDF, LaTeX (`.tex`) and text files. Of a letter, only the part from the salutation
to the closing is kept. Without a salutation, the text starts after the subject or the address, and if
JobMarmot finds neither, it keeps everything: read the result. A scanned PDF holds no text. LaTeX is not run;
JobMarmot knows the usual commands of letters and keeps the words of the others.

The letters whose file name is in the column *Lettre* of the Excel file are read from the folder for letters by
themselves. If a Word or LaTeX file of the same name lies beside a PDF, it is read instead. A text is read again when its
file changes, unless you have corrected or deleted it.

Tick **with your texts** beside **Attach the job descriptions** to print the letters, e-mails and answers after the
description of each post; a CV is never printed. Job-Room has no field for such texts, so nothing of them is
filled in there.

## The document of the month

Choose the month and the document, then click **Create the PDF**. The annex
holds the full descriptions. Check the PDF before sending it.

**Open the folder**, next to it, is grey as long as the month has no PDF. Once there is one, this
button is the blue one, and the date of the PDF is shown beside the month.

| Document | For |
| --- | --- |
| *ORP/RAV form 716.007* | The unemployment insurance, in French, German or Italian |
| *Plain list, any country* | Any office that has no form of its own |
| *My form* | A PDF form you have added |

The form 716.007 is the same in all of Switzerland, so the canton only chooses its
language. A canton with two languages gets the one of the application, if it is one of them;
change the document if your ORP uses the other. The form has 14 rows; more applications give a second form.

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

### The PDF received from the ORP

Some ORP send the form 716.007 f for each month, with your name, AVS number, month and a barcode
already printed, but without fields. Click **My forms → Add the PDF received from the ORP…** and choose
one or more of these files. JobMarmot reads the month printed on each, and from then on
fills this PDF when you create the one of that month. Nothing the ORP printed is changed.

The barcode has another number each month, so JobMarmot never uses it for another month. If a
month has no such PDF, the form shipped is used and the messages say so. More than 14
applications give a second copy of the same PDF. The files are kept in the folder `forms/orp` of the
settings, on your computer only.

### AVS number

Tick **Insert the AVS number** to print the number of the settings on the document and its annex. The
tick is set by default if there is a number. On the form 716.007 the number is always printed, never a
field. Without the tick its box stays empty. On the PDF received from the ORP the number is
already there and stays.

### Fields that stay editable

JobMarmot prints the values on the form and removes its fields, so that the PDF looks the same in
every PDF reader and nobody changes it by accident. Tick **Keep editable** if you want to correct
the PDF afterwards. Its look then depends on the reader: in Firefox, for example, the
digits of the dates are not quite in their cells. The plain list and the PDF received from the ORP
have no fields, so the tick changes nothing there.

### Signature

Click **Settings → Signature…** and sign in the frame with the mouse, a finger or a pen, or choose
the photo of a signature on white paper. Tick **Sign** to put it on the PDF. The
picture is kept in the settings folder of your computer as `signature.png`, and nowhere
else.

This is a picture of your signature, not a qualified electronic signature. Ask your
adviser if you are not sure that it is accepted.

### A form of your own

**My forms → Add a PDF form…** adds a PDF that can be filled in, for
example the one of an office in another country.

![What goes into each field](images/fields.png)

1. JobMarmot lists the fields, with the text printed next to them, and proposes what to
   write in each. The columns of a table are one line of the list.
2. Correct the lines, above all those marked *to check*. **Show the numbers in the
   PDF** opens the form with the number of its line in each field.
3. Choose the language and the format of the dates, look at the **Preview**, and click
   **Confirm and save**.

The form is then in the list of documents. It can be changed or deleted from the same
menu. A scanned form has no fields and cannot be filled; use the plain list with it.

## Job-Room

The Job-Room takes the applications one by one and has no import of a file. **Prepare the
Job-Room** therefore hands the month to the extension, which fills the form of the website
for you. See [The extension](extension.md#job-room).

**Check for the Job-Room…** lists the applications of a month, or of all months, with what they lack.
The column *Required* names the data without which the Job-Room refuses an entry, and *Useful* those that can
stay empty. **Complete…** opens the application, and **Open the job post** its page.

**Settings → Filling in the Job-Room…** chooses the [workload and the contact person](extension.md#job-room-options)
to write.

### Completing from the employers' sites

**Import → Complete from the employers' sites** looks for the link of the employer, the reference number and the
address that are missing. Only empty values are filled in. The sources are, in this order:

1. the text of the post that you saved;
2. your other applications at the same employer in the same town, for the address;
3. the page of the employer, if its address is known and the site allows programs to read it (`robots.txt`).

If an employer names several addresses, the one in the municipality of the job is taken. If none is there, the
address stays empty, since the seat of a company is often elsewhere.

(registers)=
#### Zefix and OpenStreetMap

If an address is still missing, two public services can be asked. **Settings → Filling in the Job-Room…** offers
three choices, and the set-up assistant asks for them as well:

- **Do not look for them** is the default.
- **Zefix** is the official index of the Swiss commercial registers. It holds the seats of companies and their registered
  branches. However, an ordinary office is not listed there.
- **Zefix, then OpenStreetMap** also finds offices and shops, as well as addresses abroad.

Only applications with a date of application, an employer and a town are looked up, at most 50 in each service at a
time, and one per second. The services receive the name of the employer and the town (with its postcode), and nothing else. The answers are
kept for 60 days in `registers.json` in the settings folder, so that the same question is not asked twice.

An address is taken if the name of the company is the same (apart from the legal form), if it lies in the town of the job,
and if no other address fits as well. Otherwise the field stays empty. The log names the service that gave the address; check it, since a
company can have moved or have an office that is not listed. Data from OpenStreetMap are
[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

The address of the search in OpenStreetMap can be changed with `nominatim_url` in `config.json`, e.g. for a server of your own.

LinkedIn, Indeed and the Job-Room are not read. For the applications of which only such an address is known, JobMarmot
shows the list: open them yourself, and [the extension completes them](extension.md#employer-link).

## Updates

JobMarmot asks GitHub once a day whether a newer version was released, and shows a button
at the top of the window if there is one. **Settings → Check for an update every
day** turns this off, and **Help → Check for an update…** checks at any time. With the Windows installer, JobMarmot downloads the new version, compares it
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
| Settings, SQLite file with all data unless you chose another [storage](storage.md), signature, added forms, log of the bridge | `%APPDATA%\JobMarmot` (Windows), `~/Library/Application Support/JobMarmot` (macOS), `~/.config/JobMarmot` (Linux) |
| Excel file, PDF, letters | Where you choose, under **Settings → Files and folders…** |

## Colours

**Settings → Appearance** chooses light, dark, or the same as the system, and **Settings → Colours** the
palette. Each palette has a light and a dark version. With **Same as the system**, JobMarmot changes from
one to the other within a few seconds when the system does.
The extension has its own choice, on its settings page.

In a job description, the colour tells what a section is about: the tasks, the profile, what is
offered, the employer, or how to apply. JobMarmot goes by the heading, so a section with an unusual
heading stays neutral. The words you search are marked in yellow.

The line around a window tells whether everything is saved:

- red: something is not saved yet, either typed in a window that is still open or being written;
- green: everything is saved;
- no colour: there was nothing to save since JobMarmot was opened.

If you close JobMarmot while it is writing, it waits for the end. Close it again to quit at once.
