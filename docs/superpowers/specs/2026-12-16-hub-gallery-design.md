# Hub: screenshot and video gallery per game (#64)

## Intent

A visitor should get an idea of a game before playing it: several screenshots and, where
there is one, a short video, like the media strip on a Steam store page. First game with
a gallery: **Rhyflitzer Zürich (Beta)**, whose seven images are committed with this spec.

## Decisions (maintainer, 2026-12-16)

- **Extend the existing lightbox** (no per-game page): a click on a card's thumbnail opens
  the lightbox as today, now with arrows, a thumbnail strip and a counter.
- **Videos come from YouTube**, channel `@freax-games`, one playlist per game. They sit in
  the gallery next to the images and **never play on their own**: the lightbox shows a poster
  with a play button, YouTube loads only after the click (`youtube-nocookie.com`).
- Videos/reels directly on the hub page, not autoplay (original request).

## My calls (not discussed, correct me)

- **Data:** one file `gallery/gallery.json`, keyed by the card slug (the `x` of
  `assets/game-x-icon.png`, as `news-hub.js` already reads it). Entries:
  `{"type":"image","src":"gallery/<slug>/<file>.webp","caption":"..."}` and
  `{"type":"video","youtube":"<id>","poster":"gallery/<slug>/<file>.webp","caption":"..."}`.
  Captions are English, like the hub.
- **Poster is mandatory and self-hosted.** Loading YouTube's thumbnail would already contact
  YouTube before any click, so the poster is a file in the repo.
- **Order:** the card's own screenshot (`data-full`) is always item 1; the gallery entries
  follow. A card with no entry in `gallery.json` behaves exactly as today (single image, no
  arrows, no strip).
- **Card marker:** a card with a gallery shows a small `🖼 N` tag on its thumbnail (N = items
  including the card screenshot), so visitors can see which games have more to look at.
- **Privacy:** `/privacy/` (DE + EN) gets a paragraph: YouTube (Google) loads only after a
  click on a video, with `youtube-nocookie.com`; nothing is loaded before.
- **Images:** webp, about 1280 px wide, quality 80, 30–140 KB each, in `gallery/<slug>/`.
- **Keyboard:** left/right arrows move, Esc closes, focus stays inside the dialog (arrow
  buttons and thumbnails are real buttons).
- **Featured copies:** a Featured card gets the same gallery (the lightbox finds the slug from
  the thumbnail like the grid card does).
- **News images** (`data-full` on `/news/` posts) are not cards and keep the single-image view.

## Non-goals

- No videos yet (no clips exist); the code supports them and a test uses a fixture.
- No gallery editing tool, no automatic capture, no per-game page.
- Other games get their galleries later by adding entries to `gallery.json`.

## Approaches

1. **Per-game detail page** — rejected: the short links go straight into the games today.
2. **Gallery inside the existing lightbox (chosen)** — least change, works on every card and
   on the Featured copies.
3. **Inline carousel on the card** — rejected: cards are small, a carousel would crowd them
   and fight with the screenshot click.
