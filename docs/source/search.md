# New job posts

JobMarmot reads several job sites once a day and shows the posts that hold one of your words.
They are in the tab **Posts found** of the main window, whose title says how many wait for you.
**Job posts → Posts found…** or Ctrl+J opens it too. When there are new ones, a line at the top
of the window says so.

![Posts found](images/posts.png)

## What to look for

**Job posts → Search criteria…** opens this window:

![Search criteria](images/criteria.png)

- **Words to find**: one of them is enough. A word must be exact: *OFEV* finds
  "OFEV/BAFU" but not "OFEN", which the search engines of job sites take for a typing
  error. A star replaces the end of a word: *Biblioth\** finds "Bibliothekar". Several words
  together, such as *fonds anciens*, are searched as an expression. Capitals and accents do not
  count.
- Give the words in **every language you read**. Posts of the Confederation exist in German,
  French and Italian, but those of a canton usually in one language only.
- **Titles to leave out**: hides posts with these words in the title, for example *stage*,
  *Praktikum* or *Lehrstelle*.
- **Cantons**: the Confederation and the SBB only name the greater region, so a search for
  Jura also shows posts in Bern. A post that names no place is shown.
- **Workload**: a post is shown if its range touches yours.

The same questions are asked at the first start, together with the sites to read.

The words are searched in the title, the tasks and the requirements. The presentation of the
employer is left out, because the same text is below all of its posts.

## Deciding

The best posts are at the top: a word in the title counts three times as much as one in the
text. New posts are bold. The column **Words found** says why a post is there.

- **Keep** puts a post aside, for you to apply. It stays there after the site has removed it.
- **Dismiss** (Delete key) hides a post for good. **Put back to look at** takes that back.
- **Open the job post** or a double-click opens its page.
- **I have applied…** opens the window of a new application with everything filled in. Check it
  and save.

Posts you have already applied to are left out, also when you found them on another site. The
line at the bottom of the tab counts the posts that fit but were dealt with, so that an empty
list is not taken for a failure.
A post saved with the [extension](extension.md) and not applied to yet is listed under
**Kept**, whatever the site.

## Sites

**Job posts → Sites and RSS feeds…** lists the sites that are read. Click the first column to
tick or untick one.

![Sites and RSS feeds](images/sites.png)

Four sites are proposed:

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

### Adding a site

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
