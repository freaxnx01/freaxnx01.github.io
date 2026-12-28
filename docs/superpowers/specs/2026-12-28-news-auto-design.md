# Hub news on autopilot: Claude picks and publishes highlights weekly

Date: 2026-12-28. Status: draft for maintainer review.
Builds on: `docs/superpowers/specs/2026-12-12-hub-news-design.md` (news area, feeds,
weekly Brevo digest). This spec changes **who publishes**; everything else there stays.

## Intent

The maintainer wants the hub to look alive before the first Instagram and Reddit posts
(press roadmap, game-rhyflitzer #2107): new visitors should find recent news, a feed and
a newsletter to subscribe to. Writing posts by hand did not happen: two posts since
2026-12-12. So Claude picks the highlights from the game changelogs **on its own**,
beta games included, publishes them on the hub and in the feeds, and the existing Sunday
digest mails them out.

## Decided by the maintainer (2026-12-28)

- **Auto-publish.** Claude picks, writes and publishes; no approval step. A post the
  maintainer dislikes is deleted afterwards. This replaces "the maintainer approves
  before anything is published" and "No automatic posting" in the 2026-12-12 spec.
- **Beta games count** (cards with `data-beta="true"`, e.g. Rhyflitzer Zürich,
  Halberdia, Civitas).
- **The newsletter is sent automatically** from those posts (the existing weekly digest;
  it already sends without approval once the Brevo secrets exist).
- **Approach A:** a weekly GitHub Actions workflow in this repo runs Claude Code with the
  existing `CLAUDE_CODE_OAUTH_TOKEN` secret and commits straight to `master`
  (unprotected). Images come from material already in the repo; no new screenshots.

## Goals

- Every Saturday a run looks at all hub games' changelog entries since the last run and
  publishes **0–3 posts** (at most one per game), DE and EN, family tone.
- Beta games are treated like the rest; their posts say they are a prototype.
- Each post has, where available, an image from the repo and a YouTube link from the
  game's gallery.
- A deterministic validator stands between Claude and `master`: a post that breaks the
  rules is never pushed.
- The Sunday digest picks the new posts up unchanged.

## Non-goals

- New screenshots or videos (no GPU on GitHub runners). Fresh captures can come later
  from an agent-dev run (approach B), not now.
- Release-note images from the game repos (`- img:` lines). Follow-up.
- New `?go=` deep links in games. `play` stays the game root unless the card already
  links deeper (Rhyflitzer Zürich).
- Instagram or Reddit posting. The maintainer posts there by hand.
- Setting up Brevo. Those steps stay in `TODO.md` (maintainer); until the secrets exist
  the digest keeps doing dry runs.

## Anti-goals (failure even if it works)

- Posts that read like commit messages: `fix(…)`, file names, issue numbers, dev jargon.
- Posts about things a player cannot see: tests, CI, refactors, debug tools, editor
  internals, performance numbers.
- A post that claims something the changelog does not say.
- More than 3 posts a week, or the same feature posted twice.
- A broken image path or a "Play it" link that does not load.

## Approaches considered

- **A: GitHub Action with Claude Code (chosen).** Runs without agent-dev or a session;
  small weekly subscription cost; no fresh screenshots.
- **B: Timer on agent-dev (`claude -p`).** Could take GPU screenshots, but depends on the
  box; the autopilot timers there are off since 2026-12-16 partly for load.
- **C: Highlight flag in each changelog, script publishes, no Claude.** Cheap and
  deterministic, but nobody picks afterwards and every game repo needs a new rule.

## Design

### Run: `.github/workflows/news-auto.yml`

- `schedule`: Saturday 09:00 UTC (10:00 Zurich in winter). `workflow_dispatch` with
  `dry_run` (default true): everything runs, the result is printed, nothing is pushed.
- Kill switch: repository variable `NEWS_AUTO`; value `off` → the job exits at once.
- Permissions: `contents: write`. Concurrency group `news-auto`, no cancel.
- Steps:
  1. Checkout `master`.
  2. `python3 scripts/news_candidates.py --json --since-last-run > candidates.json`
     (reads the changelogs with `gh api`, `GH_TOKEN: ${{ github.token }}`; the game repos
     are public). Empty list → write the run date (step 6) and stop, no Claude call.
  3. Claude Code, headless, model Sonnet, prompt `scripts/news_auto_prompt.md`, with
     `candidates.json` and `gallery/gallery.json` as input. Allowed tools: read the repo,
     edit `news/posts.json` only. Claude prepends 0–3 posts and stops.
  4. `python3 scripts/validate_news.py --new-since <HEAD posts.json>` (below). Fails →
     job fails, nothing is committed (GitHub mails the maintainer about the failed run).
  5. `python3 scripts/build_news.py` regenerates the feeds; `pytest tests/test_build_news.py`.
  6. Update `news/auto-state.json` (`{"last_run": "YYYY-MM-DD"}`), commit
     `feat(news): <titles>` (or `chore(news): no highlights this week` for state only),
     push to `master`. The job summary lists the posts with links.

Running Claude: the builder chooses between `anthropics/claude-code-action` and the CLI
(`npx @anthropic-ai/claude-code -p`) with `CLAUDE_CODE_OAUTH_TOKEN`; whichever restricts
the tools to the list above. *(My call:)* no Bash tool for Claude, and the tool list is
not trusted alone: before step 4 the job checks `git status --porcelain` and fails when
anything but `news/posts.json` changed. Claude never pushes; only the job's own step 6
does.

**Run date** *(my call)*: the date in Europe/Zurich when the job starts, computed once
and passed to Claude, the validator and the state file. A manual re-run on a later day
simply uses that day.

**Schedule and dry run** *(my call)*: `schedule` runs are always live (they have no
inputs). `workflow_dispatch` defaults to dry run; a dry run calls Claude for real, prints
the drafted posts and the validator result into the job summary, and pushes nothing.
After the merge one dry run is started by hand and its result shown to the maintainer;
the schedule is live from the next Saturday unless the maintainer sets `NEWS_AUTO=off`.

**Deploy** *(my call)*: Pages builds from `master` (legacy, branch source). A push with
`GITHUB_TOKEN` may not start a Pages build, so step 6 ends with
`POST /repos/{owner}/{repo}/pages/builds` (permission `pages: write`).

### Candidates: `scripts/news_candidates.py`

Existing script, three additions:

- `--json`: machine-readable output, one object per entry:
  `{game, title, beta, repo, section, text, text_de, text_en, date}`.
- `--since-last-run`: since `news/auto-state.json` `last_run` for every game. First run
  (no state file) *(my call)*: the last 14 days, not 30, so the first batch stays small.
- **Seen entries** *(my call)*: `[Unreleased]` entries have no date and would come back
  every week. The state file keeps `seen`: a short hash (game + entry text) of every
  candidate offered to Claude; `--since-last-run` drops entries whose hash is there. The
  job writes the hashes in step 6, picked or not. Hashes older than 180 days are pruned.
- **Changelogs in subfolders**: a card may carry `data-changelog="<repo>:<path>"`, e.g.
  Rhyflitzer Zürich `data-changelog="game-rhyflitzer:poc/webgpu-zuerich/CHANGELOG.md"`.
  Without it the current rule applies (`<play repo>/CHANGELOG.md`). Adding that attribute
  to the Zürich card in `index.html` is part of this work. The root Rhyflitzer changelog
  belongs to the main `rhyflitzer` card only; the Zürich card reads only its own file, so
  the two never share candidates. "One post per game" means per hub slug. `beta` comes from
  `data-beta`. Cards whose repo has no changelog are skipped silently, as today.
- Big changelogs: cap the entries per game (e.g. 40, `Added` first) so the prompt stays
  small; Rhyflitzer's `[Unreleased]` is long.

### What Claude does: `scripts/news_auto_prompt.md`

Fixed prompt in the repo (reviewable like code). It tells Claude:

- Audience: friends and family who play the games; German first, English second.
- Pick at most 3 entries across all games, at most one per game, only things a player
  sees or does (new mode, vehicle, place, object, game, big visual change). Prefer
  `Added`. Skip anything on the anti-goal list. Zero posts is a fine result.
- Never post a feature already in `news/posts.json` (same game, same thing).
- Write each post: `id` `YYYY-MM-DD-<slug>` (run date), `date` (run date), `game` (hub
  slug), `title` and `text` in `de` and `en`, 1–3 sentences, `**bold**` allowed, no
  emoji walls, Swiss German spelling rules (ss, capitalised Du/Dir). Use only facts from
  the changelog entry; when the entry has `text_de`/`text_en`, start from those.
- Beta games: `"beta": true` on the post and say in the text that it is a prototype.
- `images`: 0–1 path that already exists in the repo, from `gallery/gallery.json` for
  that game (an image item), else the card screenshot `assets/game-<slug>.png`.
- `video`: built from a `youtube` id in that game's gallery entries as
  `https://www.youtube.com/watch?v=<id>`, only if one exists. (The news page and feeds
  already render `video`.)
- `play`: the game's play link from its hub card.

### Guard: `scripts/validate_news.py`

Pure Python, no network except the play-link check. A post is **new** when its `id` is
not in `posts.json` at `HEAD`. Fails the run when any new post:

- breaks the `posts.json` schema (required keys, both languages, id pattern, date = run
  date, id unique);
- names a `game` that has no hub card;
- is one of more than 3 new posts, or a second new post for the same game;
- has an `images` path that does not exist or is over 400 KB;
- has a `play` URL outside `*.freax.games`, `freax.games` or `rhyflitzer.ch`, or one that
  does not answer HTTP 200 (GET, redirects followed, 10 s timeout, 3 tries; still failing
  → the run fails, nothing is pushed, next Saturday tries again);
- has a `video` that is not a `youtube.com`/`youtu.be` URL;
- contains a commit-message pattern (`^(feat|fix|chore|…)(\(|:)`), an issue reference
  (`#\d+`), a backtick, or a file name with an extension in title or text;
- has a title over 70 or a text over 400 characters per language.

It also fails when Claude changed or removed an **existing** post.

### Posts and the news page

- `posts.json` gains an optional `"beta": true`. The news page and strip show the
  existing `🧪 Beta` badge next to the game name for such posts; feeds and digest add
  "(Beta)" after the game title.
- Image paths may now point anywhere in the repo (gallery, assets), not only `news/img/`.
  The 1280 px / 200 KB rule for `news/img/` stays for hand-made images.

### Removing a post

Delete the entry from `news/posts.json`, run `build_news.py`, commit (or ask Claude in a
session). The validator only checks new posts, so a deletion never blocks a run. A post
already mailed in a digest stays in that mail.

### Newsletter

No change to `news_digest.py`: Sunday 18:00 Zurich it mails the posts of the last 7
days, so Saturday's posts go out the next evening. Real sending starts when the maintainer
finishes the Brevo steps in `TODO.md`; until then dry runs.

## Constraints

- Static site from `master`; generated files committed, as today.
- No personal data in the repo; no new cookies or trackers.
- Subscription cost: one Sonnet run a week, capped by the job timeout (10 min) and a
  turn cap the builder sets.
- German texts: real umlauts, `ss`, capitalised address pronouns.

## Left to the builder

- Claude invocation details (action vs CLI, tool restriction, turn cap).
- JSON field names of `--json` beyond the ones above; test layout (pytest like
  `tests/test_news_candidates.py`).
- How the news page renders the beta badge (follow `style.css`).
