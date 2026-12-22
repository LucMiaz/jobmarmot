# Storage

The application keeps the posts in one of four places, chosen under **Extension et
base de données…**.

![Settings of the storage](images/settings.png)

| Type | Choose it if |
| --- | --- |
| SQLite | You use one computer. Nothing to install |
| MariaDB / MySQL | You already run a server, or use several computers |
| PostgreSQL | Same |
| CSV | You want to open the file directly |

Changing the type does not move the existing posts.

## SQLite and CSV

Only the path of the file is needed. Keep an SQLite file out of folders synchronised by
kDrive, OneDrive or Dropbox, which may copy it half-written. The Excel file can be in
such a folder.

Close a CSV file in Excel before saving from the extension, because Windows locks it.

## Database servers

Create a database and an account first.

PostgreSQL:

```sql
CREATE USER orp PASSWORD '…';
CREATE DATABASE jobmarmot OWNER orp;
```

MariaDB:

```sql
CREATE DATABASE jobmarmot;
CREATE USER orp@localhost IDENTIFIED BY '…';
GRANT ALL ON jobmarmot.* TO orp@localhost;
```

Then enter the server, port, database, user and password, and click **Tester et
enregistrer**. The table `orp_applications` is created on first use.

The password goes to the password store of the system (Credential Manager, Keychain,
Secret Service), not to the settings file. On a machine without one, set the
environment variable `JOBMARMOT_DB_PASSWORD`.

Tick **Connexion chiffrée (TLS)** if the server is on another machine. The certificate
of the server must then be valid.

## The table

One row per post; dates are of type `DATE`, the other columns are texts.

| Column | Content |
| --- | --- |
| `uid` | Identity of the post: `li:<number>` for LinkedIn, `url:<address>` otherwise |
| `status` | `saved`, `applied`, `interview`, `hired`, `rejected` or `withdrawn` |
| `title`, `company`, `location` | The job |
| `contact`, `contact_info` | Person, and phone or e-mail |
| `rate`, `ref`, `url`, `site`, `description` | From the post |
| `mode`, `assigned` | For the form: `électronique`, `lettre`, `visite`, `téléphone`; `oui` or `non` |
| `date_saved`, `date_applied`, `date_interview`, `date_rejected`, `date_hired` | Progress |
| `reason`, `notes` | Your remarks |
| `created_at`, `updated_at` | UTC time, as text |

The CSV file has the same columns.
