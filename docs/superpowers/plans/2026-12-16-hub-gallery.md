# Hub gallery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Steam-style gallery in the hub lightbox: arrows, thumbnail strip, counter, click-to-load YouTube videos, driven by `gallery/gallery.json`.

**Architecture:** `gallery.json` maps a card slug to image/video entries. A new classic script `gallery.js` (pure data helpers on `window.GGGallery`, no DOM) and an extended `lightbox.js` that builds the items list for a clicked card thumbnail (its `data-full` first, then the gallery). Videos are a poster button; the YouTube iframe is created only on click.

**Tech Stack:** Vanilla HTML/CSS/JS (classic scripts, no build), Python 3 + pytest + Playwright, `node --test` for the pure helpers.

**Spec:** `docs/superpowers/specs/2026-12-16-hub-gallery-design.md`

## Global Constraints

- Data file `gallery/gallery.json` and the images in `gallery/rhyflitzer-zuerich/` are already committed. Do not regenerate or replace them.
- Slug of a card = the `x` in its `assets/game-x-icon.png` thumbnail (same rule as `news/news-hub.js`).
- Entry shapes: `{"type":"image","src","caption"}` and `{"type":"video","youtube","poster","caption"}`; `poster` is required for videos and is a repo file.
- The YouTube iframe is created only after a click on the video's play button: `https://www.youtube-nocookie.com/embed/<id>?autoplay=1&rel=0`, `allow="autoplay; encrypted-media; picture-in-picture; fullscreen"`, `allowfullscreen`. No request to youtube.com / ytimg.com before that click.
- A card with no gallery entry behaves exactly as before: no arrows, no strip, no counter.
- News images (`data-full` outside `.card`) keep the single-image view.
- Hub text is English. Do not touch `.github/workflows/`.

## Review Focus

- A video item that is closed, skipped with the arrows, or replaced by another item removes its iframe (no sound after closing).
- Opening the lightbox on a card without gallery entries shows no strip and no arrows; first and last item disable the matching arrow (no wrap-around).
- A malformed or missing `gallery.json` (404, invalid JSON, entry without `src`/`youtube`) leaves every card working as today.
- A `youtube` value with characters outside `[A-Za-z0-9_-]` is rejected (no iframe, item skipped).
- The Featured copy of a card opens the same gallery as its grid card; the `🖼 N` tag appears on both.

---

### Task 1: Data helpers and the gallery lightbox

**Files:** `gallery.js`, `lightbox.js`, `index.html`, `style.css`, `tests/gallery/gallery.test.mjs`, `tests/test_hub_gallery_browser.py`

**Interfaces:**
- Produces `window.GGGallery` (in `gallery.js`, loadable in Node via `module.exports` guard like `news/news-core.js`):
  - `slugOf(src: string): string|null` — `"assets/game-x-icon.png"` → `"x"`, anything else → `null`.
  - `normalize(raw: unknown): object` — returns `{slug: Item[]}` keeping only valid entries: images need a non-empty `src`; videos need `youtube` matching `^[A-Za-z0-9_-]{6,20}$` and a non-empty `poster`; `caption` defaults to `""`; anything that is not an object/array yields `{}`.
  - `itemsFor(mainFull: string, title: string, gallery: object, slug: string|null): Item[]` — first item `{type:"image",src:mainFull,caption:title}`, then the slug's entries; just the first item when the slug has none.
  - `embedUrl(id: string): string` — the nocookie embed URL from the constraints.

- [ ] **Step 1: Write the failing tests.**
  - `tests/gallery/gallery.test.mjs` (`node --test`): `slugOf` (valid, `null` for `assets/dogwash-icon.png`? — that one has no `game-` prefix → `null`), `normalize` (drops an image without `src`, a video without `poster`, a video with id `"a b"`, non-array input), `itemsFor` (order: card screenshot first; unknown slug → one item), `embedUrl`.
  - `tests/test_hub_gallery_browser.py` (http.server in a thread + Playwright, as `tests/test_hub_beta_browser.py`): (a) click the Zürich card thumbnail → `#lightbox.is-open`, counter text `1 / 8`, 8 thumbnail buttons, "next" moves to `2 / 8` with the first gallery caption, "previous" is disabled on item 1 and "next" on item 8; ArrowRight/ArrowLeft/Escape work. (b) a card without entry (Kit Racer) opens with no `.lightbox__strip` and no arrows. (c) route `**/gallery/gallery.json` to a fixture with one video entry for `rhyflitzer-zuerich` (poster = an existing webp): open, go to the video item, assert there is a `.lightbox__play` button and **no** `iframe`; collect all requests and assert none to `youtube`/`ytimg` hosts; click play → one `iframe` whose `src` starts with `https://www.youtube-nocookie.com/embed/` (route that host to an empty page); press next → the iframe is gone. (d) route `gallery.json` to 404 and to invalid JSON: every card still opens the single-image lightbox. (e) the `🖼 8` tag is on the Zürich card and on its Featured copy, absent on Kit Racer.
- [ ] **Step 2: Run** `node --test tests/gallery/*.test.mjs` and `python3 -m pytest tests/test_hub_gallery_browser.py -q` → FAIL.
- [ ] **Step 3: Implement.**
  - `gallery.js` as specified (classic script, IIFE, `module.exports` guard).
  - `index.html`: load `gallery.js` before `lightbox.js`; extend the `#lightbox` markup with a `.lightbox__prev` / `.lightbox__next` button pair (`aria-label` "Previous"/"Next"), a `.lightbox__counter`, a `.lightbox__stage` that holds either the existing `.lightbox__img` or a video block, and an empty `.lightbox__strip`.
  - `lightbox.js`: fetch `gallery/gallery.json` once at load (`fetch(...).then(r => r.ok ? r.json() : {}).catch(() => ({}))` → `normalize`); on opening from a `[data-full]` element inside a `.card`, derive the slug from the card's thumbnail `src` and build the items; render item `i` (image → `.lightbox__img`; video → poster `<img>` + `.lightbox__play` button; click creates the iframe and replaces the poster); every render and `close()` first removes any iframe. Strip = one `button.lightbox__thumb` per item (image src or poster, `aria-label` = caption), the active one marked `aria-current="true"`. Arrows disabled at the ends. Keys: ArrowLeft/ArrowRight when open. Elements outside `.card` keep the current single-image path with the strip, arrows and counter hidden.
  - After the gallery data has loaded, add `<span class="card__gallery-count">🖼 N</span>` into each card (grid and Featured copy) whose slug has entries, as a child of the thumbnail's parent card, N = entries + 1.
  - `style.css`: `.lightbox__prev/__next` (round buttons left/right, `:disabled` dimmed), `.lightbox__counter`, `.lightbox__strip` (scrollable row of 64×40 thumbs, active outlined in `var(--accent)`), `.lightbox__play` (large centered round button over the poster), `.card__gallery-count` (small mono tag, bottom-left of the thumbnail, like `.badge--new` is top-left); the lightbox caption must stay above the strip. On phones (`max-width: 700px`) the thumbnail strip stays and the arrows sit at the lower corners.
- [ ] **Step 4: Run** the tests from step 2 plus `python3 -m pytest tests/test_hub_beta_browser.py tests/test_news_browser.py -q` and `node --test tests/news/*.test.mjs` → PASS.
- [ ] **Step 5: Commit** `feat(hub): screenshot and video gallery in the lightbox (#64)`.

### Task 2: Privacy note and docs

**Files:** `privacy/index.html`, `CLAUDE.md`, `tests/test_news_browser.py`

- [ ] **Step 1: Write the failing test** in `tests/test_news_browser.py`: `/privacy/` DE text contains `YouTube` and `youtube-nocookie.com`, the EN text contains `YouTube` and "only after"; extend the existing processors test, do not add network access.
- [ ] **Step 2: Run** it → FAIL.
- [ ] **Step 3: Implement.** `privacy/index.html`: in both the German and the English block add a short sub-heading "Videos (YouTube)" / "Videos (YouTube)" with: videos in the gallery are loaded from YouTube (Google) only after a click on a video, via `youtube-nocookie.com`; before the click nothing is requested from YouTube. German text uses capitalised "Du/Dich/Dein". `CLAUDE.md`: a "Gallery" paragraph under "News": entries live in `gallery/gallery.json` keyed by card slug, images in `gallery/<slug>/` as webp ~1280 px, videos need a repo `poster` and a YouTube id, WebGPU screenshots come from a maintainer session.
- [ ] **Step 4: Run** `python3 -m pytest tests/test_news_browser.py tests/test_hub_gallery_browser.py -q` → PASS.
- [ ] **Step 5: Commit** `docs(hub): privacy note for gallery videos, CLAUDE.md gallery section (#64)`.
