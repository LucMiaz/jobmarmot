# Install JobMarmot

This page describes the installation on Windows, step by step. For a Mac or Linux, go
[to the end of the page](#on-a-mac).

You need:

- a computer with Windows 10 or 11;
- the browser [Firefox](https://www.mozilla.org/en-GB/firefox/new/) (version 142 or newer), to save job posts with one click.
  The application also works without it.

You need neither an account nor the password of an administrator.

## Step 1: download

[Download JobMarmot for Windows](https://github.com/lucmiaz/jobmarmot/releases/latest){.download .windows-x64-setup}

The file arrives in the folder **Downloads** of your computer. Its name ends with `windows-x64-setup.exe`.

:::{admonition} Good to know
:class: note

If a page with a list of files opens instead, click in this list on the file whose name ends with `windows-x64-setup.exe`.

Some recent computers have a Snapdragon processor (ARM). Take [this file](https://github.com/lucmiaz/jobmarmot/releases/latest){.windows-arm64-setup}
then. If you take the wrong one, the installer tells you and changes nothing.
:::

## Step 2: open the file

Open the folder **Downloads** and double-click the file. Windows often shows a warning, because JobMarmot is still little known
and not signed yet. This is how to go on:

![Drawing of the warning of Windows. 1: click "More info". 2: click "Run anyway".](images/warning.png)

The picture is a drawing; the window may look a little different on your computer.

:::{admonition} Tip
:class: tip

If the browser already holds the file back, open the list of downloads, click the three dots next to the file and choose
**Keep**.
:::

## Step 3: install

The installer first asks for the language.

![Choice of the language. 1: choose your language. 2: click OK.](images/installer_language.png)

It then proposes a folder. You do not have to change anything.

![Choice of the folder. 1: change nothing. 2: click "Install".](images/installer_folder.png)

At the end, leave the two boxes ticked and click **Finish**.

![End of the installation. 1: "Open JobMarmot" stays ticked. 2: "Install the extension in Firefox" stays ticked if you use Firefox. 3: click "Finish".](images/installer_end.png)

## Step 4: accept the extension in Firefox

Firefox opens and asks whether to add JobMarmot. Click **Add**, then **OK**.

The button of JobMarmot is then behind the puzzle piece, at the top right of Firefox. To see it at all times, click the puzzle
piece, then the cogwheel next to JobMarmot, and choose **Pin to Toolbar**.

## Step 5: answer the questions

JobMarmot opens and asks its questions on eight pages. If you hesitate, keep what is proposed: everything can be changed later in
the menu **Settings**.

### Page 1: the language

![1: your language. 2: "Next" saves the page and opens the next one.](images/assistant_language.png)

### Page 2: the files

![1: the Excel file of your applications. 2: the folder of the documents for the ORP/RAV. 3: the folder of your cover letters. 4: you can leave everything as it is.](images/assistant_files.png)

### Page 3: your data

![1: your name. 2: your AVS number. 3: your canton. 4: go on.](images/assistant_person.png)

These data are printed on the form. They do not leave your computer.

### Page 4: where to keep the data

![1: leave "In a database". 2: SQLite is already in JobMarmot. 3: do not change the file. 4: go on.](images/assistant_storage.png)

Leave **SQLite**. It is already chosen and there is nothing to install. The other possibilities are explained under
[Where are my data](storage.md).

### Page 5: what you are looking for

![1: the jobs to find. 2: the titles to leave out. 3: the places. 4: the workload. 5: go on.](images/assistant_search.png)

JobMarmot can read job sites every day and show you the posts that hold one of your words. Write the jobs in all the languages you
read. If you do not want this, leave the first field empty.

### Page 6: the sites

![1: the sites read every day, four are ticked. 2: go on.](images/assistant_sites.png)

### Page 7: Job-Room

![1: the workload to write. 2: the workload you prefer. 3: the mention when the post names nobody. 4: missing addresses. 5: go on.](images/assistant_jobroom.png)

The extension can fill the form of job-room.ch for you. The website asks whether you applied for a full-time or a part-time job, which
is inferred from the post. You have three possibilities:

- **the highest workload** of the post (the default): 80-100 % becomes full-time;
- **the workload you prefer**: if you write 80, the same post becomes part-time;
- **leave the field empty**, and answer yourself each time.

In addition, a box allows JobMarmot to write "No contact person given" when the post names nobody. Without it, the field stays empty.

Finally, JobMarmot can look for the missing addresses of employers in **Zefix** (the official index of the Swiss commercial registers), or in
Zefix and then in **OpenStreetMap**. Nothing is looked for unless you choose it. If you do not use job-room.ch, simply go on.

### Page 8: the browser

![1: installs the extension in Firefox. 2: says whether the browser is linked. 3: ends.](images/assistant_browser.png)

The installation is finished. Now read how to [use JobMarmot](use.md).

## On a Mac

1. Download the file for your Mac: [with Apple silicon](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-apple-silicon} (M1
   and later) or [with an Intel processor](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-intel}. The Apple menu →
   **About This Mac** tells you which one you have.
2. Double-click the file, then drag `JobMarmot` into the folder **Applications** *before* you open it.
3. Double-click JobMarmot. If macOS refuses to open it, choose the Apple menu → **System Settings** → **Privacy & Security**, scroll
   down and click **Open Anyway**.
4. Answer the questions as in step 5. On page 8, click **Install in Firefox**.

## On Linux

1. Download [the archive](https://github.com/lucmiaz/jobmarmot/releases/latest){.linux-x64}, unpack it in its final place and open
   `JobMarmot`.
2. Answer the questions as in step 5.

If Firefox is installed as a Snap or Flatpak, it cannot always talk to the application. Then take the Firefox of Mozilla or the
package of your distribution.

## Edge

The extension is not in the store of Edge yet. Until then, use Firefox to save job posts, or add them by hand in the application
with **Add…**.

## Update or remove

- **Update**: when there is a new version, a button **Update…** appears at the top of the window. Close Firefox and click it.
- **Remove**: on Windows, open *Settings → Apps*, look for JobMarmot and choose *Uninstall*. Your data are kept. To delete them too,
  see [Where are my data](storage.md#delete-everything).

The portable version and the installation from the sources are described under [Installation in detail](../installation.md).
