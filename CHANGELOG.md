# Changelog

All notable changes to JobMarmot are listed here, newest first. Versions
follow [semantic versioning](https://semver.org/).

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
