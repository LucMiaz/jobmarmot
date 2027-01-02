# Privacy policy

JobMarmot is free software without account, advertising or statistics. The author
receives no data.

## The extension

It reads a page only when you click its button or press its shortcut: the title, text and
address of the job post. What you save goes to the JobMarmot application on the same
computer, or, if you choose so, to a CSV file in your download folder. Until then, drafts
and waiting posts stay in the browser. The extension contacts no server.

On job-room.ch, it writes the application you choose into the open form. It never sends
the form.

If you open the chat of an AI from the application, the extension puts the instructions for it
into that page when you click its button. It does so on that site only, within an hour. The text holds
nothing about you. The extension neither reads nor adds your documents: you add them yourself.

## The application

It keeps your applications, name, AVS number, signature and forms in files on your
computer. If you choose a MariaDB or PostgreSQL server, the applications, the job posts, your
decisions, your profile, the texts of your letters, the address you give for your letters and your search criteria go to that server, which you name yourself; see [Who can read the password](storage.md#password).

It connects to the Internet in five cases only:

- **github.com**, once a day, to read the number of the latest version, and to download an
  update when you ask for it. GitHub sees your IP address, as for any visit. The menu
  **Settings** turns the daily check off.
- **linkedin.com**, when you click **Fetch the LinkedIn descriptions**, to read the
  public pages of the posts you saved.
- **The sites of employers**, when you click **Complete from the employers' sites**, to read the pages of the
  posts whose address you saved. The page of one post is also read when you open the extension on a post of LinkedIn, Indeed or a similar site that
  links to it; the settings of the extension turn this off. The sites see your IP address and the name JobMarmot.
- **Zefix (lindas.admin.ch) and OpenStreetMap (nominatim.openstreetmap.org)**, if you have chosen so under **Filling in
  the Job-Room…**, at the same click. They receive the employer and the town of the applications without address, one at a
  time, and see your IP address and the name JobMarmot. This is off by default. Zefix also receives the employer and the
  town of one post when you click the button that looks for the address in the window of a letter.
- **The job sites you have ticked or added** under **Sites and RSS feeds…**, once a day, to read their
  posts. This only starts once you have given words to look for. The words never leave your
  computer: JobMarmot reads the whole lists and compares them itself. The sites see your IP
  address and the name JobMarmot.

## Your profile and an AI

The [profile](job_posts.md#profile) made from your CV is kept in the [storage](storage.md) you chose. JobMarmot contacts no
AI itself; it opens the page of the one you choose in your browser. If you give your CV or cover
letters to an AI, its provider receives them as they are. The files of the folder `ai` hold the
profile, the job posts, and the date, title, employer and result of your applications, but no name,
contact, note or AVS number. The folder `ai-letters` holds the posts you ticked for a cover letter,
as the employers published them, and the profile. The letter you add yourself holds your name and address.
The AI can leave the texts of the letters there, in `texts.json`. For Claude Desktop, the same folders are in
`JobMarmot` in your user folder. An AI with [an account in your database](storage.md#ai-access) reads what you
have granted to it, and its provider sees what it reads.

(removing-your-data)=
## Removing your data

Uninstalling keeps the data, so that a new version finds it. Delete the folder
`%APPDATA%\JobMarmot` on Windows, `~/Library/Application Support/JobMarmot` on macOS or
`~/.config/JobMarmot` on Linux, the folder `JobMarmot` in your user folder if there is one, and the Excel and PDF files. If you chose CSV files or a server,
delete the files or the tables `jobmarmot_…` (`orp_…` in
older databases) there as well. Removing the extension
deletes what it keeps in the browser. A database password is deleted in the password
store of the system, under *JobMarmot*.

Questions: [open an issue](https://github.com/lucmiaz/jobmarmot/issues).
