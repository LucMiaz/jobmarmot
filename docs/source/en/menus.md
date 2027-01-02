# Menus and settings

The menu bar is at the top of the window, and at the top of the screen on macOS. On Windows
and Linux, Alt and the underlined letter open a menu. The names below are those of the
English version; **Settings → Language** shows the same menus in French, German or Italian.

![The menus](images/menus.png)

## File

- **New application…** (Ctrl+N): opens an empty window for an application you type
  yourself, see [Adding an application](../application.md#adding-an-application).
- **Open the Excel file** (Ctrl+O): opens the file with your applications. If there is none
  yet, JobMarmot offers to create it.
- **Open the PDF folder**: opens the folder that receives the documents of the month.
- **Open the letters folder**: opens the folder of your cover letters.
- **Refresh** (F5): reads the Excel file again. Use it after you have changed and saved the
  file in Excel.
- **Quit**: closes JobMarmot. It asks first if an application is open with changes you have
  not saved.

## Import

Close the Excel file before you use this menu, because JobMarmot writes in it.

- **Synchronise with the extension**: brings the Excel file and the extension to the same
  state, in both directions.
- **Import a CSV file…**: reads the file written by the extension, or the export of
  ApplyTrack or Job Tracker.
- **Complete from the letters**: fills empty cells with the contact, address, reference and
  date found in your cover letters.
- **Complete from the employers' sites**: looks for the missing link, reference number and address,
  first in the saved texts and then on the page of the employer. LinkedIn, Indeed and the Job-Room
  are not read: JobMarmot lists the posts that you have to open yourself.
- **Fetch the LinkedIn descriptions**: reads the public page of each LinkedIn post that has
  no description yet. Posts that are closed may stay without one.

[Importing](../application.md#importing) explains what happens to values changed on both
sides, and how to name the letters.

## Job posts

- **Posts found…** (Ctrl+J): opens the tab with the job posts that match your words, see
  [New job posts](../job_posts.md). The first time, it asks what you are looking for.
- **Search now**: reads the sites again, without waiting for the next day.
- **Search criteria…**: the words, places and workload.
- **Sites and RSS feeds…**: the sites that are read. Tick or untick one, or add, change and remove web
  pages and RSS feeds of your own, see [Sites](../job_posts.md#sites).
- **Profile and matching…**: compares the posts with your qualifications, alone or with the help
  of an AI, see [Matching with your profile](../job_posts.md#profile).
- **Letters for the posts kept…**: has an AI adapt your cover letter to each post you kept, see
  [Cover letters](../job_posts.md#letters).
- **Search every day**: when ticked, reads the sites the first time JobMarmot opens each day.
  Nothing is read as long as you have given no words.

## Settings

Everything the assistant asks at the first start can be changed here.

**Name, AVS number and canton…** opens this window:

![Name, AVS number and canton](images/person.png)

The name and the AVS number are printed on the forms. They are kept in the Excel file, which
must be closed to change them. The canton chooses the form and its language.

**Files and folders…** says where JobMarmot reads and writes. An Excel file that already
holds a name and an AVS number brings them along.

![Files and folders](images/files.png)

**Data storage…** chooses where all your data are kept, in a database or in CSV files, and copies
them there. **Test the connection** changes nothing; **Save** tests too, and changes only if it works.
SQLite needs no setting; see [Storage](storage.md).

![Data storage](images/assistant_storage.png)

**Cover letters…** holds your name and address, what JobMarmot inserts into a letter, the files it creates and the templates.
See [Using JobMarmot](use.md).

**Filling in the Job-Room…** chooses what the extension writes on job-room.ch when the post does not say
it clearly, that is the workload and the contact person, and whether missing addresses are looked for in Zefix and OpenStreetMap. See [Job-Room](../extension.md#job-room).

![Filling in the Job-Room](images/assistant_jobroom.png)

**Browser and extension…** installs the extension and links the browser. The link is made by
itself when the application opens; the button is for the case that it did not work. The
button for Firefox is missing when the version was made without the signed extension.

The other entries:

- **Signature…**: draws your signature or takes it from a picture, see
  [Signature](../application.md#signature).
- **Language**: **Français**, **Deutsch**, **Italiano** or **English**. The window changes at
  once. The Excel file and the values in it stay French, because the form uses them; each
  document has a language of its own.
- **Appearance**: **Same as the system** follows the light or dark setting of your computer;
  **Light** and **Dark** choose one of them. On Windows, the menu bar itself stays light.
- **Colours**: **Simple**, **Astro**, **Grand Budapest**, **Zissou** or **Moonrise Kingdom**. Each
  has a light and a dark version, and the **Appearance** decides which one is shown. See
  [Colours](../application.md#colours).
- **Synchronise at each start**: when ticked, brings the Excel file and the extension to the
  same state each time JobMarmot opens, and after each import or change, also one made in the browser.
- **Check for an update every day**: when ticked, asks GitHub once a day for the latest
  version. A button appears at the top of the window if there is a newer one.
- **Set-up assistant…**: asks the questions of the first start again, with your present
  answers.

## Help

- **User guide…**: opens this guide in the language of JobMarmot.
- **Check for an update…**: asks GitHub for the latest version, and offers to install it.
- **About JobMarmot**: shows the version and the licence.

## Menus elsewhere in the window

- **A right-click on a row** of the table offers **Edit…**, **Open the job post** and the
  five statuses, like the buttons above the table. **Texts of the application…** shows your letters, and **Write the letter…** prepares a new one. **Back to the kept posts** is for a post you have
  not applied to after all.
- **My forms**, next to the document, adds a PDF form of your own and changes or deletes the
  one that is chosen. It also adds the
  official form 716.007 in German or Italian, and
  [the PDF received from the ORP](../application.md#the-pdf-received-from-the-orp). See
  [A form of your own](../application.md#a-form-of-your-own).
