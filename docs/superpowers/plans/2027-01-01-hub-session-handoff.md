# Hub session handoff, 2027-01-01

**State:** all ordered work is done and live. No implementation is in progress; what is left
waits for a decision by the maintainer.

## Done

- **Popular** is the hub's default sort (`data-popular`, hand-kept), and the search finds
  originals and keywords. Design: `docs/superpowers/specs/2027-01-01-hub-popular-sort-design.md`.
- **Filters in the address** and two "Copy link" buttons (`/?mobile=1` and so on, see `CLAUDE.md`).
- **Barrel Blast** lives at https://barrel-blast.freax.games/ and the repo is now
  `game-barrel-blast` (PR #177). The old address forwards. Decisions: the local checkout keeps
  its old folder name `game-barrel-shooter`, and the relay key stays `barrel-shooter`.
- **`/focus`** command: agent-workflow PR #1138 merged, command installed. It is the
  maintainer's guide across all projects. Featured is the hub row for visitors; its skill only
  reads the active projects from the private focus file.

## Open decisions

1. **Installed skill files that are not on agent-workflow `main`:**
   - `context-usage` (`SKILL.md`, `scripts/watch.py`): versions are on `origin/wt/9d677fe6`.
   - `processing-test-feedback` (`SKILL.md`): local-only edit; PR #1085 touches the same file
     with an older approach.

   Only the commands were installed (`setup/link-commands.sh --no-sync`), because the full
   bootstrap and `/update-commands` would overwrite these files. Proposal: bring them to `main`
   with a PR first, then run the full install.
2. **Hub "A–Z" sort** is document order, not alphabetical. Not fixed.
3. **`tests/test_news_browser.py::test_video_is_a_link_with_thumbnail_and_no_iframe`** fails:
   it counts the newsletter iframe (since #61). Older than this work, not fixed.
4. **Stack Duel** has no solo mode, although it ranks second in Popular.

More open points (not for this public repo) are in the private game-ideas repo,
`docs/2027-01-01-handoff-notes.md`.

## Next

Main project: review draft PR https://github.com/freaxnx01/game-rhyflitzer/pull/2759
(issue #2748, `schule-ready`). The pipeline salvaged it, so it may be incomplete.
