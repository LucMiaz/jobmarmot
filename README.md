# JobMarmot

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/source/images/logo_dark.svg">
  <img src="docs/source/images/logo.svg" width="480"
       alt="JobMarmot: a marmot in a tie files a job application in a cabinet">
</picture>

Track your job applications from Firefox or Edge, and fill the Swiss form 716.007 f
(*Preuves des recherches personnelles effectuées en vue de trouver un emploi*)
for the ORP/RAV at the end of the month, a form of another country, or the entries of
the [Job-Room](https://www.job-room.ch).

[![CI](https://github.com/lucmiaz/jobmarmot/actions/workflows/ci.yml/badge.svg)](https://github.com/lucmiaz/jobmarmot/actions/workflows/ci.yml)
[![Documentation](https://readthedocs.org/projects/jobmarmot/badge/?version=latest)](https://jobmarmot.readthedocs.io)

**Guide with pictures:** [Français](https://jobmarmot.readthedocs.io/en/latest/fr/index.html) ·
[Deutsch](https://jobmarmot.readthedocs.io/en/latest/de/index.html) ·
[Italiano](https://jobmarmot.readthedocs.io/en/latest/it/index.html) ·
[English](https://jobmarmot.readthedocs.io/en/latest/en/index.html)

![The extension on a job post](docs/source/en/images/popup.png)

## How it works

```
Browser extension ──► bridge ──► SQLite │ MariaDB │ PostgreSQL │ CSV
                                                │
cover letters (Word) ───────────────►  application ──► Excel ──► ORP form, other form or list (PDF)
                                                              └──► extension ──► Job-Room
```

1. **Extension.** Click its button on a job post. It reads the title, employer,
   address, contact, reference and description, and marks what it is not sure of. On
   LinkedIn, it also takes the link of the employer if the post has one, and the application completes the post from
   that page. Similar entries from two sites can be merged.
   Come back later to add the interview or the rejection.
2. **Storage.** The application receives the post and keeps it in the database
   you chose. Nothing is sent anywhere else.
3. **Application.** It copies the applications to an Excel file you can edit,
   completes them from your cover letters, and fills the form of your canton, signed
   if you wish, with an annex holding the job descriptions. Outside Switzerland, it
   fills your own PDF form or makes a plain list.
4. **New posts.** Once a day, the application reads several Swiss job sites and shows the
   posts that hold one of your words, exactly as you wrote them. With a profile made from your
   CV, it says how well each one fits.
5. **Job-Room.** If you report online, the extension fills the form of the website for
   each application. You check it and save it. The application lists beforehand which data are
   missing. The workload (full-time or part-time) is inferred from the post: by default
   the highest one, or the one closest to the percentage you prefer, or nothing if you would rather
   answer yourself. This is asked in the set-up, and can be changed under **Settings → Filling in the
   Job-Room…** ([details](docs/source/extension.md#job-room)).

## Installation

1. Download the application for your system from the
   [releases](https://github.com/lucmiaz/jobmarmot/releases). On Windows, open the
   `setup.exe` file.
2. Open the application and answer the questions of the assistant. Its last page installs
   the extension in Firefox (142 or newer).

That is all: the application links itself with the browsers of the computer. If you
start with the extension instead, its settings page offers the application to download.
Edge can use the extension once it is
[published in its store](docs/source/publishing.md).

Details, including the warnings of Windows and macOS for unsigned programs, are
in the [documentation](https://jobmarmot.readthedocs.io). Every menu is explained in
[Menus and settings](docs/source/en/menus.md).

From the sources, with Python 3.10 or newer:

```console
pip install -e ".[all]"
jobmarmot              # open the window
jobmarmot register     # link the browser extension
```

## Command line

```console
jobmarmot status       # link with the browser, storage, number of posts
jobmarmot sync         # copy the posts to the Excel file
jobmarmot pdf 2026-12  # make the document of December 2026
jobmarmot jobroom 2026-12  # hand the month to the extension
jobmarmot update       # is there a newer version?
```

## Development

```console
pip install -e ".[dev]"
pytest                   # application; databases need TEST_MARIADB / TEST_POSTGRESQL
npm install
npm test                 # extension, without a browser
npm run lint             # Mozilla's validator
npm start                # Firefox with the extension loaded
npm run chromium         # the extension for Edge, to load by hand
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
result to the application on your computer. It contacts no server. The
application asks GitHub once a day for the number of the latest version, which can
be turned off, and reads LinkedIn when you ask for the missing descriptions, or the pages
of the employers when you add a post that links to them (which can be turned off) or ask to complete your applications. If you choose so, it also asks Zefix and
OpenStreetMap for missing addresses, which sends them the employer and the town. Your
signature, your forms and your applications stay on your computer. Database
passwords are kept in the password store of the operating system. See the
[privacy policy](docs/source/privacy.md).

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org). The application to this programme is under
way, and the releases are not signed yet. See the
[code signing policy](docs/source/code_signing.md).

## Use of generative AI

The code, tests and documentation were written with Claude (Anthropic) under
the direction of the author.

## Licence

[MIT](LICENSE). The form 716.007 f in `jobmarmot/data` is an official
document of the Swiss Confederation. The font Inter is under the
[SIL Open Font License](jobmarmot/data/fonts/OFL.txt).
