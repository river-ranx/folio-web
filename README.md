# Folio — Every file your AI writes. Read it and edit it right where it is.

The marketing website for **Folio Pro**, a Mac app for the files your AI agents write: run Claude Code, ChatGPT and Gemini side by side, read and edit Markdown and Office files in place, and undo any bad edit with version history. Windows is coming.

Folio Pro is the only edition on the site, and every download button points to `releases/latest/download/Folio-Pro.zip` (the latest GitHub Release asset). The URL lives in one place: the `PRO_URL` constant in `scripts/build.py`.

🌐 **Live**: [https://river-ranx.github.io/folio-web/](https://river-ranx.github.io/folio-web/)

## Stack

- Static site, hosted on GitHub Pages (main branch, root)
- Pages are **generated** by `scripts/build.py` (standard library only) from `src/` — the HTML in the repo root is build output, don't edit it by hand
- Shared `assets/site.css` and `assets/site.js`; no framework

## Pages and languages

Each language is its own URL with its text in the HTML (so crawlers need no JS), linked with `hreflang`:

| Page | English | 简体中文 |
| --- | --- | --- |
| Home | `/` | `/zh/` |
| Agents | `/ai-agents/` | `/zh/ai-agents/` |
| Markdown editor | `/markdown-editor/` | `/zh/markdown-editor/` |
| Office editor | `/office-editor/` | `/zh/office-editor/` |
| PDF toolbox | `/pdf-toolbox/` | `/zh/pdf-toolbox/` |

The home page sends first-time visitors whose browser prefers Chinese to `/zh/`; the language menu remembers an explicit choice in `localStorage`.

## Editing

```bash
python3 scripts/build.py     # regenerate pages, sitemap.xml, robots.txt, 404.html — commit the output
```

- Copy (both languages): `src/i18n.json`
- Page sections: `src/sections/*.html`, `src/hero.html`; which sections/FAQ items each landing page uses: `LANDINGS` in `scripts/build.py`
- Canonical host: `SITE_URL` in `scripts/build.py` (change it once when moving to a custom domain, and add a `CNAME`; `robots.txt` only takes effect at a domain root)
- Images: put PNG originals in `assets/landings/` / `assets/welcome/`, then `python3 scripts/build-images.py` (needs Pillow) makes the WebP/`-1000.webp` variants, icons and the social share images (`og-image.jpg` for home, `og-<slug>.jpg` per landing page; which screenshot each landing page uses is `og` in `LANDINGS`)
- `sitemap.xml` `lastmod` and the `dateModified` in JSON-LD come from `scripts/lastmod.json`: a page's date only moves when its generated content changes, so commit that file together with the build output
- Fonts: `python3 scripts/build-fonts.py` after Chinese copy gains new characters (see the script header)

## Local preview

```bash
python3 -m http.server 8765 --bind 127.0.0.1
# then open http://127.0.0.1:8765/
```

## Deploy

Pushing to `main` is the deploy. GitHub Pages serves the repo root.

## Structure

```
index.html, zh/, <slug>/, zh/<slug>/   # generated pages
404.html, sitemap.xml, robots.txt      # generated
src/                                   # i18n.json, hero, sections, svg defs
scripts/                               # build.py, build-images.py, build-fonts.py
assets/
  site.css, site.js                    # shared styles / interactions
  fonts/                               # self-hosted, SIL OFL
  landings/, welcome/                  # screenshots (PNG originals + generated WebP)
  app-icon.png, icon-180.png, favicon-32.png, og-image.jpg
design/                                # design notes and tokens
```
