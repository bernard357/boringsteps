# AGENTS.md — boringsteps

**Boring steps** is a personal blog and book site by Bernard Paques, authored in Markdown and published as a static [VitePress](https://vitepress.dev/) site on GitHub Pages at [boringsteps.org](https://boringsteps.org). This file is for an agent working in this repository.

## The Makefile is the toolbox

Drive all tasks through `make`; do not call the underlying tools directly:

| Target | Action |
| --- | --- |
| `make setup` | Install Node dependencies (`npm ci`) |
| `make serve` | Dev server with hot reload at `localhost:5173` |
| `make build` | Static build into `documentation/.vitepress/dist` |
| `make preview` | Build if needed, then serve for a production check |
| `make test` | Build if needed, then validate GFM + Mermaid rendering |
| `make style` | Lint pages for AI-writing tells with Vale (never fails) |
| `make ai-score` | Score posts with local AI-text classifiers (CPU, offline) |
| `make comments-test` | Run comments unit tests and ruff (`uv`) |
| `make comments-build` | SAM-build the comments back-end |
| `make comments-deploy` | Deploy the comments back-end (`sam deploy`) |
| `make skills-check` | Run the map-reduce skill offline on fixtures |

Requirements: Node.js, Python 3.12+, `uv`, Vale (via Homebrew for `make style`).

## Repository layout

```text
boringsteps/
├── documentation/            # VitePress project and all Markdown content
│   ├── .vitepress/
│   │   ├── config.mts        # site config, SEO/GEO metadata, state filter
│   │   └── theme/            # custom theme: PageComments.vue, doc-after slot
│   ├── <slug>.md             # posts and site pages (flat root, no /blog segment)
│   └── public/               # static assets: social cards, favicon, atom.xml
├── comments/                 # serverless comments back-end (AWS SAM)
│   ├── template.yaml         # SAM template: Cognito, API Gateway, Lambda, DynamoDB
│   └── src/                  # Python 3.12 Lambda handlers (app.py, rules.py, store.py)
├── skills/                   # agent skills shipped with posts (never published as pages)
│   └── map-reduce/SKILL.md   # map-reduce over many documents with Amazon Bedrock
├── scripts/                  # build scripts: build_posts.py, ai_score.py, test_rendering.py
├── styles/BoringSteps/       # Vale rules for AI-writing tells
├── fixtures/                 # passive test data: ai-score baselines
└── Makefile                  # the single toolbox
```

## Writing and publishing posts

- Posts live as `documentation/<slug>.md` at the root — flat URL, no `/blog` segment.
- A page is a **post** when it carries a `date:` frontmatter field. Do not set `layout:`.
- A post is published only when `state: production` is in its frontmatter; without it, the page is excluded from the production build (fail-closed filter in `config.mts`).
- A post dated in the future is built but unlisted until its day: `date:` gates the index, the Atom feed, `llms.txt` and the home redirect (`scripts/build_posts.py`), while `state:` alone gates existence. The site rebuilds every three hours (minute 41, UTC), because GitHub delays or drops some scheduled runs; `TODAY=YYYY-MM-DD make build` previews the queue as it will look that day.
- **Never rename a published slug** — external links break permanently.
- Minimum frontmatter:

```yaml
---
title: My post title
date: 2026-11-28
tags: [tag1, tag2]
excerpt: One-line summary shown in the index and social cards.
state: production
---
```

- Social preview image: 1200×630 px PNG under `documentation/public/social/`, referenced as `image: /social/my-post.png`. The build fails on a missing or badly sized card.
- Run `make style` before switching to `state: production` and fix Vale warnings — they flag AI-writing tells (em dashes, stock phrases, rule-of-three lists).

## Authoring workflow

1. Gather evidence first: notes, code, issues, measurements.
2. Use the `create-blog-post` skill to produce a first draft from that material.
3. Rework the draft — add first-hand context, bring it to Bernard's voice (`@bernard-paques` skill).
4. Verify every figure, command, and claim against its source; cut anything unverifiable.
5. Run `make style` and `make ai-score`; fix Vale warnings before publishing.
6. Set `date:` to today or to a future release day, switch `state: production`, and push to `main`.

## Comments back-end

The serverless comments system lives in `comments/`. It uses Amazon Cognito (GitHub, LinkedIn, Amazon, Facebook, Google), API Gateway + Lambda + DynamoDB, and a `PageComments.vue` Vue component in the `doc-after` slot on posts only. The Lambda handlers (`comments/src/`) are Python 3.12; run tests with `make comments-test`. SAM build and deploy through `make comments-build` / `make comments-deploy`.

## House conventions

- **Invoke Python scripts directly** — `python3 scripts/build_posts.py`, or `uv run` for scripts with their own dependencies. Never activate a venv.
- **No `state:` = not published** — the fail-closed filter excludes any page without a matching state in CI.
- **Future `date:` = not listed** — the page is built and reachable, but absent from `posts.json`, `atom.xml`, `llms.txt` and the home redirect until the build reaches its day.
- **`tmp/`** — scratch files and experiments; never committed, never referenced from content.
- **`fixtures/`** — passive data only: ai-score baselines and cloudformation templates; no code.
- **Skills in `skills/`** are outside the VitePress source so they are never published as pages.
- **Git**: never auto-commit or auto-stage; stage specific files only; push to `main` triggers the GitHub Pages deploy. Always load the `write-git-commit` skill before committing.

