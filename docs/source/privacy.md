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

## The application

It keeps your applications, name, AVS number, signature and forms in files on your
computer. If you choose a MariaDB or PostgreSQL server, the applications go to that server,
which you name yourself; see [Who can read the password](storage.md#password).

It connects to the Internet in three cases only:

- **github.com**, once a day, to read the number of the latest version, and to download an
  update when you ask for it. GitHub sees your IP address, as for any visit. The menu
  **Settings** turns the daily check off.
- **linkedin.com**, when you click **Fetch the LinkedIn descriptions**, to read the
  public pages of the posts you saved.
- **The job sites you have ticked or added** under **Sites and RSS feeds…**, once a day, to read their
  posts. This only starts once you have given words to look for. The words never leave your
  computer: JobMarmot reads the whole lists and compares them itself. The sites see your IP
  address and the name JobMarmot.

## Your profile and an AI

The [profile](search.md#profile) made from your CV stays in the settings folder. JobMarmot contacts no
AI. If you give your CV or the files of the folder `ai` to one, its provider receives them: the
profile, the job posts, and the date, title, employer and result of your applications. They
hold no name, contact, note or AVS number.

(removing-your-data)=
## Removing your data

Uninstalling keeps the data, so that a new version finds it. Delete the folder
`%APPDATA%\JobMarmot` on Windows, `~/Library/Application Support/JobMarmot` on macOS or
`~/.config/JobMarmot` on Linux, and the Excel and PDF files. Removing the extension
deletes what it keeps in the browser. A database password is deleted in the password
store of the system, under *JobMarmot*.

Questions: [open an issue](https://github.com/lucmiaz/jobmarmot/issues).
