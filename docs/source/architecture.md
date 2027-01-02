# Architecture

```text
  Browser                                 │ application
                                          │
  content/extract.js   candidates         │
        │                                 │
  ui/editor.js         form, suggestions  │
        │ every keystroke                 │
  background.js        drafts, queue      │
        │                                 │
  lib/bridge.js  ── native messaging ──►  native_host.py
                                          │     │
                                          │  storage/  sqlite, mariadb, postgresql, csv
                                          │     │
                                          │  sync.py ──► Excel ──► documents.py ──► PDF
                                          │                ▲
                                          │  letters.py ───┘
```

## Why a bridge

An extension cannot open a file or a database connection. A browser can start a program
registered on the computer and exchange messages with it (*native messaging*). This was
preferred to a local web server, which any page or program could try to reach. Only the
extension may start the bridge, and the database password never enters the browser. The
extension is recognised by its id, `jobmarmot@lucmiaz.github.io` in Firefox and the one
given by the store in Edge (`jobmarmot/chromium.py`).

## One extension for all browsers

`extension/` runs in Firefox as it is. `packaging/build_chromium.py` makes the version
for Edge, which only has another manifest and icons in PNG. Three differences
are handled in the code, each in one place: the name of the API (`lib/browser.js`), the
answers of the background script (`lib/messages.js`), and the download of the CSV file
(`background.js`).

## Reading a page

`content/extract.js` collects candidates from several readers, each with a confidence
between 0 and 1. `lib/suggest.js` groups equal values, adds 0.1 for each further source
that agrees, and decides:

| Confidence | Result |
| --- | --- |
| 0.8 and more | Filled in |
| 0.5 to 0.8 | Filled in and marked for checking |
| below 0.5 | Only suggested |

Two different values within 0.1 of each other are marked as well.

## New posts

`sources.py` reads the sites, one class for each kind, and returns posts of one form
(`posts.Post`) with all their languages. `posts.py` compares them with the words of the user on
this computer, and `postwindow.py` shows them. `webpage.py` reads the pages the user adds in
`searchpages.py`, by guessing which links are posts. To add a site, first check that its `robots.txt`
and its terms allow it. Then add a class with a method `read`, or a `Feed`, to `SOURCES`, and a
test with an answer of the same form that holds invented posts. A site for some people only belongs
in `FIELDS` of `moresites.py`, where it stays unticked; `Listing` reads the page of an employer
with nothing more than its address and the form of its links.

`profiles.py` compares the posts with the profile of the user and exchanges files with an AI;
`profilepage.py` is its window. `coverletters.py` and `letterpage.py` do the same for cover letters.
JobMarmot never calls an AI. The texts of `data/ai/` are the
instructions for it: change them together with what `Profile.from_text`, both functions `export` and `read_notes`
read and write.

`dossier.py` keeps the texts sent with the applications, reads them from files (`latex.py` for LaTeX) and from the answer of
an AI, and cuts the addresses; `dossierwindow.py` is its window. An application has several identities during its life, see
`dossier.references`.

A letter written in JobMarmot goes through three modules without a window. `letterfields.py` makes the values of the fields from a
post, in the language of the letter. `lettertemplates.py` puts them into a Word or LaTeX template; the one for Word is made in
`builtin_word`, and the one for LaTeX is `data/letters/letter.tex`. Both have the same layout, so change them together. `letterfiles.py`
writes the files and has Word, LibreOffice or LaTeX make the PDF. `letterwindow.py` holds the window and the page of the settings. A new
field needs an entry in `FIELDS` and a value in `values`.

`chatbots.py` holds the chats proposed, and notes in `chat.json` which text belongs into the one
just opened, and which files the user should add. Claude Desktop is opened with a link (`app_link`) that carries the text
and the folder. The extension asks the bridge for the note (`chat`).
`lib/chat.js` finds the message field by what it is and not by the site. Adding the files and sending the
message is left to the user, so no document passes through the extension.

## Data in the storage

`storage/tables.py` lists the tables, the same for every back end. `userdata.py` turns the objects of
the application into rows and back. Its `Keeper` reads everything once after the start, then writes only
the rows that have changed, in a thread, so that a slow server never blocks the window. Until the data
were read it writes nothing: an unreachable database must not be replaced by empty lists. The bridge
opens only the table it needs.

A new kind of data is a new `Table`, a function that makes its rows, and a line in `_data`.

## Drafts

Browsers destroy the popup without telling it. The popup therefore sends the whole form
to the background script at each change, and never waits for its own closing.
`tests/test_extension.py` types a word in a real Firefox, clicks elsewhere at once and
checks that the word is there again.

## Synchronisation

`sync.py` compares three values per cell: the one in the store, the one of the previous
synchronisation, and the one in Excel. The side that changed since then
gives its value to the other. The previous values are in a hidden sheet, `_sync`, of the
workbook, with a hash that names the store: a new store receives every row. See {py:mod}`jobmarmot.sync` for the rule.

## Documents

`documents.py` offers every kind of document behind one function. `form.py` fills the
official form, `report.py` draws the plain list, and `pdfforms.py` fills the forms added
by the user. `orppdf.py` draws on the PDF an ORP sent for the month, which has no fields, and
`cells.py` draws the texts and digits. All positions are those of the page *as the reader sees it*, in points from
the top left, because the pages of the form 716.007 are stored turned by 90°. An official
form in another language is matched with the French one field by field, by position.

## Job-Room

`jobroom.py` writes the month to the storage; the bridge gives it to the extension, and
`lib/jobroom.js` fills the open form. The fields are found by the stable part of
their names on the website. After a redesign of the site, a field that is not found is
listed for the user, never guessed, and `lib/jobroom.js` is the only file to correct. The
script never clicks the button that saves.

`addresses.py` splits an address into the fields of the form and joins them again; `lib/address.js` does the same in
the extension, and both are tested with `tests/address_cases.json`. `identifiers.py` and `lib/links.js` recognise job
sites, links of employers and numbers of posts in the same way (`tests/link_cases.json`). `completion.py` looks for
missing data, and never reads LinkedIn, Indeed or the Job-Room. `registers.py` asks Zefix and OpenStreetMap for
addresses, if the user wants it. `jobroom.gaps` says what an application lacks, which
`reviewwindow.py` shows.

## Updates

`update.py` reads the latest release from GitHub. The installer is only started if its
SHA-256 sum is the one of `SHA256SUMS.txt` in the same release. This finds a damaged
download. It does not protect against someone who can publish releases in the repository.

## Adding a storage

Write a sub-class of {py:class}`jobmarmot.storage.base.Store`, add it to
`open_store` and to `config.BACKENDS`, and to the `opener` fixture of
`tests/conftest.py`, which runs every storage through the same tests.

## Adding a site

Add an entry to `SITES` in `content/extract.js`, with the selectors of each field and a
confidence, and a saved page in `tests/pages`. Sites with schema.org data need none.
