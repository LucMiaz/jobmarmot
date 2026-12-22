# JobMarmot

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/source/images/logo_dark.svg">
  <img src="docs/source/images/logo.svg" width="480"
       alt="JobMarmot: a marmot in a tie files a job application in a cabinet">
</picture>

Track your job applications from Firefox, and fill the Swiss form 716.007 f
(*Preuves des recherches personnelles effectuées en vue de trouver un emploi*)
for the ORP/RAV at the end of the month.

[![CI](https://github.com/lucmiaz/jobmarmot/actions/workflows/ci.yml/badge.svg)](https://github.com/lucmiaz/jobmarmot/actions/workflows/ci.yml)
[![Documentation](https://readthedocs.org/projects/jobmarmot/badge/?version=latest)](https://jobmarmot.readthedocs.io)

*Mode d'emploi en français : [docs/source/guide_fr.md](docs/source/guide_fr.md).*

![The extension on a job post](docs/source/images/popup.png)

## How it works

```
Firefox extension ──► bridge ──► SQLite │ MariaDB │ PostgreSQL │ CSV
                                                │
cover letters (Word) ───────────────►  application ──► Excel ──► ORP form (PDF)
```

1. **Extension.** Click its button on a job post. It reads the title, employer,
   place, contact, reference and description, and marks what it is not sure of.
   Come back later to add the interview or the rejection.
2. **Storage.** The application receives the post and keeps it in the database
   you chose. Nothing is sent anywhere else.
3. **Application.** It copies the applications to an Excel file you can edit,
   completes them from your cover letters, and fills the form with an annex
   holding the job descriptions.

## Installation

1. Download the application for your system from the
   [releases](https://github.com/lucmiaz/jobmarmot/releases) and unpack it.
2. Install the `.xpi` file of the same release in Firefox (142 or newer).
3. Open the application, click **Extension et base de données…**, then
   **Relier Firefox**.

Details, including the warnings of Windows and macOS for unsigned programs, are
in the [documentation](https://jobmarmot.readthedocs.io).

From the sources, with Python 3.10 or newer:

```console
pip install -e ".[all]"
jobmarmot              # open the window
jobmarmot register     # link the Firefox extension
```

## Command line

```console
jobmarmot status       # link with Firefox, storage, number of posts
jobmarmot sync         # copy the posts to the Excel file
jobmarmot pdf 2026-12  # fill the form of December 2026
```

## Development

```console
pip install -e ".[dev]"
pytest                   # application; databases need TEST_MARIADB / TEST_POSTGRESQL
npm install
npm test                 # extension, without a browser
npm run lint             # Mozilla's validator
npm start                # Firefox with the extension loaded
```

To release, set the version in `jobmarmot/__init__.py`,
`extension/manifest.json` and `CHANGELOG.md`, then push a tag:

```console
git tag v1.0
git push origin v1.0
```

GitHub Actions builds the application for Windows (x64, ARM64), Linux and macOS
(Apple silicon, Intel), signs the extension if the secrets are set (see
[Releasing](docs/source/development.md#releasing)), and publishes the release.

## Privacy

The extension reads a page only when you click its button, and passes the
result to the application on your computer. It contacts no server. Database
passwords are kept in the password store of the operating system.

## Use of generative AI

The code, tests and documentation were written with Claude (Anthropic) under
the direction of the author.

## Licence

[MIT](LICENSE). The form 716.007 f in `jobmarmot/data` is an official
document of the Swiss Confederation.
