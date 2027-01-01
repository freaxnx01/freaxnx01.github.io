# Hub: "Popular" as the default sort, search finds the originals

**Why:** the hub opened with "Newest first", so a friend who was shown it on 2026-12-31 landed
on the pottery game and stayed there. Visitors should first see games they already know.

**Goal:** well-known games and clones first; searching "Tetris" or "Pac-Man" finds our version.
**Not in scope:** the Featured row, renaming games, a solo mode for Stack Duel.

## Approaches

- **Hand-kept list (chosen by the maintainer):** exact control; a new well-known game has to be entered.
- Every card with an original title first: no upkeep, but Trip Muncher would beat Pac-Man, and
  Sudoku, Wortduell and Tschau Sepp would stay at the bottom.
- By visitor numbers: most games had 0 to 3 visitors in 14 days, too few to rank by.

## Design

- Cards carry `data-popular="1".."n"` (1 = first). The sort "Popular" is the default: ranked
  cards by number, then the rest newest first, betas last as in every order.
- Start list: Maze Muncher, Stack Duel, Space Invaders, Brickfall, WORTDUELL, Cluck & Load,
  Nibbles, Zen Sudoku, Battleship Toys, Tschau Sepp, Gem Cascade, Neon Pong.
- "Newest first" and "A–Z" stay selectable.
- The search also looks in `data-original-title` and in `data-keywords`, extra words for what
  people call the game when the original title does not say it (Nibbles: Snake, WORTDUELL: Scrabble).
- Browser tests cover default order, betas last, the other sort, and the search.
