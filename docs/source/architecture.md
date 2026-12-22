# Architecture

```text
  Firefox                                 │ application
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
                                          │  sync.py ──► Excel ──► form.py ──► PDF
                                          │                ▲
                                          │  letters.py ───┘
```

## Why a bridge

An extension cannot open a file or a database connection. Firefox can start a program
registered on the computer and exchange messages with it (*native messaging*). This was
preferred to a local web server, which any page or program could try to reach. Only the
extension with the id `jobmarmot@lucmiaz.github.io` may start the bridge, and the database
password never enters the browser.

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

## Drafts

Firefox destroys the popup without telling it. The popup therefore sends the whole form
to the background script at each change, and never waits for its own closing.
`tests/test_extension.py` types a word in a real Firefox, clicks elsewhere at once and
checks that the word is there again.

## Synchronisation

`sync.py` compares three values per cell: the one in the store, the one of the previous
synchronisation, and the one in Excel. The previous values are in a hidden sheet,
`_sync`, of the workbook. See {py:mod}`jobmarmot.sync` for the rule.

## Adding a storage

Write a sub-class of {py:class}`jobmarmot.storage.base.Store`, add it to
`open_store` and to `config.BACKENDS`, and to the `opener` fixture of
`tests/test_storage.py`, which runs every storage through the same tests.

## Adding a site

Add an entry to `SITES` in `content/extract.js`, with the selectors of each field and a
confidence, and a saved page in `tests/pages`. Sites with schema.org data need none.
