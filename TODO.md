# TODO

## Games Hub

- [ ] Check all games if MP P2P Co-op mode would make sense
- [ ] Onboard game-maze-muncher, game-moki-racer, game-neon-pong, game-nibbles,
      and game-zen-sudoku to the browser-game versioning convention (version.js,
      CHANGELOG.md, cliff.toml, git tag) — they don't have it yet

## Newsletter (Brevo, maintainer steps)

- [ ] Create a free Brevo account
- [ ] Authenticate the domain `freax.games` at Brevo (SPF/DKIM in Cloudflare; the SPF record must allow Brevo **and** Mailcow)
- [ ] Mailcow alias `news@freax.games` pointing at the maintainer's mailbox
- [ ] In Brevo: a German list and a sign-up form with double opt-in; give Claude the form URL for `NEWSLETTER_FORM` in `news/news.js`
- [ ] Put the API key and the list id into Passbolt and set the repo secrets `BREVO_API_KEY` and `BREVO_LIST_ID` (until then `news-digest.yml` only does dry runs; first real mail on the next Sunday with posts from the last 7 days)
- [ ] News autopilot: add `.github/workflows/news-auto.yml` from Task 5 of the plan in issue #76 (the pipeline token cannot push workflow files)
- [ ] News autopilot: start one dry run (Actions → News autopilot → dry_run) and check the summary before the first Saturday

## Gallery

- [ ] Decide which games get a gallery next (screenshots, later videos); entries go into `gallery/gallery.json`, WebGPU shots come from a maintainer session
- [ ] First YouTube clip for Rhyflitzer Zürich: add `{"type":"video","youtube":"<id>","poster":"gallery/rhyflitzer-zuerich/<file>.webp","caption":"..."}` to `gallery/gallery.json`
