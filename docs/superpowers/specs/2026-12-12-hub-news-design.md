# Hub news: highlights for friends and family (DE/EN), feed, newsletter, ntfy

Date: 2026-12-12. Status: draft for maintainer review.

## Intent

Friends and family play the games on freax.games. They should see **what is new
across all games** without reading developer changelogs, and get a nudge to come back
and try it. Only **highlights** count: a new game mode (e.g. "Gleichnamige Orte" in the
Geo-Quiz), new objects and tools in Barrel Blast, the plane in Rhyflitzer. Small fixes do
not appear.

A news post should take the reader **as directly as possible into the feature**: one
click on the post opens the game in that mode.

## Goals

- A news area on the hub with posts in **German and English**, newest first.
- Each post: date, game, title, 1–3 sentences, optional screenshot(s), optional YouTube
  link, a "Play it" link that deep-links into the game.
- Hub cards show a **NEU / NEW** marker when the game has a post newer than the
  reader's last visit.
- An **Atom feed** per language, generated from the posts.
- A **newsletter** (hosted cloud service) that mails new posts from the feed.
- An **ntfy** push per new post on the maintainer's server, topic readable without login.
- Posts are **curated**: Claude proposes highlights from the games' changelogs and drafts
  posts; the maintainer approves before anything is published.

## Non-goals

- Translating the rest of the hub (it stays English; only the news area is bilingual).
- A full changelog aggregator. The games' own release notes (ai-instructions #69) stay
  the complete record; the hub shows a hand-picked subset.
- Web push, WhatsApp, Telegram (considered, not now).
- Building the per-game deep links inside this project (see "Deep links").

## Anti-goals (failure even if it works)

- Posts read like commit messages ("fix(era): …"). The audience is family, not devs.
- Every fix becomes a post, or the newsletter mails more than about once a week.
- A "Play it" link that lands on a broken or confusing screen.
- Personal data of subscribers on GitHub, or tracking in the mails beyond what the
  privacy notice states.

## Approaches considered

- **A: Highlight flag in each game's changelog**, hub collects `release-notes.json`.
  One source, written at change time. Rejected for now: only 3 games will have release
  notes soon (Rhyflitzer, Barrel Blast #175, Tschau Sepp #53), and pipeline agents would
  decide what a highlight is.
- **B: Curated posts in the hub repo, drafted by Claude (chosen).** Works today for all
  games, texts written for the audience, the maintainer approves each post.
- **C: A as suggestions for B.** Worth it once most games publish release notes; B's
  drafting step can later read `release-notes.json` instead of `CHANGELOG.md`.

Maintainer picked **B** (2026-12-12).

## Decided by the maintainer

- Audience friends and family, highlights only (2026-12-12).
- Newsletter as a weekly digest; provider chosen after a comparison (2026-12-12).
- Channels: hub news area, NEU markers on cards, RSS/Atom, hosted newsletter, ntfy on
  the own server (`ntfy.home.freaxnx01.ch`) (2026-12-12).
- Posts in DE and EN.
- Screenshots and, where it fits, a YouTube link per post.
- A click on a post leads as directly as possible into the game's mode.
- Release notes of visual changes get screenshots (ai-instructions rule, below).

## Design

### Post source: `news/posts.json`

One hand-maintained file in the hub repo, newest first:

```json
[
  {
    "id": "2026-12-12-geo-gleiche-orte",
    "date": "2026-12-12",
    "game": "geography-quiz",
    "title": { "de": "Buchs, Buchs oder Buchs?", "en": "Buchs, Buchs or Buchs?" },
    "text": { "de": "Neuer Modus im Geo-Quiz: …", "en": "New mode in the Geo Quiz: …" },
    "images": ["news/img/2026-12-12-geo-gleiche-orte.webp"],
    "video": "https://www.youtube.com/watch?v=…",
    "play": "https://geography-quiz.freax.games/?go=same-places"
  }
]
```

- `id` is stable and unique (date + slug); feed entry ids and the ntfy dedupe use it.
- `game` is the hub slug (the short-link folder name, e.g. `barrel-shooter`), so the
  card and the game title can be looked up. `"hub"` for hub-wide news.
- `images` optional (0–3), stored in `news/img/`, WebP, max 1280 px wide.
- `video` optional, YouTube URL; shown as a link with a thumbnail, not an embedded player
  (no YouTube cookies on the hub).
- `play` optional; default is the game's subdomain root.
- Text is plain text with `**bold**` only; rendered escaped.

### News area on the hub

- A "News" link in the hub header opens `/news/` (own page `news/index.html`, static,
  rendered client-side from `posts.json` by `news/news.js`). The hub root shows the
  **latest 3 posts** in a compact strip above the Featured row, with "All news →".
- Language: German when `navigator.language` starts with `de`, else English; a DE/EN
  toggle on the news page and strip, stored in `localStorage` (`gg-news-lang`).
  *(My call: the hub has no language system today; this keeps it local to the news.)*
- Each post: date, game title with the card's thumbnail, title, text, images (lightbox
  via the existing `lightbox.js`), video link, "Jetzt spielen / Play it" button → `play`.
- Every post has an anchor (`/news/#<id>`) so feed, newsletter and ntfy link to it.

### NEU markers on cards

- `localStorage["gg-news-seen"]` stores the **ids** of posts the reader has seen.
  A post counts as seen when it is opened on the news page (scrolled into view there)
  or when the reader clicks that game's card / the post's Play link. Showing the strip on
  the hub root does **not** count, so the marker survives an ordinary hub visit.
  *(My call, from the builder check: a date would let the marker vanish on the next load
  and miss two posts on the same day.)*
- A card gets a NEU/NEW marker while it has an unseen post younger than 30 days.
  First visit (nothing stored): only posts of the last 14 days count.
- Independent of `data-added` (that is "new game"; this is "new in the game").

### Feeds

- `scripts/build_news.py` generates `news/feed.de.xml` and `news/feed.en.xml` (Atom,
  last 20 posts, image as `<img>` in the content, link to `/news/#<id>`).
- Run it after editing `posts.json` and commit the output with the post, like
  `make_short_links.py`. A test checks the feeds are in sync with `posts.json`.
- `<link rel="alternate" type="application/atom+xml">` on the hub and news page.

### Language of the channels

*(My call.)* The audience is mostly German-speaking family. ntfy pushes are **German**;
the newsletter starts with a **German** list. English readers get the English news page
and `feed.en.xml`; an English list is added only if the chosen provider allows two lists
for free. The English news page says so honestly (feed yes, mail German only).

### Newsletter (hosted cloud service)

- A hosted service sends a **weekly digest** (maintainer, 2026-12-12): at most one mail
  per week with all feed entries added since the last one (RSS-to-email digest), German
  list first; English list only if the service supports two lists on the free plan.
- Sign-up form on the news page (the service's embed or a plain form POST), double
  opt-in, unsubscribe link in every mail.
- Privacy notice on the hub: newsletter provider, its server location, what is stored,
  how to unsubscribe. The hub has no privacy page yet; add one (`/privacy/`) and link it
  from the footer and the form.
- Provider: **open, the maintainer chooses** (see "Open"). No subscriber data in the repo.
  The newsletter is the **last step** of the plan; everything else ships without it.

### ntfy

- Topic `freax-games` on `ntfy.home.freaxnx01.ch`, ACL: anonymous **read-only**,
  publish only with a token (server default stays `deny-all`). Maintainer step on CT 134.
- A GitHub Actions workflow in the hub repo runs on push to `master` when `posts.json`
  changes: for each post id not yet announced, `POST` to the topic with title, short
  text, click URL `/news/#<id>`, and the first image as attachment URL.
  Token in repo secret `NTFY_TOKEN`.
- Already-announced ids: the workflow compares `posts.json` with the previous commit;
  only new ids are sent (a reworded post is not re-sent). It waits for the Pages deploy
  of that commit before sending, so the click target exists.
- The news page explains how to subscribe (ntfy app → server
  `https://ntfy.home.freaxnx01.ch` → topic `freax-games`).

### Drafting posts (curation)

- A helper (`scripts/news_candidates.py`) lists, per game, changelog entries since the
  last post for that game (reads each game's `CHANGELOG.md` via `gh api`, or
  `release-notes.json` when the game has one), grouped by game, `Added` first.
- Claude turns the picked candidates into draft posts (DE and EN, family tone, 1–3
  sentences), proposes a screenshot (capture via `scripts/capture_screenshots.py`
  recipes or reuse the release-note screenshot) and a `play` link, and shows the drafts.
  The maintainer approves, then the post is committed and pushed.
- Rhythm: on demand ("News schreiben"); suggested about weekly. No automatic posting.

### Launch

*(My call.)* Launch with up to three starter posts (Geo-Quiz same-name places once #26
is live, Barrel Blast objects and tools, Rhyflitzer plane) so the page is not empty.
The launch is **silent**: the ntfy workflow skips the commit that creates `posts.json`
(no previous version = seed, nothing sent), and the newsletter service is connected
to the feed only after launch, set to skip existing entries. The first announcement is
the next post after launch.

### Deep links into games

- A post's `play` URL uses a query parameter the game understands, convention
  `?go=<id>` (same ids as the testhub `{go: <id>}` registrations where they exist).
- The hub does not implement this. When a post needs a deep link the game lacks, a
  `feat` issue goes to that game repo ("open mode X from `?go=<id>`"); until it lands,
  `play` points to the game root. First case: game-geography-quiz #26 should accept
  `?go=same-places`.
- A shared snippet for public `?go=` handling belongs in ai-instructions; out of scope
  here, noted as follow-up.

## ai-instructions: screenshots for visual changes (small change)

- Rule in the browser-game changelog reference
  (`.ai/references/browser-game/changelog.md`): an entry for a change you can **see**
  (new object, new look, new screen, layout change) gets at least one screenshot.
- Format: an indented sub-bullet under the entry, after `- en:`:
  `- img: docs/release-notes/<version-or-date>-<slug>.webp`, path relative to the game
  folder; WebP, max 1280 px wide.
- `release-notes.json` gains an optional `"images": [...]` per entry (absolute URLs at
  deploy); `release-notes.js` shows them as thumbnails that open full size.
- Pipeline PRs that change visuals already need before/after screenshots for review;
  the "after" one is reused as the release-note image.
- Delivered as an issue in freaxnx01/ai-instructions extending the #69 spec.

## Constraints

- Static GitHub Pages site from `master`; no server code on the hub. Generated files are
  committed.
- Images in the repo stay small (WebP, ≤ 1280 px, ≤ 200 KB each).
- No third-party cookies on the hub; YouTube only as a link.
- Umami: track a `news-open` and `news-play` event only if the hub gets Umami; not part of
  this project.

## Open (maintainer)

- Newsletter provider. Before the newsletter step, Claude compares Buttondown (US,
  RSS-to-email confirmed), CleverReach (DE, free up to 250 recipients), Brevo (FR, free
  300 mails/day) and Get a Newsletter (SE) on their current pages: weekly RSS digest on
  the free plan, EU servers, embeddable double-opt-in form. The maintainer picks from
  1–2 proposals.

## Left to the builder

- Exact visual design of the strip and news page (follow `style.css`).
- Atom details, script structure, tests (pytest like `tests/`).
- Wording of the subscribe instructions.
