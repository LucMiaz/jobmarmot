# Where are my data

Your data are on your computer. You do not have to set anything: JobMarmot keeps them in an **SQLite** file.

## What to choose

| Choice | For whom | To install |
| --- | --- | --- |
| **SQLite** (already chosen) | Almost everyone | Nothing |
| **CSV files** | You want to open the data in a spreadsheet, without a database | Nothing |
| **MariaDB or PostgreSQL** | You already have a server, or use several computers | A server |

If in doubt, keep SQLite. You can change later without losing anything.

## SQLite

SQLite is a database in a single file. It is part of JobMarmot: there is no program to install, no account and no password.

![The page of the storage. 1: leave "In a database". 2: SQLite is already in JobMarmot. 3: do not change the file.](images/assistant_storage.png)

If something else is chosen and you want SQLite:

1. Open **Settings → Data storage…**.
2. Choose **In a database**, then **SQLite (local file)** as the type.
3. Leave **Copy the present data to the new storage** ticked.
4. Click **Save**.

Do not put this file in a folder synchronised by OneDrive, kDrive or Dropbox. It could be copied half-written.

## Without a database: the CSV files

1. Open **Settings → Data storage…**.
2. Choose **In CSV files**. JobMarmot proposes a place; **Browse…** chooses another one.
3. Click **Save**.

JobMarmot creates several files in the same place. Close them in Excel before you use JobMarmot.

The Excel file of your applications exists in any case, also with SQLite. To only *read* your applications in Excel, you do not need CSV.

## A MariaDB or PostgreSQL server

This choice needs some knowledge of computing. First create a database and an account, as described under
[Database servers](../storage.md#database-servers). Then fill in the page:

![The page of the storage with a server, the fields explained.](images/server.png)

Click **Test the connection**, then **Save**. JobMarmot creates the tables itself.

## Make a backup

1. Close JobMarmot and Firefox.
2. Open the File Explorer, click in the address bar, type `%APPDATA%` and press Enter.
3. Copy the folder **JobMarmot** to a USB stick or an external disk.
4. Also copy the folder **JobMarmot** in your *Documents*: it holds the Excel file and the PDFs.

On a Mac, the first folder is `~/Library/Application Support/JobMarmot`; on Linux, `~/.config/JobMarmot`.

## Move to another computer

1. Make a backup on the old computer.
2. On the new one, put the two folders back in the same places.
3. [Install JobMarmot](install.md).
4. Check the places under **Settings → Files and folders…** and **Settings → Data storage…**. If your user name has changed, choose the
   files again with **Browse…**.

## Delete everything

If you uninstall JobMarmot, your data are kept. To delete them too, remove the two folders named under
[Make a backup](#make-a-backup), then remove the extension from Firefox.
