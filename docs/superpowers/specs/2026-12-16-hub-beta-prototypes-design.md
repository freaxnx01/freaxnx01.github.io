# Hub: beta badge and filter for prototypes (#62)

## Intent

Playable prototypes should be findable on freax.games without being mistaken for
finished games. The first one is the Rhyflitzer Zürich WebGPU PoC
(`https://rhyflitzer.ch/poc/webgpu-zuerich/`): drive and fly through Zürich from
Altstetten to the Zoo, built from the Rhyflitzer map data.

## Decisions (maintainer, 2026-12-15 and 2026-12-16)

- **One card per playable prototype.** Pure tech demos (`poc/webgpu`,
  `poc/webgpu-sisseln`) get no card.
- **Card:** title "Rhyflitzer Zürich (Beta)", badge `🧪 Beta`, plus one line on what is
  missing: "WebGPU · Chrome/Edge recommended · no missions yet".
- **Own filter** `🧪 Beta & Prototypes`, next to `🚧 Under construction`. Not merged
  with it: under construction means "a game being built"; a prototype is an
  experiment that may also go away.
- **Visible under "All", always last.** In both sort orders (A–Z and newest first),
  beta cards come after every regular card. Under the other mode filters a beta card
  shows when its modes match, still last.
- **Featured: yes** (maintainer, 2026-12-16), as the fourth pick
  (`data-featured="4"`) after Rhyflitzer, Barrel Blast and Tschau Sepp.
- **Hint on the Rhyflitzer card:** a link line "🧪 New: Zürich prototype →" to the PoC.
- **Screenshot:** taken in the maintainer session with the GPU browser (WebGPU) and
  committed with this spec: `assets/game-rhyflitzer-zuerich.png` (1280×800, Limmatquai)
  and `assets/game-rhyflitzer-zuerich-icon.png` (400×250). The pipeline cannot render
  WebGPU, so it uses these files as they are.

## My calls (not discussed, correct me)

- Hub UI text is English, like every other filter and badge, so the filter is
  "Beta & Prototypes" and the hint "New: Zürich prototype".
- The 🎲 Random button never picks a beta card: it is meant to land on a game.
- Beta cards count in "Showing N games".
- The thumbnail name `game-rhyflitzer-zuerich-icon.png` makes
  `make_short_links.py` generate `freax.games/rhyflitzer-zuerich/`, forwarding to
  the PoC. Wanted: a short link to share.
- Card attributes: `data-beta="true" data-modes="solo" data-category="racing"
  data-added="2026-12-16"`. No `data-kids` (the PoC is not tuned for kids), no
  `data-mobile` (desktop keyboard only).

## Non-goals

- No beta handling in the game repos, no new page, no change to the testhub.
- No screenshot automation for prototypes in `capture_screenshots.py`.

## Approaches

1. **Reuse `data-wip`** — rejected by the maintainer: WIP cards are hidden under "All",
   and the meaning differs.
2. **Separate "Prototypes" section below the grid** — rejected: it would sit outside the
   filters, search and sort, and need its own layout.
3. **A flag on a normal card plus a filter (chosen)** — smallest change, works with
   search, sort, Featured and the short links unchanged.
