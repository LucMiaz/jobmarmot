# Installation in detail

Most people only need the [guide with pictures](en/install.md), which also exists in [French](fr/install.md),
[German](de/install.md) and [Italian](it/install.md). This page adds what is needed for other cases.

## Application

Download the file for your system from the
[releases](https://github.com/lucmiaz/jobmarmot/releases).

| System | File |
| --- | --- |
| Windows, most computers | `…-windows-x64-setup.exe` |
| Windows on ARM (Snapdragon) | `…-windows-arm64-setup.exe` |
| Linux | `…-linux-x64.tar.gz` |
| Mac with Apple silicon (M1 and later) | `…-macos-apple-silicon.zip` |
| Mac with an Intel processor | `…-macos-intel.zip` |

The programs are not signed yet, so the system warns at the first start. See the
[code signing policy](code_signing.md).

Windows
: Open the file and choose a language. If SmartScreen appears, click *More info*, then *Run anyway*. The
  installer needs no administrator, adds JobMarmot to the Start menu and links it with
  the browsers. JobMarmot tells you when a new version is
  out and installs it, see [Updates](application.md#updates). To remove it, use
  *Settings → Apps*; the posts and the settings are kept.
: The `…-portable.zip` files hold the same application without installer. Unpack the
  whole folder where it will stay, since the browser will start it from there, and open
  `JobMarmot.exe`.

macOS
: Move `JobMarmot.app` to *Applications* **before** opening it. If macOS refuses
  to open it, allow it under *System Settings → Privacy & Security*.

Linux
: Unpack the archive and run `JobMarmot`. The browser of some distributions is a
  Snap or Flatpak package, which restricts access to other programs. If linking
  fails, use the package of Mozilla, Google or your distribution.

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

### Edge

The extension also works in Edge, version 120 or newer. It must be installed from the store
of Edge, where it is not published yet. To try it before, see
[Publishing](publishing.md#trying-it-in-edge).

### Firefox

Firefox 142 or newer is needed. Tick **Install the extension in Firefox** on the last
page of the Windows installer. On the other systems, open **Settings → Browser and
extension…** in the application and click **Install in Firefox**. Firefox then asks
whether to add it. The `.xpi` file of the release, opened with Firefox, does the same.

Firefox only keeps extensions signed by Mozilla. The box and the button are missing when
the release was made without a signature. If it holds a file named
`…-unsigned.zip` instead, there are two ways to use it:

- **For a test**, open `about:debugging#/runtime/this-firefox`, click *Load Temporary
  Add-on…* and choose `extension/manifest.json`. Firefox removes it when it closes,
  together with the drafts and the posts not yet sent to the application.
- **To keep it**, sign it yourself, see [Releasing](development.md#releasing). The
  Developer and Nightly editions of Firefox also accept the unsigned file, once
  `xpinstall.signatures.required` is set to `false` in `about:config`.

## Linking the two

1. Open the application. At the first start, an assistant asks its questions.
2. On the page *Data storage*, choose where to keep your data (see [Storage](storage.md)).
   SQLite works without any setting.
3. The application links itself with every browser of the computer when it opens. If the
   window says that the browser is not linked, click **Link the browser** under
   **Settings → Browser and extension…**. From the sources, this is always needed.
4. In the settings of the extension (⚙), click **Test**.

Open the application once after moving it to another folder, or after installing another
browser.
