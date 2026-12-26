---
state: production
layout: doc
eyebrow: reference
---

# Blog structure

How posts are authored, addressed, and indexed on **Boring steps**. Posts
are independent essays; the only thing they share is the boring principle.

## Authoring

Every post follows the same workflow, stated for readers on the
[About](/about#how-these-posts-are-made) page:

1. **Material.** The author gathers the evidence: notes, code, issues, and
   measurements run first-hand.
2. **Draft.** An AI assistant (Kiro, with the `create-blog-post` skill)
   produces a first draft from that material only.
3. **Rework.** The author reworks the draft, adding first-hand context and
   bringing it to his own voice.
4. **Verify.** Every figure, command, and claim is checked against its source;
   anything that cannot be verified is cut.
5. **Disclose.** The statement on the About page covers every post, so posts
   carry no per-post marker.

A post submitted to another outlet follows that outlet's rules on AI
assistance and discloses it explicitly. InfoQ, for example, prohibits articles
written entirely by AI and asks authors to name every AI tool they used.

## Flat URLs and deep linking

Each post is a single Markdown file at the **root** of the docs tree:

```
documentation/<slug>.md   →   https://boringsteps.org/<slug>
```

There is no `/blog` segment. The flat `/<slug>` URL is the post's permanent
address, so external references stay valid indefinitely. Do not rename a
published slug.

## Post frontmatter

A page is treated as a **post** (rather than a plain site page like `about`)
when it carries a `date:` field. Posts use the default VitePress `doc` layout,
so do not set a `layout:` key. Minimum frontmatter:

```yaml
---
title: Hello, boring world
date: 2026-10-14
tags: [meta, principles]
excerpt: Why this blog exists and what "boring by design" means.
---
```

| Field | Required | Purpose |
| --- | --- | --- |
| `title` | yes | Post title, shown in the index and the page |
| `date` | yes | Publication date (`YYYY-MM-DD`); also the post marker |
| `tags` | no | List of keywords, shown on the post and index |
| `excerpt` | no | One-line summary; falls back to the first paragraph |
| `image` | no | Social preview card, a path under `documentation/public/` or an absolute HTTPS URL; falls back to the site card |
| `image_alt` | no | Alt text of the social card; falls back to the title |

## Social preview image

Links shared on LinkedIn and other networks show the card named by `image`.
Store it under `documentation/public/social/`, so its URL stays stable, and
reference it with a path such as `/social/my-post.png`. Use a PNG or JPG of
1200×630 pixels (about 1.91:1) and under 5 MB. For a local file, the build
reads its size and fails when the file is missing, narrower than 1200 pixels,
or outside a 1.8 to 2.0 aspect ratio. Without `image`, the page uses the site
card `/og-image.png`.

Posts also publish `<meta name="author">` and `article:author` (set once in
`AUTHOR` in `.vitepress/config.mts`, without which the LinkedIn Post Inspector
reports "No author found"), `article:published_time` from `date`, and one
`article:tag` per entry of `tags`. After deployment, refresh a stale preview with the
LinkedIn Post Inspector.

Do not set `layout:` on a post — VitePress has no `post` layout, and naming a
nonexistent layout renders a blank page. The `date:` field alone marks a post.

## The posts index

At build time, `scripts/build_posts.py` scans every root `documentation/*.md`
carrying a `date:`, reads its frontmatter and first paragraph, and writes a
newest-first JSON index to `documentation/public/posts.json`:

```json
[
  {
    "title": "Hello, boring world",
    "url": "/hello-boring-world",
    "date": "2026-10-14",
    "tags": ["meta", "principles"],
    "excerpt": "Why this blog exists and what \"boring by design\" means."
  }
]
```

The file ships to `dist/posts.json` and the home page fetches it in the
browser to render the recent-posts list. It is build-generated, so it is
git-ignored and regenerated on every `make build`.

## Home, history, and navigation

The home page `/` does not hold content of its own: on load it resolves the
newest post from `posts.json` and redirects to that post's canonical `/<slug>`
URL, so the front door always reflects the most recent writing with no manual
edit. `/history` lists every post newest-first. Each post page carries a
data-driven previous/next bar (older/newer in publication order), computed from
`posts.json`; on the newest post the "older" link is the previous-post
navigation. A post whose date has not come is built and served, but absent from
`posts.json`, so its page carries no older/newer bar until it is released.

## Atom feed

`scripts/build_posts.py` also emits `documentation/public/atom.xml`, a valid
Atom 1.0 feed with one entry per post (newest-first). Absolute URLs are built
from the domain in `documentation/public/CNAME`, so the feed stays correct
across a domain change. The feed is build-generated (git-ignored) and
discoverable via a `<link rel="alternate" type="application/atom+xml">` tag and
a feed icon in the top navigation.

## Publication

Two frontmatter fields decide what a reader sees, and they answer different
questions: `state` decides whether a page exists, `date` decides when it joins
the lists.

### Publication states

Whether a page reaches the production site is governed by its frontmatter
`state` and the `MATCHING_STATES` build variable — a fail-closed allow-list.

- The GitHub Actions build sets `MATCHING_STATES: production`. A page is
  published **only if** its `state` is in that comma-separated list.
- A page with **no `state`**, or a non-matching one, is **excluded** from the
  production build. Publishing is therefore a conscious act: add
  `state: production`.
- `state: local` marks a page as local-only (e.g. `rendering-test.md`); it is
  visible under `make serve`/`make build` but never shipped.
- When `MATCHING_STATES` is unset (local builds), nothing is filtered, so every
  page — including drafts and local-only pages — is visible.

The filter lives in `.vitepress/config.mts`, which scans page frontmatter and
adds non-matching pages to `srcExclude` at build time.

### Publication dates

`date:` is a release date, not only a sort key. `scripts/build_posts.py` drops
posts dated after the reference day from `posts.json`, `atom.xml` and
`llms.txt`, so a post is written ahead of time and appears on its day. The page
itself is still built and served: `state` owns existence, `date` owns listing.

The reference day is the UTC date of the build. Set `TODAY=YYYY-MM-DD` to
preview the queue as it will look on that day:

```bash
TODAY=2027-01-15 make build
```

A malformed `TODAY` stops the build rather than silently choosing a set. An
external scheduler, cron-job.org, starts the deploy workflow every day at 06:07
Paris time through the GitHub API, so a due post is released at a fixed hour
on its day without a push. GitHub's own schedule was not enough: it delays
scheduled runs under load, sometimes by most of a day, and drops some. A GitHub
cron every three hours stays as a backup. GitHub disables the workflow in a
public repository after 60 days without activity; the external trigger then
fails, which sends an email, and the workflow has to be enabled again.

Inside the generated artifacts the two rules combine. The index, the feed and
`llms.txt` list a post when its `state` is allowed **and** its `date` is on or
before the reference day, which is a subset of the pages VitePress builds. The
newest listed post feeds the home redirect; the page of a future-dated post
remains reachable at its URL and stays in the sitemap and in local search.

## Style lint

`make style` runs [Vale](https://vale.sh) over every root page, frontmatter
included, because the `title`, `excerpt`, and `linkedin` text are what readers
and crawlers see first. The house rules live in `styles/BoringSteps/` and flag
the AI-writing tells human readers notice:

| Rule | Level | Flags |
| --- | --- | --- |
| `EmDash` | warning | every em dash |
| `StockPhrases` | warning | stock phrases such as `delve into`, `a testament to`, or `unlock the full potential` |
| `NotJustButAlso` | warning | `not just X but Y` contrasts |
| `StockFraming` | warning | stock openers and closers such as `in today's world` or `in conclusion` |
| `RuleOfThree` | suggestion | `X, Y, and Z` lists; an approximation, so it stays a suggestion |

Run it before switching a post to `state: production`, and fix what reads as
filler. The command never fails on warnings or suggestions: a hit is a
sentence worth a second look, not proof of anything, and an honest em dash or
a real three-item list can stay. Code blocks and VitePress snippet imports are
skipped. To lint one draft only:

```shell
$ make style STYLE_FILES=documentation/my-draft.md
```

## AI-text score

`make ai-score` scores every post with two local AI-text classifiers taken
from [sloptotal](https://github.com/pablocaeg/sloptotal): Desklib DeBERTa-v3
and Fakespot RoBERTa. Both run on the CPU, offline, one after the other, each
in its own subprocess with a timeout. A new Python crash report in
`~/Library/Logs/DiagnosticReports/` rejects an engine and stops the run. The
first run downloads about 2.1 GB of models and takes about 5 minutes. The
report lands in `.ai-score/report.md`.

Each post gets a __position__ between two baselines: 0 is the mean score of
`fixtures/ai-score/human/` (texts the author wrote manually) and 1 is the mean
score of `fixtures/ai-score/ai/` (unedited first drafts from a Bedrock model).
A position near 0 reads like the author's own writing to that detector. A
position near 1 reads like a raw AI draft. The report also lists the three most
AI-like sentences of each post.

Read the position as a comparison, never as a pass or fail. Detectors show
false positives on human text and low recall on edited AI text, and the
baselines are a handful of texts. If the AI baseline does not sit above every
human text for an engine, the report says so and that engine's positions are
not reliable. The score tells you what a third-party tool is likely to say
before a reader does, and it is no proof of authorship.

## From blog to book

When there is enough material, the same post files become book chapters with
only a sidebar change: add an ordered `sidebar` grouping in
`.vitepress/config.mts` over the chosen posts. No content moves, no URL
changes — the blog is a flat list over the posts, the book is an ordered path
through them.
