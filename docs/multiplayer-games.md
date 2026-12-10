# Multiplayer games

All hub games for two or more players, as of 2026-12-10. The source of truth for the
modes is `data-modes` on the cards in `index.html` (the hub's multiplayer filter reads it).
This page adds how online play connects.

**Online connect variants**

- **1× code:** the host gets a short room code (e.g. `ABC-1234`), the guest types it in,
  done. Signaling goes through our relay `wss://relay.freaxnx01.ch/` (protocol from
  game-rhyflitzer #1198, `relayclient.js`) or through the public PeerJS broker.
- **2× code:** manual WebRTC handshake without a server. The host copies a long invite
  (offer) code and sends it, the guest pastes it and sends an answer code back, the host
  pastes that. Two codes have to travel, one in each direction.

| Game | Repo | Solo | Local | Online | Online connect | Switch to relay |
|---|---|:-:|:-:|:-:|---|---|
| Barrel Blast | game-barrel-shooter | ✓ | ✓ | ✓ | 1× room code (relay), 2× as fallback | – |
| Tschau Sepp | game-tschau-sepp | ✓ | – | ✓ | 1× room code (relay), 2× as fallback | – |
| WORTDUELL | game-wortduell | ✓ | ✓ | ✓ | 1× code (PeerJS public broker) | [#10](https://github.com/freaxnx01/game-wortduell/issues/10) |
| Neon Pong | game-neon-pong | ✓ | ✓ | ✓ | 2× code | [#6](https://github.com/freaxnx01/game-neon-pong/issues/6) |
| Battleship Toys | game-battleship-toys | ✓ | ✓ | ✓ | 2× code | [#6](https://github.com/freaxnx01/game-battleship-toys/issues/6) |
| Fruit Frenzy | game-fruit-frenzy | ✓ | ✓ | ✓ | 2× code | [#7](https://github.com/freaxnx01/game-fruit-frenzy/issues/7) |
| Hüüsli-Jagd | game-huusli-jagd | ✓ | ✓ | ✓ | 2× code | [#16](https://github.com/freaxnx01/game-huusli-jagd/issues/16) |
| Kick Fury | game-kick-fury | ✓ | ✓ | ✓ | 2× code | [#7](https://github.com/freaxnx01/game-kick-fury/issues/7) |
| North & South Clone | game-n-s-clone | ✓ | ✓ | ✓ | 2× code | [#8](https://github.com/freaxnx01/game-n-s-clone/issues/8) |
| Gorillazz | game-gorillazz | – | ✓ | ✓ | 2× code | [#17](https://github.com/freaxnx01/game-gorillazz/issues/17) |
| Stack Duel | game-stack-duel | – | ✓ | ✓ | 2× code | [#10](https://github.com/freaxnx01/game-stack-duel/issues/10) |
| Tank Toys | game-tank-toys | – | ✓ | ✓ | 2× code | [#12](https://github.com/freaxnx01/game-tank-toys/issues/12) |
| Nibbles | game-nibbles | ✓ | ✓ | – | – | – |
| Esel vs. Karotte | game-esel-running | – | ✓ | – | – | – |

Totals: 14 multiplayer games, 12 of them online (3× 1-code, 9× 2-code), 2 local only.

When a game changes its modes or its online connect, update this table together with
the card's `data-modes`.
