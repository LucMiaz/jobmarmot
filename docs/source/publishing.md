# Publishing

## The store of Edge

Registration is free. Each release holds `jobmarmot-v…-edge.zip`, the file for the store.

The first publication is made by hand:

1. Register in the [Edge program](https://partner.microsoft.com/dashboard/microsoftedge/public/login)
   of Microsoft's Partner Center, with a personal Microsoft account and as *Individual*.
2. Click *Create new extension* and upload the file.
3. Find its id on the page *Extension overview*: 32 letters between a and p, named *CRX ID*. The
   *Product ID* and the *Store ID* are something else.
4. Write the id into `BROWSERS` in `jobmarmot/chromium.py`, and release a new version of the
   application. **Until then the application refuses the extension of the store**, because
   it only answers to ids it knows. The button **Install in Edge** then appears by itself.
5. Complete the listing with the texts, the logo and the screenshots in `packaging/edge`, and
   submit it with the file of that new version. The store wants a description and a logo in each
   of the four languages. The review takes up to seven business days.

Answers to the questions of the store:

| Question | Answer |
| --- | --- |
| Single purpose | Record job posts and the progress of job applications |
| `activeTab`, `scripting` | Read the job post, fill the form of job-room.ch, or insert the text prepared in the application into the AI chat the user opened from it, when the user clicks the button |
| `storage`, `unlimitedStorage` | Keep drafts and posts until the application has received them |
| `nativeMessaging` | Exchange the posts, and the text for an AI chat, with the JobMarmot application on the same computer |
| `downloads` | Write the applications to a CSV file, for use without the application |
| Remote code | None |
| Data handled | Website content and web history (the address of the saved posts) |
| Privacy policy | The page [Privacy policy](privacy.md) |

Say in the description that the desktop application is a separate download.

### Updating the store at each release

The workflow `release.yml` sends the new version to the store by itself once these three values
exist. It cannot make the first publication, nor change the texts of the listing.

1. In Partner Center, open *Publish API*, click *Enable*, then *Create API credentials*.
2. In the GitHub repository, under *Settings → Secrets and variables → Actions*, add:

   | Kind | Name | Value |
   | --- | --- | --- |
   | Secret | `EDGE_API_KEY` | The API key |
   | Secret | `EDGE_CLIENT_ID` | The Client ID |
   | Variable | `EDGE_PRODUCT_ID` | The *Product ID* of the page *Extension overview*; starts the update |

The API key expires after 72 days. Microsoft sends an e-mail before; create a new key then and
replace the secret. If the key has expired, only the last job of the release fails: replace the
secret and click *Re-run failed jobs*, or upload the file of the release by hand.

### Trying it in Edge

1. `python packaging/build_chromium.py --test` makes the folder `dist/chromium`.
2. Open `edge://extensions`, turn on *Developer mode*, click *Load unpacked* and choose that folder.

This copy has an id of its own that the application knows.

## Signing the Windows programs

The [SignPath Foundation](https://signpath.org) signs free software at no cost. The workflow
is ready; the signature starts when the variables below exist.

### Before the application

- The repository is public and has a release with the Windows installers.
- Two-factor authentication is on for GitHub.
- The [Code signing policy](code_signing.md) and the [privacy policy](privacy.md) can be read
  online.

Then fill in the form on [signpath.org/apply](https://signpath.org/apply).

### After the acceptance

1. Turn on two-factor authentication for SignPath.
2. In SignPath, link the project with the trusted build system *GitHub.com*, and install the
   GitHub App of SignPath for the repository.
3. Create two artifact configurations with the slugs `programs` and `installers`, from the
   files in `packaging/signpath`.
4. In the GitHub repository, under *Settings → Secrets and variables → Actions*, add:

   | Kind | Name | Value |
   | --- | --- | --- |
   | Secret | `SIGNPATH_API_TOKEN` | Token of a SignPath user who may submit requests |
   | Variable | `SIGNPATH_ORGANIZATION_ID` | Id of the organisation; starts the signature |
   | Variable | `SIGNPATH_PROJECT_SLUG` | Slug of the project |
   | Variable | `SIGNPATH_POLICY_SLUG` | Slug of the signing policy for releases |

5. Remove the note at the top of [Code signing policy](code_signing.md), and the sentence on
   unsigned programs in [Installation](installation.md) and in `open_win` of
   `extension/_locales`.

### At each release

SignPath asks for two approvals: first the programs, then, a few minutes later, the
installers. Each request waits two and a half hours. After that, approve nothing any more and
click *Re-run failed jobs* in GitHub.

A new certificate or program may still cause a SmartScreen warning until enough people have
installed it.

## macOS

The programs for macOS are not signed. Apple charges a yearly fee and only waives it for
organisations.
