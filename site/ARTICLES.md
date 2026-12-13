# Writing articles for the Fridge Pick support site

The site is built by `site/build.py` (Jinja + Python-Markdown) into `docs/`, which GitHub Pages
serves from `main`. It is **not** Jekyll, so Jekyll features such as `layout: article` or collections do not apply.
The site is English only.

## Where articles go

- One Markdown file per article: `site/content/en/articles/<slug>.md`.
- The file name is the slug and becomes the URL: `site/content/en/articles/quick-lunch-ideas.md`
  is published at `/articles/quick-lunch-ideas/` (full URL
  `https://pavel-ship-it.github.io/fridge-pick-support/articles/quick-lunch-ideas/`).
- Slugs use lowercase letters, digits and hyphens only (for example `meal-prep-basics`).
- The files are picked up automatically (a glob of `*.md` in that folder). Nothing else needs to be registered.
- The list page is `/articles/`. It sorts articles newest first by `date`; articles without a date come last, sorted by slug.
- When there is at least one article, an **Articles** link appears in the header and footer navigation,
  and `/articles/` plus every article are added to `sitemap.xml`. With no articles, no `/articles/` page is
  generated and the navigation stays as it is today.

## Front matter

Every article starts with a front matter block between two `---` lines:

```markdown
---
title: Quick lunch ideas from leftovers
description: Five quick lunches you can make from leftovers in your fridge.
date: 2026-12-12
updated: 2026-12-15
image: /assets/img/og-en.jpg
---

Intro paragraph…

## A section

Body text in Markdown.
```

| Key | Required | Meaning |
| --- | --- | --- |
| `title` | yes | Article title. Used as the page `<h1>`, in `<title>` (`<title> – Fridge Pick`), og/twitter title, breadcrumb, index list and JSON-LD headline. |
| `description` | yes | One or two sentences. Used as the meta description, og/twitter description, index summary and JSON-LD description. |
| `date` | no | Publication date, `YYYY-MM-DD`. Shown on the article and the index; used for sorting, `datePublished` and sitemap `lastmod`. |
| `updated` | no | Last update, `YYYY-MM-DD`. Shown as "Updated …"; used for `dateModified` and sitemap `lastmod`. |
| `faq` | no | Text of one `## ` heading in the article. Every `### ` question under it, with the text up to the next heading as its answer, is also emitted as `FAQPage` JSON-LD, so the schema always matches the visible FAQ. The build fails if the heading is missing or has no `###` question with an answer. Text between the `##` heading and the first `###` is not part of the FAQ. |
| `image` | no | og/twitter/JSON-LD image: a site path starting with `/` (relative to the site root, e.g. `/assets/img/og-en.jpg`) or an `https://` URL. Without it the default `og-en.jpg` is used. The image is not shown inside the article. |

Rules:

- Only flat `key: value` lines are supported (no lists or nested YAML). Values may be quoted with `"` or `'`;
  quote a value if it contains `: `.
- `layout` is not needed and is ignored (with a build warning), like any other unknown key.
- The build fails with a clear error if `title` or `description` is missing or empty, if the front matter is
  not closed or cannot be parsed, if a date is not a real `YYYY-MM-DD` date, if the slug is invalid, or if
  `image` is not a `/` path or `https://` URL.

## Body

- Standard Markdown plus tables. Start with text or `##` headings; the title is added as the `<h1>`.
  If the body begins with a `# Heading`, it is dropped so the title is not repeated.
- Links to site pages: write `[manual]({{ '/manual/' | relative_url }})` or `[privacy]({{ '/privacy' | relative_url }})`,
  as on the existing pages. A plain `/manual/` link would miss the `/fridge-pick-support` prefix.
- Images inside the article must be served from this site (the Content-Security-Policy allows `img-src 'self'`). Put them in `site/assets/img/` (720 px wide WebP) and reference them as `![alt]({{ '/assets/img/name-720.webp' | relative_url }})`. Images in a paragraph are centred and at most 320 px wide. A plain app screenshot without a device frame can use `<img class="raw-shot" src="{{ '/assets/img/name-720.webp' | relative_url }}" width="720" height="1564" alt="…">` to get rounded corners and a border.
- Store badge: use the site's own official badge file, as in the call to action of `what-can-i-cook.md` (`<a class="store-badge" …><img src="{{ '/assets/app-store-badge-black.svg' | relative_url }}" …></a>`). Do not add a Google Play badge until `stores.google_play` is set in `site/config.json`.
- English only. The build fails if `/ru/` or a Russian hreflang appears.

## Build

```sh
python3 -m venv .venv && .venv/bin/pip install jinja2 markdown
.venv/bin/python site/build.py
```

This regenerates `docs/`, including `docs/articles/index.html` and `docs/articles/<slug>/index.html`.
Commit the article sources **and** the regenerated `docs/`, because GitHub Pages publishes `docs/` as is.
