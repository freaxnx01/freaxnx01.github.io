---
name: featured
description: Maintain the Featured row of the Games Hub (at most 4 games) — propose a new list from what is going on in the game repos and what gets played, or set a list the user names. Use when the user asks which games should be featured, wants a new Featured list ("neue Featured-Liste", "Featured aktualisieren", "stell X bei Featured rein"), or asks how the picks are made.
---

# Featured

The row above "All games" on freax.games shows copies of the cards marked
`data-featured="1".."4"` in the root `index.html`; the number is the order. It is picked by
hand. **At most 4 games**, never more; 4 makes a clean 2x2 block, 3 one row.

## Propose

1. `git fetch` and rebase on `origin/master`, then
   `direnv exec . python3 scripts/featured.py report --days 14`: features and fixes merged
   per repo, Umami visitors, current picks. Longer range if little happened.
2. Read the active projects from the private focus file (the `/focus` command names its path).
   The list follows it: the main project takes position 1, side projects come next if visitors
   can already play them, finished well-known games fill the rest. Only game names leave that
   file, never its goals or notes. No focus file → go by the figures alone.
3. Read what the numbers don't say for the top candidates: the latest feature titles
   (`gh api repos/freaxnx01/<repo>/commits`), `news/posts.json`, the card itself (beta note,
   mobile, gallery, video).
4. Suggest 3 or 4, each with a one-line reason, and name what drops out and why.

What makes a good list:

- **Something is happening**: new features people can see. Commits alone say little (docs,
  CI, refactoring), and visitor numbers are small and include the maintainer.
- **Rhyflitzer Zürich may stand next to Rhyflitzer.** They share a repo, so the report shows
  the same figures for both. The maintainer chose to keep both cards (2026-12-29); don't
  propose dropping Zürich just because of the shared repo.
- **At least two finished games**, so the row is not mostly betas. Never a game that is
  under construction or known to be broken right now.
- **A mix** of genres, and at least one game that works on a phone.
- Position 1 is the first thing visitors see: a finished game.

## Decide and set

The user decides: show the list and ask with the interview tool, the suggestion first. If
they already named the games, set exactly those.

1. `python3 scripts/featured.py set <slug> <slug> ...` (order = position). It refuses more
   than 4, duplicates and unknown slugs.
2. Look at the row once at 1280 and 390 px, then run `tests/test_featured.py` and
   `tests/test_hub_beta_browser.py`.
3. Commit as `feat(hub): Featured shows …`, push to `master`, check that it is live.

GitHub auth: only the direnv `GH_TOKEN`; on 401 stop and tell the user.

If you run into blockers, find a solution and update this skill for the future.
