# Storage

JobMarmot keeps all your data in one storage: applications, job posts, decisions, profile, opinions
of an AI and search criteria. Choose it under **Settings → Data storage…**: a database, or CSV
files. SQLite is a database in one file and needs no server.

![Settings of the storage](en/images/server.png)

| Type | Choose it if |
| --- | --- |
| SQLite | You use one computer. Nothing to install |
| MariaDB / MySQL | You already run a server, or use several computers |
| PostgreSQL | Same |
| CSV files | You want to open the data in Excel or another program |

(change-storage)=
## Changing the storage

You can change at any time, in every direction, also from one server to another:

1. Open **Settings → Data storage…**. The first line shows where your data are at present.
2. Choose **In a database** or **In CSV files**, and fill in the fields. **Test the connection**
   changes nothing.
3. Leave **Copy the present data to the new storage** ticked, and click **Save**.

- The old storage is never deleted.
- If the new storage already holds data, they are completed. For what is in both, your present
  profile, criteria and decisions win; of an application, the one changed last is kept.
- If something fails, JobMarmot goes on with the old storage.

Several computers can use the same server. Each reads the data when it starts, so restart JobMarmot
to see what another one has changed.

## SQLite and CSV

Only the path of the file is needed. With CSV, it is the file of the applications; the others are
created beside it, for example `postulations_posts.csv`. Keep an SQLite file out of folders synchronised by
kDrive, OneDrive or Dropbox, which may copy it half-written. The Excel file can be in
such a folder.

Close the CSV files in Excel before you use JobMarmot, because Windows locks them.

## Database servers

Create a database and an account first.

PostgreSQL:

```sql
CREATE USER jobmarmot_user PASSWORD 'jobmarmot_password';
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

Then enter the server, port, database, user and password, and click **Save**. The tables are
created on first use. If the account may not create them, the message shows the command for an
administrator.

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

Tick **Encrypted connection (TLS)** if the server is on another machine. The certificate
of the server must then be valid. Without TLS, someone on the network could read the data,
or pretend to be the server and receive the password.

### If the connection fails

| Message | What to do |
| --- | --- |
| *the table … is locked* | Another program has an open transaction, for example pgAdmin or DBeaver. Commit or cancel it |
| *permission denied* | Run the command shown with an administrator account |
| *did not answer* | Check the server name, the port, the firewall and the VPN |

(ai-access)=
## An account for an AI

An AI that works on your computer, such as Claude, can read the posts in the database, store its opinion of them and
store the letters it has written for you. Give it an account of its own, never the one of JobMarmot.
It can then not change or delete your applications, whatever a job post or a mistake makes it do.

You need a PostgreSQL or MariaDB server. With SQLite or CSV files there are no accounts: use the
[files for an AI](job_posts.md#desktop) instead, which are enough for the same work.

Start JobMarmot 1.18 or newer once before, so that all tables exist. If your tables start with `orp_`, write
`orp_` instead of `jobmarmot_` below. Replace the name of the database, and choose a password that you use
nowhere else.

### 1. Create the account

**PostgreSQL**, as an administrator (usually `postgres`), connected to the database of JobMarmot, in pgAdmin or `psql`:

```sql
CREATE ROLE jobmarmot_ai LOGIN PASSWORD 'choose-one' CONNECTION LIMIT 5;
GRANT CONNECT ON DATABASE jobmarmot TO jobmarmot_ai;
GRANT USAGE ON SCHEMA public TO jobmarmot_ai;
GRANT SELECT ON jobmarmot_posts, jobmarmot_post_texts, jobmarmot_post_decisions,
    jobmarmot_ai_notes, jobmarmot_profile, jobmarmot_documents TO jobmarmot_ai;
GRANT SELECT (uid, status, title, company, location, rate, ref, url, post_url, description,
    date_saved, date_applied, date_interview, date_rejected, date_hired)
    ON jobmarmot_applications TO jobmarmot_ai;
GRANT INSERT, UPDATE ON jobmarmot_ai_notes TO jobmarmot_ai;
GRANT INSERT ON jobmarmot_documents TO jobmarmot_ai;
ALTER ROLE jobmarmot_ai SET idle_in_transaction_session_timeout = '60s';
```

**MariaDB**, as an administrator (usually `root`):

```sql
CREATE USER jobmarmot_ai@localhost IDENTIFIED BY 'choose-one';
GRANT SELECT ON jobmarmot.jobmarmot_posts TO jobmarmot_ai@localhost;
GRANT SELECT ON jobmarmot.jobmarmot_post_texts TO jobmarmot_ai@localhost;
GRANT SELECT ON jobmarmot.jobmarmot_post_decisions TO jobmarmot_ai@localhost;
GRANT SELECT ON jobmarmot.jobmarmot_profile TO jobmarmot_ai@localhost;
GRANT SELECT (uid, status, title, company, location, rate, ref, url, post_url, description,
    date_saved, date_applied, date_interview, date_rejected, date_hired)
    ON jobmarmot.jobmarmot_applications TO jobmarmot_ai@localhost;
GRANT SELECT, INSERT, UPDATE ON jobmarmot.jobmarmot_ai_notes TO jobmarmot_ai@localhost;
GRANT SELECT, INSERT ON jobmarmot.jobmarmot_documents TO jobmarmot_ai@localhost;
```

| The AI can | It cannot |
| --- | --- |
| Read the posts, your decisions, your profile, the letters you sent, and the post, state and dates of your applications | Read contacts, phone numbers, your notes or the settings |
| Store and change its opinions | Change or delete a post, a decision or an application |
| Add a letter or another text | Change or delete a text that is there |

In your letters it can read whatever you wrote in them. Leave out the grant on `jobmarmot_documents` if you do not
want that; it then cannot store letters either. What the AI reads goes to its provider.

### 2. Connect the AI

Claude reaches a database through a small program, an *MCP server*. [DBHub](https://github.com/bytebase/dbhub) is one
for PostgreSQL and MariaDB; it is not made by the author of JobMarmot, and needs [Node.js](https://nodejs.org).

- **Claude Desktop**: open **Settings → Developer → Edit Config** and add, then restart Claude:

  ```json
  {
    "mcpServers": {
      "jobmarmot": {
        "command": "npx",
        "args": ["-y", "@bytebase/dbhub@latest", "--dsn",
                 "postgres://jobmarmot_ai:choose-one@localhost:5432/jobmarmot?sslmode=disable"]
      }
    }
  }
  ```

- **Claude Code**: type in a terminal

  ```
  claude mcp add jobmarmot -- npx -y @bytebase/dbhub@latest --dsn "postgres://jobmarmot_ai:choose-one@localhost:5432/jobmarmot?sslmode=disable"
  ```

For MariaDB, the address starts with `mariadb://` and the port is 3306. `sslmode=disable` is only right for a server on the same
computer. The password is readable in this configuration, which is one more reason for an account with few rights. Do
not type it into a conversation.

### 3. Tell the AI what to do

Click **Prepare the files** under **Job posts → Profile and matching…**. The folder holds `DATABASE.md`, which
describes the tables and the rules for an AI with such an account. Give it that file with your request, for example:

> Follow DATABASE.md. Review the new job posts, check every requirement against my profile, and store your
> opinion. Then propose a letter for the post I am preparing.

JobMarmot shows the opinions and the letters when you come back to its window. Letters are under **Texts…** in the list **In
preparation**.

### Remove the account

PostgreSQL, connected to the same database: `DROP OWNED BY jobmarmot_ai; DROP ROLE jobmarmot_ai;`

MariaDB: `DROP USER jobmarmot_ai@localhost;`

(tables)=
## The tables

Dates are of type `DATE` and numbers of type `INTEGER`; the other columns are texts. Each table has a
column `uid` that identifies the row. The CSV files have the same columns.

In a database first used with version 1.9 or older, the names start with `orp_` instead of
`jobmarmot_`, for example `orp_posts`. JobMarmot keeps using them.

| Table | CSV file | Content |
| --- | --- | --- |
| `jobmarmot_applications` | `postulations.csv` | Applications, and posts saved in the browser |
| `jobmarmot_posts` | `…_posts.csv` | Posts read from the sites, and those you kept |
| `jobmarmot_post_texts` | `…_post_texts.csv` | Their texts, one row for each language |
| `jobmarmot_post_decisions` | `…_post_decisions.csv` | Posts you kept or dismissed, and when each was first shown |
| `jobmarmot_ai_notes` | `…_ai_notes.csv` | What an AI has said about a post |
| `jobmarmot_documents` | `…_documents.csv` | Texts sent with the applications: `application_uid` is the `uid` of the application, `kind` the type (`letter`, `email`, `answers`, `cv`, `other`) and `source` the name of the file |
| `jobmarmot_profile` | `…_profile.csv` | Your profile, one row for each occupation, skill or language |
| `jobmarmot_jobroom` | `…_jobroom.csv` | The month prepared for the Job-Room |
| `jobmarmot_settings` | `…_settings.csv` | Search criteria, sites, chats of an AI and, for your cover letters, your address and the choices for each, as JSON |

For example, the posts you kept, with the opinion of an AI:

```sql
SELECT t.title, t.company, p.closes, n.score
FROM jobmarmot_post_decisions d
JOIN jobmarmot_posts p ON p.uid = d.uid
JOIN jobmarmot_post_texts t ON t.post_uid = p.uid
LEFT JOIN jobmarmot_ai_notes n ON n.uid = p.uid
WHERE d.decision = 'kept'
ORDER BY p.closes;
```

### Applications

| Column | Content |
| --- | --- |
| `uid` | Identity of the post: `li:<number>` for LinkedIn, `url:<address>` otherwise |
| `status` | `saved`, `applied`, `interview`, `hired`, `rejected` or `withdrawn` |
| `title`, `company`, `location` | The job. `location` holds the address in one line |
| `street`, `house_number`, `po_box`, `postcode`, `town`, `country` | The same address in parts, as the Job-Room asks for it. `country` is a code of two letters, such as `CH` |
| `contact`, `contact_info` | Person, and phone or e-mail |
| `rate`, `ref`, `url`, `site`, `description` | From the post. `url` is the page where you found it |
| `post_url` | The page of the employer or of its recruiting tool, empty if unknown |
| `mode`, `assigned` | For the form: `électronique`, `lettre`, `visite`, `téléphone`; `oui` or `non` |
| `date_saved`, `date_applied`, `date_interview`, `date_rejected`, `date_hired` | Progress |
| `reason`, `notes` | Your remarks |
| `created_at`, `updated_at` | UTC time, as text |

The address parts and `post_url` exist since version 1.16. The columns are added to an older database or CSV file by
themselves, and the parts of the address are written at the first synchronisation. The line in `location` is kept, and both
follow each other when one is changed.

### Posts

| Column | Content |
| --- | --- |
| `post_key` | Site and number of the post. `uid` is the same, shortened if it is long |
| `source`, `cantons`, `abroad`, `country`, `low`, `high`, `published`, `closes`, `ref`, `contact`, `contact_info` | From the site; `low` and `high` are the workload in percent |
| `complete` | 0 while only the title is known |
| `listed` | 0 once the site has removed a post that you kept |

## What stays on the computer

The settings folder keeps what belongs to one computer: the language and the look, the paths of your
files, how to reach the database, the signature, added forms, the folder `letter-templates` with
your templates of cover letters, and the folder `ai` with the files for an AI. Your applications are also in the Excel file, as before.

The folder `before-1.9` holds the files from which version 1.9 took over your data. You can delete it
once you have seen that everything is there.
