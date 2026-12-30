# The extension

## Getting the application

The settings of the extension open after the installation. As long as the application is
missing, they offer the file for your computer and say how to open it. The page changes by
itself once the application is linked. The extension never downloads or starts anything
without your click.

![The settings before the application is installed](en/images/setup.png)

## Saving a job post

Open the post and click the button of the extension, or press Alt+Shift+J. The
form opens, filled from the page.

![The form on a job post](en/images/popup.png)

A yellow bar with **Please check** marks the values the extension is not sure of.
For each of them:

- click **It's correct** if the value is right,
- or click one of the suggestions below the field,
- or type the right value.

If you save with values still to check, the extension lists them and asks you to
confirm. The title and the employer are required.

![Suggestions for missing values](en/images/review.png)

:::{tip}
Select a text in the page before clicking the button. It is offered as a suggestion
for every field in doubt.
:::

The extension remembers which suggestion you chose on a site, and prefers the same
place of the page next time.

## Progress

| When | What to do |
| --- | --- |
| You apply | Click *Today* next to *Applied on*, or choose another date |
| You are invited | Set *Interview on*; future dates are fine |
| You are rejected | Click *Today* next to *Rejected on*, and add the reason |
| You are hired | Set *Hired on* |

The status follows the dates. You can also choose it yourself, for example
*Withdrawn*. Click the button on the same post again, or find it under **My
applications**, to add these dates later. *Add by hand* there records an application
without a web page. The list also holds the applications of the Excel file, once the
application on your computer has been opened or has synchronised.

A post saved without a date of application stays out of the ORP form. The application lists it
among the posts kept, under **Job posts → Posts found…**, see [New job posts](job_posts.md).

In **My applications**, each status has its colour. Click one of the statuses above the list to see
only those applications, and again to see all.

## Colours

The settings of the extension offer the same palettes as the application. The sections of a description are coloured by what they are about, as in the application. **Edit** above
the description opens it for changes, and **Read in colour** goes back.

The line around the form is red while something is not saved, orange if the application does not have
it yet, and green once it has.

(job-room)=
## Job-Room

If your ORP asks you to report on [job-room.ch](https://www.job-room.ch):

1. In the application, choose the month and click **Check for the Job-Room…** to see which data
   are missing, then **Prepare the Job-Room**.
2. In the browser, sign in to the Job-Room, open the month under *Work efforts*, and open the
   form of a new entry.
3. Click the button of the extension. The tab **Job-Room** lists the applications.
4. Click one. The extension fills the form and lists what it could not fill.
5. Check the form and save it yourself, then open the next one.

The extension never saves or sends an entry. A tick shows those already filled in, which go to the
end of the list. The month you chose is kept when the window closes, until you prepare another one.

| Field of the Job-Room | What is written |
| --- | --- |
| Address in Switzerland | Street, number and PO box, then the postcode and town chosen in the list of the website |
| Address abroad | The same, with the country, and the postcode and town in two plain fields |
| Workload | Full-time for 100 %, part-time below, according to the option |
| Contact person | The name; if there is none, nothing or *No contact person given*, according to the option |
| Link | That of the employer's post if it is known, otherwise that of the job site |

The list of the website is searched by postcode first, then by town. If several places match (e.g. Zurich
without a postcode), the field is left to you, since the extension does not guess.

(job-room-options)=
### Workload and contact person

**Settings → Filling in the Job-Room…** in the application holds the options, which the set-up assistant asks
for as well. If you use the extension without the application, they are on its settings page (⚙).

- **The highest workload of the post** is the default: 80-100 % is reported as full-time.
- **The workload closest to the one I prefer**: with 80 %, a post at 80-100 % is reported as part-time,
  whereas a post at 100 % stays full-time.
- **Do not fill in this field**: you answer the question yourself.
- **If the post names nobody, write "No contact person given"** is off by default. The text is written in
  the language of JobMarmot.
- **Missing addresses of employers** can be looked for in [Zefix and OpenStreetMap](application.md#registers), only by the
  application.

:::{note}
All fields were found on an export of the form of December 2026. Filling was tested in Firefox and Edge on a copy with the same
fields. However, the list of towns and the reason of a rejection only exist on the website itself, which needs an account, and were
imitated after its source of 2019. If fields stay empty, please open an issue.
:::

(employer-link)=
## The link of the employer

A post has two addresses: the one of the job site where you found it (e.g. LinkedIn or Indeed), and the one of the
employer or of its recruiting tool. The form holds both, and the second one is reported on the Job-Room.

- On LinkedIn, the link of the button to apply is taken when it leads to another site. Posts with *Easy Apply*
  have none.
- The number of the post is read from that link when the recruiting tool writes it there, or from the text.
- If the post is already saved, open it, follow it to the employer's page and click the button of the extension
  there. **It is the same: complete it** adds the link, the number and the address to the saved application.
- When you open a post of a job site that has such a link, the *application* reads the employer's page if `robots.txt`
  allows it, and adds the reference, the address, the contact person and the description that are missing. The address must lie in the town of the post.
  Pages that need a script or a login give nothing: open them and click the button of the extension there. The option
  **Complete posts from the employer's page** (⚙) is on by default. It needs the application.

(merging)=
## Merging two entries

After saving, and in the tab **My applications**, the extension asks whether two similar entries are the same job. They must come
from two sites, and have the same reference, the same link to the employer with a similar title, or almost the same title and employer. Entries with two
different dates of application or two different references are not proposed.

The entry with a date of application stays, else the one of the job site. Its values win, and the other entry fills what is empty; the
more complete address is taken as a whole, and the notes of both are kept. The next synchronisation removes the second row of
the workbook, unless you changed it in Excel in the meantime: the log then names the row, and it stays. A merge cannot be undone.

(chat)=
## Filling the chat of an AI

Under **Job posts → Profile and matching…** or **Letters for the posts kept…**, the application opens the chat of your AI. Sign in there if
necessary, then click the button of the extension. It inserts the text and says which files to add: your
CV and cover letters for a profile, or the files that the application has prepared. It adds no file
and never sends the message.

For these files, **Copy the folder** copies the place where they are. On Windows, paste it as the file
name in the window for adding files and press Enter: the folder opens.

This works for an hour after you opened the chat from JobMarmot, and only on its site. Many AIs take
files only once you are signed in.

:::{note}
The insertion was tested on example pages in Firefox and Edge, and in part on Euria and Mistral
without an account. If the field stays empty on your AI, please open an issue.
:::

## Edits are never lost

The browser closes the window of an extension when you click anywhere else. Every
keystroke is therefore kept at once, and comes back when you open the extension on the
same post. A number on the button counts these drafts, and **My applications** lists
them. A draft ends when you click **Save** or **Discard changes**.

![A draft found again](en/images/draft.png)

To keep the form open while you read the page, click ⧉: it opens in a tab.

## Which sites work

| Site | What is read |
| --- | --- |
| Sites with schema.org *JobPosting* data, as published for search engines | All fields, reliably |
| job-room.ch, jobs.sbb.ch | All fields the page shows |
| LinkedIn, Indeed, jobs.ch, jobup.ch | Title, employer, place and description from known parts of the page |
| Any other site | Headings, "Label: value" lines, contact section, Swiss postcodes, federal references (`JRQ$…`) |

Sites change their pages without notice. When a known part has moved, the general
rules take over and more values are marked for checking.

Some employers show the post of a recruiting service inside their own page. The
browser does not let the extension read it there. The extension then offers to open the post in
its own tab.

## The same job twice

A post is recognised by its address, without the tracking parameters of searches and
newsletters. If a new post has the reference of an existing one, or nearly the same
title and employer, the extension offers to open the existing entry instead. On the page of an
employer, it also offers to complete an entry that was saved from a job site, see
[The link of the employer](#employer-link).

## Without the application

In the settings (⚙), choose **In a CSV file, without the application**. The extension
then writes `jobmarmot/postulations.csv` in the download folder after each save,
replacing the previous version. The same settings page holds the [options for the Job-Room](#job-room-options). The application can import this file with *Import a CSV file…*, or use it as its storage.

If the application is expected but does not answer, posts wait in the browser and are sent
the next time the extension is opened.

## Permissions

| Permission | Reason |
| --- | --- |
| `activeTab`, `scripting` | Read the current page, fill the form of the Job-Room, or fill the chat you opened from the application, only when you click |
| `storage`, `unlimitedStorage` | Keep drafts and waiting posts |
| `nativeMessaging` | Pass the posts to the application, and receive the text for a chat |
| `downloads` | Write the CSV file |

The extension declares that it handles *website content* and *browsing activity*,
because the text and address of the posts you save leave the browser for the application.
It contacts no server; the pages of employers are read by the application.
