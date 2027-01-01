# New job posts

JobMarmot reads several job sites once a day and shows the posts that hold one of your words.
They are in the tab **Posts found** of the main window, whose title says how many wait for you.
**Job posts → Posts found…** or Ctrl+J opens it too. When there are new ones, a line at the top
of the window says so.

![Posts found](en/images/posts.png)

## What to look for

**Job posts → Search criteria…** opens this window:

![Search criteria](en/images/criteria.png)

- **Words to find**: one of them is enough. A word must be exact: *OFEV* finds
  "OFEV/BAFU" but not "OFEN", which the search engines of job sites take for a typing
  error. A star replaces the end of a word: *Biblioth\** finds "Bibliothekar". Several words
  together, such as *fonds anciens*, are searched as an expression. Capitals and accents do not
  count.
- Give the words in **every language you read**. Posts of the Confederation exist in German,
  French and Italian, but those of a canton usually in one language only.
- **Titles to leave out**: hides posts with these words in the title, for example *stage*,
  *Praktikum* or *Lehrstelle*.
- **Places**: cantons by their two letters, towns, regions, states and countries, in any mix, for
  example *JU, NE, Besançon, Alsace, Sweden*. One of them is enough; leave the field empty to see
  everything.
  - Two letters of a canton are always the canton: *FR* is Fribourg and *BE* Bern. For the
    countries, write *France* or *Belgium*. Countries are known in the four languages.
  - Towns and regions are searched in the place that the post names, exactly or with a star. A post
    that only says "Strasbourg" is not found by *Alsace*, so add the towns that matter to you.
    Many Swiss posts name a canton but no town; within Switzerland, cantons work better.
  - The canton of a post is the one of the town it names, from the official list of Swiss
    localities. The Confederation and the SBB sometimes only name a greater region, such as
    "Deutschschweiz"; the post is then shown for each canton of that region.
  - A post that names no place is shown.
- **With no place given, also show posts abroad** only counts when the field for places is empty.
  To see posts abroad together with those of a canton, add the country.
- **Workload**: a post is shown if its range touches yours.

The same questions are asked at the first start, together with the sites to read.

The words are searched in the title, the tasks and the requirements. The presentation of the
employer is left out, because the same text is below all of its posts.

## Deciding

The best posts are at the top: a word in the title counts three times as much as one in the
text. New posts are bold. The column **Words found** says why a post is there.

- **Keep** puts a post aside, for you to apply. It stays there after the site has removed it.
- **Prepare** moves a post to the list **In preparation**, when you start writing your application. It is a step
  between **Kept** and **I have applied…**, and only exists in JobMarmot: the extension lists the post as saved.
- **Dismiss** (Delete key) hides a post for good. **Put back to look at** takes that back.
- **All** shows the four lists together. Its column **Decision** says whether a post is kept,
  in preparation, dismissed or still to look at. To correct a mistake, choose the post there and click another button.
- **Open the job post** or a double-click opens its page.
- **I have applied…** opens the window of a new application with everything filled in. Check it
  and save.

A click on the heading of a column sorts the table by it, e.g. by the score of the AI, the title or the
place. A second click reverses the order, and a third one brings back the usual one. Empty cells come last in
both directions. The other tables of the application are sorted in the same way.

A dismissed post is listed as long as its site has it. If you dismiss a post that you had kept and that its site
has already removed, it stays until the next search.

Posts you have already applied to are left out, also when you found them on another site. The
line at the bottom of the tab counts the posts that fit but were dealt with, so that an empty
list is not taken for a failure.
A post saved with the [extension](extension.md) and not applied to yet is listed under
**Kept**, whatever the site.

(profile)=
## Matching with your profile

With a profile, JobMarmot says how well each post fits you. **Job posts → Profile and matching…**
opens this window:

![Profile and matching](en/images/profile.png)

### Making the profile

The profile lists occupations, fields, skills, languages and a degree. An AI
writes it from your CV:

1. Choose your AI at the top and click **Open** with its name.
2. On the page of the AI, click the button of the [extension](extension.md#chat). It inserts the
   instructions. Add your CV and if possible two or three cover letters, then send the message. The AI asks you for what is missing, such
   as a language level or the posts you do not want. You may skip a question.
3. Copy the profile it gives you and click **Paste the profile**, or save it as a file and click
   **Choose a file…**.

Without the extension, click **Copy the instructions**, and paste them into the AI yourself.

To use another AI, type the address of its chat into **Other address** and click **Add**.

Cover letters help because they show what you are looking for, which a CV often does not say.

The instructions tell the AI to leave out your name and employers. The documents themselves go to the
provider of the AI, so use one you trust. **Open the profile** shows a copy. If you
change it, save it and take it back with **Choose a file…**.

### What JobMarmot compares by itself

The column **Profile** gives 0 to 100 points, and the best posts come first. JobMarmot looks for the
words of the profile: occupations in the title only, fields and skills in the title and the text.
What you want to avoid takes points away. The text of the post names what was found, and what to
check: a language asked at a higher level than yours, or a higher degree.

This is quick and private, but only counts words. It does not see that two methods are alike, and a
post of which only the title is known gets few points.

Tick **Also show posts without a searched word if they fit the profile well** to see posts from 50
points on, even if they hold none of your words.

### Asking an AI

An AI reads the posts and judges better:

1. Click **Open** with the name of your AI. JobMarmot prepares four files: your profile, up to 60
   posts, the list of your applications (date, title, employer and result) and `INSTRUCTIONS.md`.
2. On the page of the AI, click the button of the extension, which inserts a short text.
   Add the four files, then send the message. **Prepare the files** opens their folder, from which you can
   also drag them into the chat.
3. Copy its answer and click **Paste the answer**.

The column **AI** then shows its points, and the text of each post its reasons, what is missing and
what to stress in an application. Posts already judged are not given again, until the profile
changes. The provider of the AI sees these files.

(desktop)=
### Claude Desktop, and other AIs on your computer

Choose **Claude Desktop** at the top of the window of the profile. **Open Claude Desktop** then starts a task of Cowork in the
application, with the text already filled in and the folder with the files attached. Claude asks whether it may use the
folder; accept it, add your letter or CV if the text says so, read the text and send it. Claude writes its answer into the same
folder, and JobMarmot reads it when you come back to its window. Cowork needs a paid plan of Claude.

To work in a **project** of Claude, choose **Claude Desktop** first, copy the address of the project on claude.ai
(`https://claude.ai/project/…`) into **Other address** and click **Add**. Claude allows no text and no files in such a link. JobMarmot
therefore opens the project and the folder, and copies the text: paste it, drag the files into the chat, and bring the
answer back with **Paste the answer** or **Take over the texts…**. If you would rather have the project in the browser, choose
another AI before you click **Add**.

If the application does not open, JobMarmot opens the folder with the files. **Prepare the files** does the same at any
time, for any AI. For Claude Desktop the files are in `JobMarmot` in your user folder, because Windows keeps
applications from sharing files in the settings folder.

With a PostgreSQL or MariaDB server, an AI can also work [in the database](storage.md#ai-access).

Another AI that works on your computer, such as Claude Code, can judge the posts alone: name it the folder `ai`
in the [settings folder](privacy.md#removing-your-data). JobMarmot renews the files after each search
and reads the answer when you open the tab. The instructions tell it to check every requirement of a post. They also describe the [tables](storage.md#tables)
of JobMarmot, which the AI may read but not change.

An AI can be wrong. Read a post before you dismiss it.

(letters)=
### Cover letters for the posts kept

An AI can adapt your cover letter to each post you kept. Open **Job posts → Letters for the posts
kept…**, or click **Letters with an AI…** in the tab of the posts, under **Kept**.

![Letters for the posts kept](en/images/letters.png)

1. Tick the posts to write for. The first to close is at the top.
2. Click **Open** with the name of your AI. JobMarmot prepares the texts of the posts, your profile if
   there is one, and the instructions.
3. On the page of the AI, click the button of the extension. Add the files it names, your cover
   letter, best as a Word file, and your CV if you like. Then send the message.

The instructions tell the AI to check every requirement of the post against your documents before it writes, and to say so if an
essential one is not met. They also tell it to ask you first for what is missing, to keep your tone and layout, to
write in the language of the post, and to invent nothing about you. It shows the first letter and waits
for your opinion. With each letter it lists what you should check. Not every AI can make Word
files; the others give the text to copy.

If you save the letters in your folder for letters, **Import → Complete from the letters** finds the
contact, reference and date in them.

The AI also puts the text of each letter into `texts.json`, with the `id` of the post from `kept_posts.json`. An AI that
works on your computer writes it into the folder `ai-letters` of the settings, and JobMarmot reads it when you come back to its
window. Otherwise, copy the answer or save the file, and click **Take over the texts…**. The texts are then
with the posts, see [The texts of an application](application.md#texts). Once the Word file is known, its text takes the
place of the one of the AI.

Read each letter before you send it: an AI can still get a fact wrong. Its provider sees everything
you give it. Without the extension, click **Prepare the files** and add them yourself.

## Sites

**Job posts → Sites and RSS feeds…** lists the sites that are read. Click the first column to
tick or untick one.

![Sites and RSS feeds](en/images/sites.png)

Four general sites are ticked at first:

- **jobs.admin.ch**, the federal administration, about 430 posts. The whole text is searched.
- **jobs.sbb.ch**, the Swiss Federal Railways, about 140 posts. The whole text is searched. The
  site may refuse programs (answer 403). JobMarmot respects that and says so in the log; save the
  posts you open there with the extension.
- **publicjobs.ch**, cantons, towns, hospitals, schools and utilities, about 1900 posts. All
  titles are searched, and the text of the posts JobMarmot has opened.
- **myscience.ch**, universities and the ETH Domain (Eawag, Empa, WSL, PSI). The title, the
  employer and the field are searched. The site only names its latest 40 posts, which
  JobMarmot collects from day to day.

The pages of publicjobs.ch are large, so JobMarmot opens at most 60 a day: those with a
matching title first, then the latest ones.

### Sites by field

More sites are proposed for some fields. They are not ticked, so nothing is read there until you
tick them, here or in the assistant of the first start.

| Field | Sites |
| --- | --- |
| Environment | naturschutz.ch, Pro Natura, Swiss Ornithological Institute, kampajobs.ch (NGOs of all kinds) |
| Research | WSL, Eawag, Empa, PSI, SIB (bioinformatics) |
| Universities | Bern, Basel, Zurich, ETH Zurich, EPFL (scientific staff), Geneva, Lucerne, St. Gallen, BFH, FHNW, ZHAW |
| Computing | SwissDevJobs, including data analysis |
| Pharma | jobRxiv, life sciences in Switzerland |

- The whole text is searched for naturschutz.ch, the universities of Bern and Zurich, and ZHAW.
  From the others JobMarmot opens at most 40 posts a day (60 for SwissDevJobs), those with a
  matching title first. The titles of all posts are searched.
- Pro Natura and the Swiss Ornithological Institute publish PDF files, of which only the title is
  searched.
- An employer with offices in several cantons has all of them on a post that names no town.
- kampajobs.ch and the Swiss Ornithological Institute ask programs to wait ten seconds between two
  pages, so JobMarmot opens only 12 of their posts a day. A search with kampajobs.ch takes a few
  minutes; the window can be used meanwhile.

Some sites are missing for a reason. emplois-environnement.ch, datacareer.ch and the job portal of
the University of Lausanne do not allow programs, and Swiss Biotech refuses them. The pages
of the universities of Fribourg and Neuchâtel arrive without their posts, USI only links to PDF
files called "Bando" or "Call", and Greenpeace refers to LinkedIn.

### Adding a site

The sites above are Swiss. If you look for work in another country, add its sites here and name the
places you want in the [criteria](#what-to-look-for).

Click **Add…** and paste an address:

- the **page with the list of jobs** of an employer, as you see it in the browser, or
- an **RSS or Atom feed**.

**Test** shows what JobMarmot finds there. If the page names a feed for its jobs, the feed is
taken. A site is only added when at least one post was found; check that the titles shown are
job posts. **Edit…** and **Remove** change a site you added. Removing it also removes its posts,
except those you kept.

On a page, JobMarmot follows the links that look like job posts and opens at most 40 of them a
day, those with a matching title first. What it learns depends on the employer. Some describe
their posts for search engines, with place, workload and closing date. From the others only the
title and the text are taken, and the day the post was first seen stands for its date.

Some pages cannot be added:

- Pages that **a script fills** in the browser arrive empty. Look for an RSS feed, or for the
  page of the service that shows the list. The address often appears when you open one post.
- Pages behind a **login**.
- Sites whose `robots.txt` **does not allow** programs to read the page.

**Job-Room, LinkedIn and Indeed are not read.** Job-Room asks programs not to read its posts,
the other two forbid it. Search there yourself, or have them send you an alert by e-mail. The
extension reads a post you have opened when you click its button, and hands it to JobMarmot.

These sites may change at any time. If one cannot be read, the log in the main window says so,
its posts of the last time stay, and the others go on. Please
[report it](https://github.com/lucmiaz/jobmarmot/issues).
