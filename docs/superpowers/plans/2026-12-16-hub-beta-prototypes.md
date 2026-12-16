# Hub beta prototypes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A `🧪 Beta` card for the Rhyflitzer Zürich PoC on freax.games, its own filter, always sorted last, in Featured, with a hint on the Rhyflitzer card.

**Architecture:** One more card in the static hub `index.html` flagged `data-beta="true"`. `filter.js` learns a `beta` primary filter, keeps beta cards last in both sort orders and skips them for 🎲 Random. `featured.js` is unchanged (the card just gets `data-featured="4"`).

**Tech Stack:** Vanilla HTML/CSS/JS (classic scripts, no build), Python 3 + pytest + Playwright (existing).

**Spec:** `docs/superpowers/specs/2026-12-16-hub-beta-prototypes-design.md`

## Global Constraints

- Play link: `https://rhyflitzer.ch/poc/webgpu-zuerich/` (`target="_blank" rel="noopener"`, like every card).
- Title `Rhyflitzer Zürich (Beta)`; badge text `🧪 Beta`, class `badge badge--beta`; note text `WebGPU · Chrome/Edge recommended · no missions yet`.
- Filter button text `🧪 Beta & Prototypes`, `data-filter="beta"`, placed right after the `🚧 Under construction` button.
- Hint on the Rhyflitzer card: link text `🧪 New: Zürich prototype →`, same href as the play link above.
- Card attributes exactly: `data-modes="solo" data-category="racing" data-added="2026-12-16" data-beta="true" data-featured="4"`.
- Screenshots already committed: `assets/game-rhyflitzer-zuerich.png`, `assets/game-rhyflitzer-zuerich-icon.png`. Do not regenerate them (the pipeline has no WebGPU).
- Do not touch `.github/workflows/`.

## Review Focus

- Sort "Newest first": the beta card is the newest (`data-added` 2026-12-16) but must still be last.
- Mode filter "Single player": the beta card (`data-modes="solo"`) shows, after all regular solo games.
- 🎲 Random with only the beta filter active: the button is disabled (no non-beta card visible), never opens the PoC.
- `🚧 Under construction` filter: shows no beta card; the beta filter shows no WIP card.
- Featured copy of the beta card keeps its badge and note, and Featured still hides while a filter is active.

---

### Task 1: Beta card, badge, Featured slot, Rhyflitzer hint, short link

**Files:** `index.html`, `style.css`, `rhyflitzer-zuerich/index.html`, `CLAUDE.md`, `tests/test_hub_beta_browser.py`

**Interfaces:**
- Produces: `.card[data-beta]` (used by Task 2), `.badge--beta`, `.card__note`, `.card__beta-link`.

- [ ] **Step 1: Write the failing tests** in `tests/test_hub_beta_browser.py` (serve the repo root with `http.server` in a thread, Playwright Chromium, as in `tests/test_short_links_browser.py`):
  - `test_beta_card_has_badge_note_and_play_link`: in `.hub__grid`, the card whose `.card__title` is `Rhyflitzer Zürich (Beta)` has `data-beta="true"`, a `.badge--beta` with text `🧪 Beta`, a `.card__note` with text `WebGPU · Chrome/Edge recommended · no missions yet`, `.card__play` href `https://rhyflitzer.ch/poc/webgpu-zuerich/`, thumb src `assets/game-rhyflitzer-zuerich-icon.png`.
  - `test_beta_card_is_fourth_in_featured`: `#featured .card` titles == `["Rhyflitzer – Map Madness", "Barrel Blast", "Tschau Sepp", "Rhyflitzer Zürich (Beta)"]`; the fourth copy contains `.badge--beta`.
  - `test_rhyflitzer_card_links_the_prototype`: the grid card titled `Rhyflitzer – Map Madness` has `.card__beta-link a` with text `🧪 New: Zürich prototype →` and href `https://rhyflitzer.ch/poc/webgpu-zuerich/`.
  - `test_short_link_stub_for_the_prototype`: `rhyflitzer-zuerich/index.html` exists and contains `https://rhyflitzer.ch/poc/webgpu-zuerich/`.
- [ ] **Step 2: Run** `python3 -m pytest tests/test_hub_beta_browser.py -v` → FAIL (card missing).
- [ ] **Step 3: Implement.**
  - `index.html`: add the card as the **last** `<article>` in `.hub__grid`, markup like the other cards (thumb with `data-full="assets/game-rhyflitzer-zuerich.png"`, `data-title`, `aria-label`), description: `Drive and fly through Zürich from Altstetten to the Zoo — the Altstadt, the Limmat and about 30,000 buildings from real map data, in WebGPU.`; badges `🧪 Beta` then `Solo`; then `<p class="card__note">…</p>`; then the play link.
  - On the Rhyflitzer card, add `<p class="card__beta-link"><a href="https://rhyflitzer.ch/poc/webgpu-zuerich/" target="_blank" rel="noopener">🧪 New: Zürich prototype →</a></p>` right before its `.card__play`.
  - `style.css`: `.badge--beta` in the style of `.badge--wip` with a violet tone (`#c39bff`); `.card__note` small dim mono line (`font-size: 0.72rem; color: var(--text-dim)`); `.card__beta-link` small accent link without underline, underline on hover.
  - Run `python3 scripts/make_short_links.py` and commit the generated `rhyflitzer-zuerich/index.html`.
  - `CLAUDE.md`: one paragraph under the Featured paragraph: prototypes get a normal card with `data-beta="true"`, the `🧪 Beta` badge and a `.card__note` line; filter.js keeps them last and out of 🎲 Random; tech demos get no card; screenshots of WebGPU prototypes come from a maintainer session (GPU browser).
- [ ] **Step 4: Run** the tests → PASS; also `python3 -m pytest tests/test_make_short_links.py tests/test_hubsite.py -q` → PASS.
- [ ] **Step 5: Commit** `feat(hub): beta card for the Rhyflitzer Zürich prototype (#62)`.

### Task 2: Beta filter, beta last in every sort, Random skips beta

**Files:** `index.html`, `filter.js`, `tests/test_hub_beta_browser.py`

**Interfaces:**
- Consumes: `.card[data-beta]` from Task 1.
- Produces: primary filter value `"beta"` in `filter.js`.

- [ ] **Step 1: Write the failing tests** (same file):
  - `test_beta_filter_shows_only_beta_cards`: click `[data-filter="beta"]` (text `🧪 Beta & Prototypes`, placed right after `[data-filter="wip"]`) → visible grid cards (no `card--hidden`) are exactly the `[data-beta]` cards; `#featured` is hidden.
  - `test_wip_filter_shows_no_beta_card`: click `[data-filter="wip"]` → no visible `[data-beta]` card.
  - `test_beta_card_is_last_under_all_in_both_sorts`: under "All", the last visible grid card is the beta card; select `#sort-select` value `newest` → still last; back to the default → still last.
  - `test_single_player_shows_beta_last`: click `[data-filter="solo"]` → the beta card is visible and the last visible card.
  - `test_random_never_picks_beta`: stub `window.open` to record its URL; under "All" click `#random-game-btn` 40 times → no recorded URL equals the PoC URL; with the beta filter active the button is `disabled`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** in `filter.js`:
  - `matches(...)`: `if (primary === "beta") return cardBeta && common;`; WIP logic unchanged (a beta card is never WIP).
  - `sortCards(mode)`: after ordering, stable-partition so every `[data-beta]` card follows the regular cards (also for the default A–Z document order).
  - Random: pick only among visible cards without `data-beta`; `randomBtn.disabled` when that list is empty (in `apply()`).
  - `index.html`: the filter button after the WIP button: `<button type="button" class="filter-btn" data-filter="beta" aria-pressed="false">🧪 Beta &amp; Prototypes</button>`.
- [ ] **Step 4: Run** `python3 -m pytest tests/test_hub_beta_browser.py tests/test_news_browser.py -q` and `node --test tests/news/*.test.mjs` → PASS.
- [ ] **Step 5: Commit** `feat(hub): beta & prototypes filter, beta cards last and out of Random (#62)`.
