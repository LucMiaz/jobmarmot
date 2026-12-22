# Installation

## Application

Download the file for your system from the
[releases](https://github.com/lucmiaz/jobmarmot/releases).

| System | File |
| --- | --- |
| Windows, most computers | `…-windows-x64.zip` |
| Windows on ARM (Snapdragon) | `…-windows-arm64.zip` |
| Linux | `…-linux-x64.tar.gz` |
| Mac with Apple silicon (M1 and later) | `…-macos-apple-silicon.zip` |
| Mac with an Intel processor | `…-macos-intel.zip` |

Unpack it where it will stay, since Firefox will start it from there. The programs
are not signed with a paid certificate, so the system warns at the first start.

Windows
: Unpack the whole folder and open `JobMarmot.exe`. If SmartScreen appears,
  click *More info*, then *Run anyway*.

macOS
: Move `JobMarmot.app` to *Applications* **before** opening it. If macOS refuses
  to open it, allow it under *System Settings → Privacy & Security*.

Linux
: Unpack the archive and run `JobMarmot`. The Firefox of some distributions is a
  Snap or Flatpak package, which restricts access to other programs. If linking
  fails, use the Firefox package of Mozilla or of your distribution.

### From the sources

Python 3.10 or newer is needed, with Tkinter (`python3-tk` on Debian and Ubuntu).

```console
git clone https://github.com/lucmiaz/jobmarmot.git
cd jobmarmot
pip install -e ".[all]"
jobmarmot
```

On Windows, `packaging\run_windows.bat` does this with a double-click, and
`packaging\build_windows.bat` builds the program itself.

## Extension

Firefox 142 or newer is needed. Open the `.xpi` file of the release with Firefox and
accept the installation.

Firefox only keeps extensions signed by Mozilla. If the release holds a file named
`…-unsigned.zip` instead, there are two ways to use it:

- **For a test**, open `about:debugging#/runtime/this-firefox`, click *Load Temporary
  Add-on…* and choose `extension/manifest.json`. Firefox removes it when it closes,
  together with the drafts and the posts not yet sent to the application.
- **To keep it**, sign it yourself, see [Releasing](development.md#releasing). The
  Developer and Nightly editions of Firefox also accept the unsigned file, once
  `xpinstall.signatures.required` is set to `false` in `about:config`.

## Linking the two

1. Open the application and click **Extension et base de données…**.
2. Choose where to store the posts (see [Storage](storage.md)) and click
   **Tester et enregistrer**. SQLite works without any setting.
3. Click **Relier Firefox**.
4. In the settings of the extension (⚙), click **Test**.

Do step 3 again if you move the application to another folder.
