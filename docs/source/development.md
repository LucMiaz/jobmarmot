# Development

## Tests

```console
pip install -e ".[dev]"
pytest
npm install
npm test
npm run lint
```

The database tests run when these variables are set. **They empty the table** of the
database given.

```console
export TEST_POSTGRESQL=user:password@localhost:5432/test
export TEST_MARIADB=user:password@localhost:3306/test
```

The browser tests need Linux, Firefox, `xdotool`, `openbox` and Selenium:

```console
xvfb-run -s "-screen 0 1300x900x24" pytest tests/test_extension.py
```

The tests in Chrome need *Chrome for Testing*, since the ordinary Chrome refuses to load an
extension from the command line:

```console
CHROME_BIN=/path/to/chrome xvfb-run -s "-screen 0 1300x900x24" pytest tests/test_chromium.py
```

`npm start` opens a Firefox with the extension, reloaded at each change.

## Translations

The texts are written in French in the code, as `tr("Fichier créé: {path}")`. Each language
has a file in `jobmarmot/data/locale`, from the French text to the translated one. A test
fails when a text has no translation, or when its placeholders differ. The extension has its
own files in `extension/_locales`, and the Windows installer its texts in
`packaging/installer.nsi`. See {mod}`jobmarmot.i18n`.

## Releasing

1. Set the same version in `jobmarmot/__init__.py` and `extension/manifest.json`, and
   describe it at the top of `CHANGELOG.md`. A test checks that they agree.
2. Commit, then push a tag such as `v0.1` or `v0.1.2`, equal to that version.

The workflow `release.yml` checks the tag, packs the extension, builds and tests the
application on every system, makes the Windows installers and tries them, and publishes a
GitHub release. The installer is described in `packaging/installer.nsi`.

### Signing the extension

Firefox only installs extensions signed by Mozilla. Signing is free and does not list
the extension in the public catalogue.

1. Create an account on [addons.mozilla.org](https://addons.mozilla.org) and generate an
   [API key](https://addons.mozilla.org/developers/addon/api/key/).
2. In the GitHub repository, under *Settings → Secrets and variables → Actions*, add
   `AMO_JWT_ISSUER` (the key) and `AMO_JWT_SECRET` (the secret).

Releases then hold a signed `.xpi`, which is also placed inside the application. Mozilla refuses to sign the same version twice, so
a correction needs a new version. To sign from your computer:

```console
npx web-ext sign --source-dir extension --channel unlisted --api-key … --api-secret …
```

## Documentation

```console
pip install -e ".[docs]"
sphinx-build -W -b html docs/source docs/_build/html
```

Read the Docs builds it from `.readthedocs.yaml` once the repository is imported there.
