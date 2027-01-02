# Use JobMarmot

## Save a job post

1. Open the job post in Firefox.
2. Click the button of JobMarmot, or press Alt+Shift+J.
3. Check what the extension has read in the page. An orange frame marks what it is not sure of: click a suggestion or type the right
   value.
4. If you have already applied, click **Today** next to *Applied on*.
5. Click **Save**.

![The extension on a job post. 1: your applications. 2: the settings. 3: filled in from the post. 4: orange frame, to check. 5: "Today" when you apply. 6: "Save".](images/popup.png)

You can click elsewhere at any time. What you have written is kept and comes back when you open the extension again on the same post.

A post without a date of application does not go on the form. It waits in the application, among the posts you kept.

## Note an answer

When you receive an invitation or a refusal, note it in one of these places:

- **In the application**: click the row, then **Interview**, **Rejected** or **Hired** above the table. A double-click on the row opens
  all details, with the dates and your notes.
- **In the extension**: open **My applications**, click the application and add the date.

![The list in the extension. 1: add an application by hand. 2: see only one status. 3: open an application.](images/applications.png)

## Add an application by hand

For a letter sent by post, a visit or a phone call, click **Add…** in the application (or press Ctrl+N). The employer or the job is
enough to save.

![The window of an application](images/editor.png)

## Write a cover letter

JobMarmot prepares the letter for a job post. It fills in the addresses, the reference and the subject, and you write the text.

Once, open **Settings → Cover letters…** and give your name and address. Also choose what is usually inserted and which files are
created.

1. In the tab **Posts found**, choose a post in the list **Kept** or **In preparation**, then click **Write the letter…**. For an
   application that is already recorded, this button is below the table.
2. Click **Start from a former letter…** to begin with a text you have already written. Words of the former post, such as the name of
   the employer, are in colour: replace them.
3. Check the data on the left. Untick what does not belong in this letter.
4. Click **Create the files**, and read the result before you send it.

![The window of the letter](images/letter.png)

The files go into your folder for letters. The text is kept with the post, also if you close the window before you have finished.

**The PDF** is made by Microsoft Word (on Windows), by LibreOffice or by LaTeX, so one of them has to be installed.

**Your own template:** JobMarmot holds one template for Word and one for LaTeX. In the settings, **Edit…** opens a copy, which you can
change as you like. **Add…** takes one of your files. Write fields in double braces into it, for example `{{recipient}}` for the address
and `{{body}}` for the text. **Fields of the templates…** shows the list.

## Keep the text of your letters

JobMarmot keeps a copy of the text you sent with each application. It stays even if you change the file for
another post, or delete it.

1. Click the application, then **Texts of the application…** below the table.
2. Click **Add a file…** and choose your letter (Word, PDF or LaTeX), or **New text** to paste an e-mail or the answers
   you gave in a form.
3. Read the text and correct it if needed. Everything is saved when you close the window.

Only the main text is kept, without addresses and signature. Letters of your folder for letters that JobMarmot has matched to an
application are read by themselves.

## The red or green line

The colour around a window says whether everything is saved:

- **red**: something is not saved yet;
- **green**: everything is saved, you can close.

A small star turns while JobMarmot is working.

## At the end of the month: the PDF for the ORP/RAV

1. Close the Excel file if it is open.
2. Open JobMarmot and choose the month.
3. Check the rows of the table.
4. Click **Create the PDF**.
5. Click **Open the folder**, read the PDF and send it to your ORP/RAV, at the latest on the 5th of the next month.

![The main window, with the buttons explained.](images/window.png)

The boxes above the button change the document:

| Box | Effect |
| --- | --- |
| **Attach the job descriptions** | Adds the texts of the posts at the end |
| **with your texts** | Adds your letters and e-mails too, but not the CV |
| **Insert the AVS number** | Prints your number |
| **Sign** | Adds your signature. Draw it first under **Settings → Signature…** |
| **Keep editable** | Leaves fields that you can still change |

:::{admonition} Tip
:class: tip

Does your ORP/RAV send you a form with your name and a barcode every month? Click **My forms → Add the PDF received from the ORP…** and
choose this file. JobMarmot then fills this document. Add the one of each month, because the barcode changes.
:::

The German and the Italian forms are not shipped with JobMarmot. It asks you once to download the official file and shows you where.

## At the end of the month: on job-room.ch

If you report your efforts online, the extension fills the form of the website for you.

1. In the application, choose the month and click **Check for the Job-Room…**. The list shows what each application lacks. Choose one and
   click **Complete…**.
2. Click **Prepare the Job-Room**.
3. In Firefox, sign in to [job-room.ch](https://www.job-room.ch), open the month and the form of a new entry.
4. Click the button of JobMarmot, then an application.
5. Check the form and save it yourself on the website. Then take the next one.

![The tab Job-Room. 1: the tab. 2: the month you prepared. 3: click to fill the form. 4: already filled in.](images/jobroom.png)

The extension never sends anything in your place. It keeps the month you chose, and the applications already filled in go to the end of
the list.

The workload is inferred from the post. **Settings → Filling in the Job-Room…** allows you to prefer another workload or to leave the
field empty, and to write "No contact person given" when the post names nobody. When a place has several postcodes (e.g. Zurich) and
yours is not known, choose it yourself in the list of the website.

### Posts seen on LinkedIn or Indeed

The Job-Room preferably receives the link of the employer. On LinkedIn, the extension takes the one of the button to apply, if the post
has one. For a post that is already saved, open it and go to the website of the employer, then click the button of JobMarmot. It
proposes **It is the same: complete it**, and adds the link, the reference number and the address to your application. Check them and
save.

When you save a new post of LinkedIn, Indeed or a similar site, JobMarmot reads the employer's page if the post leads there and
if the site allows it. It takes over the reference, the address and the contact person that are missing. The bottom of the window says
what was added: check it before you save. This can be turned off in the settings of the extension (⚙).

### Two entries for the same post

If you saved the same post on two sites, the extension asks you after saving and in the tab **My applications**:

- **Merge them** keeps one entry, with both links and the data of each. The second row also disappears
  from the Excel file at the next synchronisation.
- **They are two different jobs** leaves both, and the question does not come back.

Two applications with different dates are never proposed, since each of them counts for the ORP/RAV.

## Outside Switzerland

Choose **Outside Switzerland** as the canton. JobMarmot then makes a plain list. If your office has a PDF form of its own, add it with
**My forms → Add a PDF form…**.

## The Excel file

JobMarmot also keeps your applications in an Excel file, which you can change. Close it before you work in JobMarmot, because Windows
locks an open file. The changes go from one side to the other at the next start, or with **Import → Synchronise with the extension**. The
titles and values in the file are French.

More details are under [The application](../application.md) and [The extension](../extension.md).
