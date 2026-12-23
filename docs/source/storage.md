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

When you change the type, the applications of the Excel file are copied to the new storage.
Posts that are only saved, without an application date, stay in the old one.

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

In a database of another owner, an administrator gives the rights, connected to that
database:

```sql
GRANT ALL ON SCHEMA public TO orp;
```

MariaDB:

```sql
CREATE DATABASE jobmarmot;
CREATE USER orp@localhost IDENTIFIED BY '…';
GRANT ALL ON jobmarmot.* TO orp@localhost;
```

Then enter the server, port, database, user and password, and click **Tester et
enregistrer**. The table `orp_applications` is created on first use.

(password)=
### Who can read the password

The password goes to the password store of the system (Credential Manager, Keychain,
Secret Service). It is never written to the settings file, the log or the Excel file, and
the browser never receives it.

- Other users of the computer cannot read it.
- **A program started in your own session can.** This is how these stores work, and it is
  true of every program that remembers a password. Use an account that only has rights on
  this database, and a password you use nowhere else.
- If the system has no protected store, JobMarmot says so and asks before saving.
- `JOBMARMOT_DB_PASSWORD`, for machines without a store, can be read by every program of
  your session. Set with `setx` on Windows, it is kept unencrypted in the registry.

Tick **Connexion chiffrée (TLS)** if the server is on another machine. The certificate
of the server must then be valid. Without TLS, someone on the network could read the data,
or pretend to be the server and receive the password.

### If the connection fails

| Message | What to do |
| --- | --- |
| *la table … est verrouillée* | Another program has an open transaction, for example pgAdmin or DBeaver. Commit or cancel it |
| *permission denied* | Run the command shown with an administrator account |
| *n'a pas répondu* | Check the server name, the port, the firewall and the VPN |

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
