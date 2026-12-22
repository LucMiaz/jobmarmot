# Changelog

All notable changes to JobMarmot are listed here, newest first. Versions
follow [semantic versioning](https://semver.org/).

## 1.0.0 (2026-12-22)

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
