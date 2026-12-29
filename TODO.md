# TODO

## Games Hub

- [ ] Check all games if MP P2P Co-op mode would make sense
- [ ] Onboard game-maze-muncher, game-moki-racer, game-neon-pong, game-nibbles,
      and game-zen-sudoku to the browser-game versioning convention (version.js,
      CHANGELOG.md, cliff.toml, git tag) — they don't have it yet
- [ ] News page loads video thumbnails straight from YouTube (`i.ytimg.com`, `news/news-core.js:168`), but the privacy page section "Videos (YouTube)" says the preview image is hosted here and nothing goes to YouTube before a click. Either host the thumbnails ourselves or fix the privacy text (de+en). Found 2026-12-29.

## Newsletter (Brevo, maintainer steps)

- [x] Create a free Brevo account
- [x] Authenticate the domain `freax.games` at Brevo (brevo-code TXT + 2 DKIM CNAMEs; SPF unchanged, DMARC passes via DKIM)
- [x] Mailcow alias `news@freax.games` pointing at the maintainer's mailbox
- [x] In Brevo: a German list (id 3) and a sign-up form with double opt-in; URL is in `NEWSLETTER_FORM` (2026-12-28)
- [x] Put the API key and the list id into Passbolt and set the repo secrets `BREVO_API_KEY` and `BREVO_LIST_ID` (until then `news-digest.yml` only does dry runs; first real mail on the next Sunday with posts from the last 7 days)
- [x] Read-only stats key (campaigns + contacts read) in Passbolt and as secret `BREVO_STATS_API_KEY` for `news-stats.yml` (2026-12-29)
- [ ] Store the Brevo account login in Passbolt
- [x] News autopilot: add `.github/workflows/news-auto.yml` from Task 5 of the plan in issue #76 (the pipeline token cannot push workflow files)
- [x] News autopilot: start one dry run (Actions → News autopilot → dry_run) and check the summary before the first Saturday

## Gallery

- [ ] Decide which games get a gallery next (screenshots, later videos); entries go into `gallery/gallery.json`, WebGPU shots come from a maintainer session
- [ ] First YouTube clip for Rhyflitzer Zürich: add `{"type":"video","youtube":"<id>","poster":"gallery/rhyflitzer-zuerich/<file>.webp","caption":"..."}` to `gallery/gallery.json`
