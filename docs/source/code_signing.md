# Code signing policy

:::{note}
JobMarmot is applying to the SignPath Foundation. **The releases are not signed yet.** What
follows applies from the first signed release, whose notes will say so.
:::

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org).

Windows then shows *SignPath Foundation* as the publisher of JobMarmot.

## What is signed

The Windows installers, and the programs `JobMarmot.exe` and `jobmarmot-host.exe` inside
them and inside the portable archives. The libraries of other projects that come with them
are not signed as JobMarmot. Neither is `Uninstall.exe`, which the installer writes on your
computer.

Each file is built from the public [repository](https://github.com/lucmiaz/jobmarmot) by
GitHub Actions, on machines of GitHub, from the commit of the version tag. The steps are in
`.github/workflows/release.yml`. No file built elsewhere is signed.

## Who decides

| Role | Person |
| --- | --- |
| Committers and reviewers | [Luc T. Miaz](https://github.com/lucmiaz) |
| Approvers | [Luc T. Miaz](https://github.com/lucmiaz) |

Changes proposed by others are reviewed before they are merged. Every signature is approved
by hand for each release. The accounts on GitHub and SignPath use two-factor authentication.

## Privacy

See the [privacy policy](privacy.md). JobMarmot asks GitHub once a day for the number of the
latest version, which can be turned off. It transfers nothing else unless you ask for it.

## Reporting a problem

If a signed file does something this page or the documentation does not describe, please
[open an issue](https://github.com/lucmiaz/jobmarmot/issues) or write to the SignPath
Foundation at support@signpath.io.
