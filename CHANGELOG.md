# Changelog

All notable changes to JobMarmot are listed here, newest first. Versions
follow [semantic versioning](https://semver.org/).

## 1.20 (unreleased)

### Added
- **Write the letter…** prepares the cover letter for a post kept or in preparation, or for an application. JobMarmot fills in the
  recipient, your address, the reference, the subject, the salutation and the date in the language of the post. You choose for each
  letter what is inserted.
- **Start from a former letter…** takes over the text of a letter you have already written. Words that belong to
  the former post, such as the name of the employer, are in colour until you replace them.
- The letter is created as a Word file, a LaTeX file and a PDF, in any combination. The PDF is made by Microsoft Word (on Windows) or
  LibreOffice, or by LaTeX. One of them has to be installed.
- **Settings → Cover letters…** holds your name and address, what is inserted by default, the files to create and the templates. One template
  for Word and one for LaTeX are included, with the same layout. You can change a copy of them or add your own.
- The name of the letter is added to the application when you record it with **I have applied…**.

### Fixed
- The closing "je vous adresse, Madame, mes salutations…" was not recognised, so that the signature stayed in the text that is kept.

## 1.19 (2027-01-02)

### Fixed
- A cover letter in the folder of the letters no longer turns a post that was only saved into an application of that date. It may be a
  draft. The post stays among those kept until you say that you have applied.

## 1.18 (2027-01-01)

### Added
- An application whose date was entered by mistake goes back among the posts kept, with the button **Back to the kept posts** below
  the table, or a right-click on its row. It leaves the month, the form and the Job-Room, and its row stays in the Excel file without date.
  When you apply later, the same row is completed.
- In the tab of the posts found, **Prepare** marks a post whose application you are working on. It is then in the list **In preparation**,
  between the posts kept and those applied to. The letters with an AI are offered for both lists.
- JobMarmot keeps a copy of the texts you sent: cover letter, e-mail, answers to a form. **Texts of the application…** below the table,
  or **Texts…** in the list **In preparation**, shows them and adds a Word, PDF, LaTeX or text file, or a text you paste. Addresses,
  date and signature are left out. The letters already named in the Excel file are read by themselves.
- **with your texts**, beside **Attach the job descriptions**, prints them in the annex of the document of the month. It is off by default.
- An AI that adapts your letters is asked to write the texts into `texts.json` too. JobMarmot reads this file by itself
  if the AI works on your computer, or with **Take over the texts…**.
- **Claude Desktop** can be chosen as AI. JobMarmot opens a task there with the text and the folder of the files, and reads the answer from
  the folder. A project of Claude can be added too; it opens without text and files, which JobMarmot then copies and shows.
- The instructions tell the AI to check every requirement of a post, and to say which essential ones are not met before it writes a letter.
- An AI can work in a PostgreSQL or MariaDB database with an account of its own, which cannot change applications. The documentation shows how to
  create it, and `DATABASE.md` among the files for an AI tells it what to do. What it writes appears in the open window.

### Changed
- **Show the files** is now called **Prepare the files**, which it always did.

### Fixed
- A post whose date of application was erased in the extension or in Excel did not come back among the posts kept.

## 1.17 (2027-01-01)

### Added
- The tables are sorted by a click on the heading of a column, e.g. by the score of the AI, the title or the place.
  A second click reverses the order, and a third one brings back the usual one. Empty cells come last.
- In the tab of the posts found, the list **All** shows the posts to look at, kept and dismissed together, and the column
  **Decision** says which is which. A post kept or dismissed by mistake is thus found quickly, and the buttons below
  the table change the decision.

### Fixed
- A post saved with the extension appears in the open window at once, and an application recorded in the browser reaches
  the table and the Excel file. Both needed a restart or a synchronisation by hand before.
- A post that its site had removed was lost when it was no longer kept. It now stays until the next search.

## 1.16 (2026-12-30)

### Added
- **Check for the Job-Room…** lists the applications that lack data for the Job-Room, for a month or for all.
- The extension answers the question of the Job-Room about the workload, which is inferred from the post. By
  default, the highest one is taken. **Settings → Filling in the Job-Room…** and the set-up assistant allow you
  to prefer a percentage or to leave the field empty.
- The same page has an option to write "No contact person given" when the post names nobody.
- The address of an employer is kept in separate fields: street, number, PO box, postcode, town and
  country. Existing applications are converted at the first synchronisation, and the Excel file gets the new columns.
- The link of the employer's post is kept beside the one of the job site, and is the one reported on the
  Job-Room. On LinkedIn, the extension takes it from the button to apply, as well as the number of the post if
  the link holds one.
- On the page of an employer, the extension offers to complete an application saved from a job site.
- **Import → Complete from the employers' sites** looks for missing links, reference numbers and addresses, and lists
  the posts of LinkedIn and Indeed that you have to open yourself.
- When a post is added from LinkedIn, Indeed or a similar site, the application reads the page of the employer it links to, if
  that site allows it, and completes the reference, address, contact person and description. The settings of the extension turn this off.
- The extension asks whether two similar entries, e.g. one from LinkedIn and one from the employer's site, are the
  same job, and merges them. The second row also leaves the Excel file.
- **Import → Complete from the employers' sites** can look for missing addresses in Zefix, or in Zefix and OpenStreetMap. This is off by default, and is
  chosen in the set-up assistant or under **Settings → Filling in the Job-Room…**.

### Changed
- In the tab *Job-Room* of the extension, the chosen month is kept when the window closes, and the applications already
  filled in go to the end.
- On the Job-Room, the postcode and town are chosen in the list of the website, or written in two fields for other
  countries. If several places match, the field is left to you.

## 1.15 (2026-12-29)

Version 1.14 was not published. This one holds all that is listed there.

### Added
- The application works with the extension from the store of Edge. **Settings → Browser and
  extension…** has a button that opens its page, which exists once Microsoft has accepted it.

### Fixed
- The Linux program closed at once when it was opened.
- Changing the palette while the star turned left the windows in the old colours.

## 1.14 (2026-12-28)

### Added
- **Settings → Colours** offers five palettes: *Simple*, close to the look until now, *Astro* with the
  colours of ChemCogitopia, and *Grand Budapest*, *Zissou* and *Moonrise Kingdom*, after films of
  Wes Anderson. Each has a light and a dark version, chosen under **Appearance** as before. The
  extension has the same choice on its settings page.
- The sections of the windows have a colour of their own, and so do those of a job description:
  tasks, profile, what is offered, the employer, and how to apply. JobMarmot recognises them by
  their headings in German, French, Italian and English.
- The table of applications shows interviews, engagements and negative answers in colour.
- With **Appearance → Same as the system**, JobMarmot follows the computer while it is open, and changes
  between the light and the dark version of the palette.
- Names of icons that some sites leave in their text, such as "chevron_right", are removed from the job
  descriptions, also from the posts already kept.
- The guide for users exists in French, German, Italian and English, with explained pictures of each step
  of the installation. **Help → User guide…** opens it.
- A line around a window is red while something is not saved, and green once it is. The bottom of
  the main window says it in words.
- A star turns on its orbit while something is loaded, searched or saved.
- In the extension, the list of applications can be filtered by status with a click, and a
  description is shown with its sections in colour. **Edit** opens it for changes.
- Releases can send the extension to the store of Edge by themselves, see *Publishing* in the documentation.
  The texts and screenshots for the store exist in the four languages.

### Changed
- Closing JobMarmot while it is still writing waits for the end. Asking a second time offers to
  quit at once.

## 1.13 (2026-12-28)

### Added
- **Insert the AVS number** decides whether the number goes into the PDF. It is ticked by default if the
  number is in the settings. The command `jobmarmot pdf` has the option `--no-avs`.

### Changed
- The form 716.007 shows the AVS number in one piece, as on the PDFs an ORP sends, and no
  longer digit by digit on grey boxes. It cannot be changed in the PDF, even with **Keep editable**.
- When cantons are given, posts abroad are hidden, whatever the tick for posts abroad says. It
  only counts when no place at all is given. To see posts abroad together with those of a canton,
  add the country, for example *BE, JU, France*.

### Fixed
- Posts outside the cantons wanted were still shown. A search for Aargau or Basel-Stadt also gave
  posts in Zurich: the SBB count Zurich and Aargau as one region, and every post of ETH Zurich,
  even those in Lugano or Singapore, counted as Zurich and Basel. JobMarmot now goes by the town
  that a post names, and finds its canton in the official list of Swiss localities. The posts of
  myScience and of employers with several offices get their place at the next search.

## 1.12 (2026-12-28)

### Added
- **Keep editable**, next to **Sign**, decides whether the fields of a form can still be changed in
  a PDF reader. Without the tick, which is the default, JobMarmot prints the values on the page and
  removes the fields. The command `jobmarmot pdf` has the option `--editable`.

### Fixed
- Firefox still printed the digits of the AVS number on top of each other, and cut off the third line
  of long texts, because it draws the fields of a form in its own way.

## 1.11 (2026-12-28)

### Added
- **My forms → Add the PDF received from the ORP…** keeps the form 716.007 f that an ORP sends for
  a month, already printed with the name, the AVS number, the month and a barcode. JobMarmot fills
  this very PDF, so that it keeps its look and its barcode. The barcode changes each month: add
  the PDF of each month, several at once if you wish.

### Fixed
- The digits of the AVS number and of the dates could be printed on top of each other on
  the form 716.007, depending on the version of the library pypdf. JobMarmot now draws all texts of
  this form itself, so that they look the same in every PDF reader.

## 1.10 (2026-12-27)

### Added
- **Job posts → Letters for the posts kept…** gives the posts you kept to an AI of your choice, with
  instructions to adapt your cover letter to each of them. Tick the posts, open the AI and
  add your letter. The same window opens from the tab of the posts, under **Kept**.

### Changed
- The tables of a new database are named `jobmarmot_…`. They were named `orp_…`, after the form.
  An existing database keeps its names.

## 1.9 (2026-12-27)

### Added
- **Settings → Data storage…** (before: **Database…**) switches between a database and CSV
  files at any time. It copies all data to the new storage if you wish, and never deletes the old
  one.

### Changed
- All your data are now in the storage you chose: besides the applications also the job posts, your
  decisions, your profile, the opinions of an AI, the search criteria and the month prepared for the
  Job-Room. A database has a table for each, listed under
  [Storage](https://jobmarmot.readthedocs.io/en/latest/storage.html). With CSV, each is a file.
- At the first start, the JSON files of version 1.8 are taken over and moved to the folder
  `before-1.9` of the settings. Several computers with the same database now share these data.
- **Open the profile** shows a copy. Take it back with **Choose a file…** after a change.

## 1.8 (2026-12-27)

### Added
- **Profile and matching…** opens the chat of your AI: Euria, Claude, ChatGPT, Mistral, or an
  address you add. On its page, click the button of the extension: it inserts the
  instructions and says which files to add. You add them and send the message yourself. Copying the
  text by hand still works.

### Changed
- The same window shows in three steps how to get a profile from an AI. The AI now asks for
  what it lacks before it writes the profile: cover letters, language levels, the posts you want
  and those you do not.
- The windows on macOS use the font of the system for the text.

## 1.7 (2026-12-26)

### Added
- **Job posts → Profile and matching…** compares the posts with your occupations, fields, skills,
  languages and degree. The best ones come first, and each post says what fits and what to
  check. An AI of your choice writes the profile from your CV, with instructions that JobMarmot
  gives you.
- The same window prepares files with which your AI can judge the posts itself, and shows its
  answer beside each post. JobMarmot itself sends nothing.
- The search criteria take towns, regions and countries besides cantons, for example
  *JU, Besançon, Sweden*. Two letters of a canton filter as before.

### Changed
- The list of posts is easier to read: every other row is shaded. The text of a post is divided
  into sections, with headings and lists.

## 1.6 (2026-12-26)

### Added
- 22 more sites for new job posts, proposed by field: the environment, research, universities,
  computing and pharma. None is read until you tick it, in the assistant of the first start or
  under **Job posts → Sites and RSS feeds…**. Among them are naturschutz.ch, Pro Natura, WSL,
  Eawag, Empa, PSI, most Swiss universities and SwissDevJobs.

### Changed
- JobMarmot waits as long between two pages as a site asks for in its `robots.txt`.
- Ticking a site no longer makes the list of sites jump.

## 1.5 (2026-12-25)

### Added
- JobMarmot looks for new job posts. It reads the federal portal, the SBB, publicjobs.ch
  (cantons, towns and institutions) and myScience (universities and research) once a day, and
  shows the posts that hold one of your words. Words are exact, so
  that *OFEV* no longer brings posts of the *OFEN*. Posts are kept or dismissed, and an
  application is recorded without typing. See the tab **Posts found** and the menu **Job posts**.
- **Open the folder**, next to **Create the PDF**, opens the folder of the documents. It is blue
  once the month has a PDF, and grey before.
- **Job posts → Sites and RSS feeds…** adds, changes and removes web pages and RSS feeds. A page
  is tested before it is added.
- The assistant of the first start also asks for the words to find and the sites to read.
- Posts saved with the extension and not applied to yet are shown there too, among those kept.
- The windows, the generated PDF pages and the extension use the fonts Inter, for text, and
  Georgia, for titles. Inter comes with JobMarmot; nothing is installed on the computer.
- The extension reads the posts of Job-Room and the SBB completely, and the employer on the
  federal portal.

### Changed
- The main window has two tabs, **My applications** and **Posts found**.

## 1.4.1 (2026-12-23)

### Added
- The application, the Windows installer and the extension speak French, German, Italian and
  English. The installer asks for the language, and **Settings → Language** changes it.
- An assistant asks for the files, the name, the canton, the database and the browser at the
  first start.
- Applications can be typed in the window, with **Add…** or Ctrl+N.
- The windows have a modern look, Sun Valley, light or dark like the system.
- A menu bar, with **File**, **Import**, **Settings** and **Help**. A page of the documentation
  and a part of the French guide explain every entry.
- Before a document without name or AVS number is generated, JobMarmot offers to add them.

### Changed
- The table has more room. All settings are in the menu **Settings**, each in a window of its
  own. A button appears at the top when a new version is available.
- A canton with two languages gets the form in the language of the application.
- On screens that Windows enlarges, the text is sharp instead of blurred.

## 1.3 (2026-12-23)

Version 1.2 was not published, because the test of its Windows installer failed.

### Added
- Applications can be changed in the window, without opening Excel. **Modifier…** or a
  double-click shows every value, with the description and the notes. The buttons above the
  table, or a right-click, change the status of one or several applications at once.
- The extension lists every application of the Excel file, also those typed by hand, read
  from a cover letter or imported from another tracker. What you change in Excel is sent
  to the extension too. **Importer de l'extension Firefox** is now **Synchroniser avec
  l'extension**.
- The extension runs in Edge too. Releases hold the file for its store.
- The settings of the extension offer the application to download, with the file for the
  computer and the steps to follow, and change by themselves once it is linked.
- The application links itself with every browser of the computer when it opens.
  **Relier Firefox** is now **Relier le navigateur**.
- Privacy policy and code signing policy. The release is ready to be signed by the SignPath
  Foundation.
- The Windows programs show their name and version in their properties.
- After a change of storage, the applications of the Excel file are copied to the new one.
- The settings say where the database password is kept and who can read it. JobMarmot asks
  before it uses a password store that is not protected, and warns about a server on the
  network without TLS.

### Changed
- A double-click opens the application instead of the job post, which has its own button.

### Fixed
- A change between refused and withdrawn, which share the box *négatif*, reaches the
  extension.
- The window stayed on "Connexion…" when a PostgreSQL connection broke after the login, for
  instance because another program had locked the table. Every failure is now explained,
  and the window stays usable meanwhile.
- MariaDB: a locked table made the application wait without end.
- PostgreSQL: databases that are not in UTF-8 are supported.
- An unexpected error is shown in the messages instead of being lost.

## 1.1 (2026-12-22)

### Added
- Installer for Windows, x64 and ARM64: Start menu entry, removal from the Windows
  settings, and the link with Firefox made at once. No administrator is needed.
- Releases made with Mozilla's signing keys hold the extension inside the application.
  Install it from the last page of the installer, with the button **Installer
  l'extension**, or with `jobmarmot extension`.
- Updates: the application looks once a day whether a newer version was released on
  GitHub. With the Windows installer, it downloads the new version, checks it and
  installs it; elsewhere it opens the download page. `jobmarmot update` does the check
  from the command line.
- Canton of residence, which chooses the language of the form 716.007. The French form
  is shipped; the German and Italian ones are added once from the official site.
- Signature, drawn in the application or taken from a picture, and put on the PDF when
  **Signer** is ticked.
- Other PDF forms, for example of another country: the application proposes what goes
  into each field, and the form is used once the proposals are confirmed.
- Plain list in French, German, Italian or English, in the style of the form, for places
  without a form of their own.
- Job-Room: **Préparer Job-Room** hands a month to the extension, which fills the form of
  job-room.ch one application at a time. You check and save each of them.
- Logo and icon. The windows of the application show it too.

### Changed
- The Windows `.zip` files, to use without installing, end in `-portable.zip`.
- `jobmarmot pdf` makes the document chosen in the window, or the one of `--document`.

## 1.0 (2026-12-22)

First version as a repository. Earlier versions were scripts kept next to the
Excel file.

### Added
- Firefox extension: reads a job post on LinkedIn, Indeed, jobs.ch, jobup.ch, on
  sites that publish schema.org data, and as well as it can on any other page.
  Doubtful values are marked and must be confirmed before saving.
- Progress of each application: date of application, interview, rejection and
  hiring, status, reason, notes.
- Edits are kept at every keystroke and come back when the extension is opened
  again.
- Storage in SQLite, MariaDB/MySQL, PostgreSQL or CSV, chosen in the application.
  Without the application, the extension writes a CSV file itself.
- Three-way synchronisation with the Excel file: changes made in the extension
  are followed, cells edited in Excel are kept.
- Excel columns "Entretien le", "Réponse négative le", "Engagement le", "Notes".
- Command line: `register`, `status`, `sync`, `pdf`.
- Builds for Windows (x64 and ARM64), Linux and macOS at each tag.

### Changed
- The application is called JobMarmot (formerly "ORP Preuves"). Settings of the
  former name are read until they are saved again.
- The program is a folder instead of a single file, so that Firefox can start
  the bridge quickly.
- The Excel file is replaced in one step; an interrupted save no longer damages it.
- "Statut ApplyTrack" is now "Statut" in new files. Existing files keep their header.

### Removed
- Direct reading of ApplyTrack's data in Chrome, Edge and Brave. CSV exports of
  ApplyTrack and Job Tracker can still be imported.

### Fixed
- The window no longer uses Tkinter from a background thread.
