#!/usr/bin/env python3
"""One-time (re-runnable) screenshot capture for the Browser Games Hub.

For each live game it saves:
  assets/<repo>.png       — full viewport screenshot
  assets/<repo>-icon.png  — 400x250 (16:10) center-cropped thumbnail

Load failures are logged and skipped (the run continues); skipped games are
listed at the end so a placeholder can be dropped in by hand.

Usage:
    pip install -r scripts/requirements.txt
    playwright install chromium
    python3 scripts/capture_screenshots.py
"""
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

from hubsite import game_url

REPOS = [
    "game-toepferscheibe",
    "game-rhyflitzer",
    "game-iron-valhalla",
    "game-aerodrome-apex",
    "game-brickfall",
    "game-rockfall",
    "game-oil-fever-89",
    "game-wortduell",
    "game-gem-cascade",
    "game-tschau-sepp",
    "game-tank-toys",
    "game-barrel-shooter",
    "game-gorillazz",
    "game-esel-running",
    "game-n-s-clone",
    "game-bmx-beach-jam",
    "game-beach-buggy-racer",
    "game-space-invaders",
    "game-splashdown",
    "game-stack-duel",
    "game-fruit-frenzy",
    "game-kick-fury",
    "game-dustline",
    "game-moon-lander",
    "game-plod",
    "game-voxel-sandbox",
    "game-battleship-toys",
    "game-sky-fury",
    "game-geography-quiz",
    "game-cluck-and-load",
    "game-marquee-quiz",
    "game-nibbles",
    "game-maze-muncher",
    "game-zen-sudoku",
    "game-neon-pong",
    "game-photo-puzzler",
    "game-criss-cross",
    "game-millionenfrage",
    "game-trip-muncher",
    "game-huusli-jagd",
    "game-stylestar",
    "game-wipfelkratzer",
    "dogwash",
]
# Games hosted outside the freaxnx01/game-<name> convention (e.g. a kid's own
# repo/account) -- keyed by REPOS entry, overrides game_url(repo).
URL_OVERRIDES = {
    "dogwash": "https://julia-hase.github.io/dogwash/",
}
VIEWPORT = {"width": 1280, "height": 800}
RENDER_DELAY_MS = 2000  # let canvas games paint a real frame
# Matches .card__thumb's CSS `aspect-ratio: 16/10` (object-fit: cover). The
# viewport is itself 16:10, so cropping the icon to this ratio (instead of a
# square, as before) crops nothing beyond what the CSS box would already
# discard -- the previous square crop discarded the full image width first,
# then the CSS cropped the square again vertically, compounding into content
# (e.g. Neon Pong's side paddles) being cut that the card box had room for.
ICON_ASPECT = 16 / 10
ICON_WIDTH = 400
ICON_HEIGHT = round(ICON_WIDTH / ICON_ASPECT)

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

# Games whose card image was made by hand (e.g. from the game's own gallery).
# A full run skips them so the image is not overwritten by a fresh capture;
# naming one on the command line still captures it (its recipe stays below).
MANUAL_IMAGES = {
    "game-rhyflitzer",  # docs/gallery/plattform-auto-1920.jpg of the game repo
}

# Per-game "action recipes": drive the game out of its title/menu into live
# gameplay before the shot. Each step is a (verb, arg) tuple:
#   ("click",   fraction (x, y))   -- mouse click at viewport fraction (focus / start)
#   ("select",  css selector)      -- click a specific DOM element (menu buttons)
#   ("tap",     button text)       -- JS-click the first <button> containing the
#                                     text, polling up to 2 min until it exists
#   ("press",   key)               -- tap a key
#   ("down",    key)               -- hold a key (auto-released at the end)
#   ("up",      key)               -- release a held key
#   ("wait",    milliseconds)      -- let the frame evolve
# Keys use Playwright names ("Space", "Enter", "ArrowRight", "KeyA", ...).
# Games without a recipe are shot as-is (their title screen is fine).
CENTER = (0.5, 0.6)
ACTIONS = {
    "game-toepferscheibe": [
        # Shoot a finished, glazed and fired pot rather than the raw clay lump:
        # clay on the wheel -> hollow -> random shape -> glaze -> kiln -> take out.
        # "tap", not "select": the WebGL loop keeps Playwright's actionability
        # wait from ever settling (15s timeouts, measured). Firing takes ~1 min
        # headless; "tap" polls until the take-out button appears. The random
        # shape means each recapture shows a different pot.
        ("tap", "Ton auf die Scheibe legen"), ("wait", 2500),
        ("tap", "Für mich aushöhlen"), ("wait", 2500),
        ("tap", "Zufällige Form"), ("wait", 2500),
        ("tap", "Fertig – Glasieren"), ("wait", 2500),
        ("tap", "Seladon"), ("wait", 2500),
        ("tap", "In den Ofen"), ("wait", 2500),
        ("tap", "Stück herausnehmen"), ("wait", 4000),
    ],
    "game-rhyflitzer": [
        # The start dialog covers the town; start the race so the shot shows the
        # car on the Hochrhein roads. A coordinate click, not ("select",
        # "#startbtn"): under software GL the render loop never lets Playwright's
        # actionability check see the button as "stable" (15s timeout, measured).
        # (0.33, 0.66) is the Start button at the 1280x800 VIEWPORT.
        # Right after Start a large dark box is drawn in the WebGL canvas over the
        # upper two-thirds (game-rhyflitzer#3); it is gone once the car moves, so
        # drive forward briefly before the shot.
        ("click", (0.33, 0.66)), ("wait", 1500),
        ("down", "ArrowUp"), ("wait", 2500), ("up", "ArrowUp"), ("wait", 800),
    ],
    "game-wipfelkratzer": [
        # The intro overlay covers the whole scene, and a fresh localStorage means
        # zero floors -- so dismiss the overlay and build a few storeys, otherwise
        # the shot is an empty platform behind a text panel. The build animation is
        # ~0.7s per floor plus a camera lift, hence the 1.2s waits.
        ("select", "#btn-start"), ("wait", 1500),
        ("select", "#btn-build"), ("wait", 1200),
        ("select", "#btn-build"), ("wait", 1200),
        ("select", "#btn-build"), ("wait", 1200),
        ("select", "#btn-build"), ("wait", 1200),
        ("select", "#btn-build"), ("wait", 1800),
        # Since v0.5.0 toasts stay up until dismissed (game-wipfelkratzer#10), so
        # five builds leave five stacked messages covering the tower. "Alle
        # schliessen" appears from the second toast onwards and clears them.
        ("select", "#toast-clear-all"), ("wait", 500),
    ],
    "game-huusli-jagd": [
        # Menu defaults (Zürich, solo vs 3 CPUs) are fine; start so the shot shows
        # the isometric board instead of the menu form.
        ("select", "form button[type=submit]"), ("wait", 2500),
    ],
    "game-trip-muncher": [
        # The title screen (blue US map + full route + banner) is the best shot,
        # but it is not what the default 2s RENDER_DELAY_MS catches: the dc
        # runtime pulls React off the CDN, so hydration -- and therefore the
        # ~1.5s OKTA-80 boot teletype that runs before the title -- only starts
        # *after* networkidle fires. Verified live against
        # https://github.freaxnx01.ch/game-trip-muncher/: at 2s the shot is the
        # black boot screen mid-`]LOAD "VACATION"`; a further 3s lands on the
        # title. Don't press Space to skip the boot -- once the title is up the
        # same key starts the run and the map is gone.
        ("wait", 3000),
    ],
    "game-space-invaders": [
        ("click", CENTER), ("press", "Space"), ("wait", 500),
        ("down", "ArrowRight"),
        ("press", "Space"), ("wait", 220), ("press", "Space"), ("wait", 220),
        ("press", "Space"), ("wait", 220), ("up", "ArrowRight"),
        ("press", "Space"), ("wait", 200),
    ],
    "game-bmx-beach-jam": [
        ("click", CENTER), ("press", "Space"), ("wait", 300),
        ("down", "ArrowRight"), ("wait", 1600),
        ("press", "Space"), ("wait", 360),          # bunny hop -> airborne trick
        ("down", "ArrowLeft"), ("wait", 240),       # flip in the air
        ("up", "ArrowLeft"),
    ],
    "game-beach-buggy-racer": [
        ("click", CENTER), ("press", "Space"), ("wait", 300),
        ("down", "ArrowUp"), ("wait", 1050),        # accelerate straight; stay on track
    ],
    "game-splashdown": [
        ("select", "#pickPenguin"), ("wait", 900),  # pick a character -> start
        ("down", "ArrowUp"), ("wait", 2600),        # paddle down the river
        ("down", "ArrowRight"), ("wait", 650),
    ],
    "game-stack-duel": [
        ("click", CENTER), ("press", "Enter"), ("wait", 3500),  # start + let 3-2-1 finish
        # build up both stacks: P1 hard-drop = Space, P2 hard-drop = Enter
        ("press", "KeyA"), ("press", "Space"), ("press", "ArrowRight"), ("press", "Enter"), ("wait", 260),
        ("press", "KeyD"), ("press", "Space"), ("press", "ArrowLeft"), ("press", "Enter"), ("wait", 260),
        ("press", "Space"), ("press", "Enter"), ("wait", 260),
        ("press", "KeyD"), ("press", "Space"), ("press", "ArrowRight"), ("press", "Enter"), ("wait", 260),
        ("press", "KeyA"), ("press", "Space"), ("press", "ArrowLeft"), ("press", "Enter"), ("wait", 300),
    ],
    "game-fruit-frenzy": [
        # Drop a run of fruit near the top-centre so the board shows a real,
        # partly-merged pile (with a live score) instead of an empty box.
        # Drop cooldown is 480ms, so keep waits above that.
        ("click", (0.50, 0.30)), ("wait", 560),
        ("click", (0.50, 0.30)), ("wait", 640),   # same spot -> a merge
        ("click", (0.42, 0.30)), ("wait", 560),
        ("click", (0.58, 0.30)), ("wait", 560),
        ("click", (0.46, 0.30)), ("wait", 560),
        ("click", (0.54, 0.30)), ("wait", 560),
        ("click", (0.50, 0.30)), ("wait", 560),
        ("click", (0.45, 0.30)), ("wait", 900),    # let everything settle
    ],
    "game-kick-fury": [
        # Title screen -> [1] starts a 1P vs CPU fight; close in and strike so
        # the shot catches a live exchange (leg mid-kick) rather than the menu.
        ("click", CENTER), ("press", "Digit1"), ("wait", 1800),  # start + round intro
        ("down", "KeyD"), ("wait", 500), ("up", "KeyD"),          # close the distance
        ("press", "KeyF"), ("wait", 220),                        # punch
        ("press", "KeyG"), ("wait", 220),                        # kick
        ("down", "KeyD"), ("wait", 180), ("up", "KeyD"),
        ("press", "KeyG"), ("wait", 160),                        # kick — leg extended
    ],
    "game-dustline": [
        # Enter launches; guns auto-fire. The chopper is screen-locked near
        # its spawn point and ArrowUp drives it toward the top HUD, so don't
        # hold it — stay put (or nudge sideways only) to keep WOLF-1 centered
        # and clear of the wave banner. The green enemy-unit sprites only
        # scroll into frame gradually; at the previous ~5.8s total wait only
        # one was ever in frame (often clipped at the edge). Verified live
        # against https://github.freaxnx01.ch/game-dustline/: at ~10s
        # post-launch two full enemy units are on screen at once alongside
        # WOLF-1, tracers, and an explosion flash, without yet losing the
        # chopper to enemy fire.
        ("click", CENTER), ("press", "Enter"), ("wait", 9700),   # launch + let 2 targets scroll in
        ("down", "ArrowLeft"), ("wait", 150), ("up", "ArrowLeft"),  # slight bank, stays centered
        ("wait", 150),
    ],
    "game-moon-lander": [
        # Any key starts; catch the lander mid-descent, clear of both side HUD
        # panels and drifted toward the horizontal center, with the live
        # telemetry readable. The lander spawns top-left and drifts right at
        # a fixed initial H/S no single RCS tap changes -- so getting it away
        # from the FUEL panel (which it starts almost on top of) just takes
        # waiting out that drift, capped before V/S gets fast enough to risk
        # hitting terrain. Verified live against
        # https://github.freaxnx01.ch/game-moon-lander/: at ~7s post-launch
        # the lander is clear of both panels, well into the left-of-center
        # open sky, and still ~130m AGL (safely above the ridge line).
        ("click", CENTER), ("press", "Space"), ("wait", 800),    # focus + start
        ("down", "ArrowUp"), ("wait", 300), ("up", "ArrowUp"),   # main-engine burn
        ("wait", 6000),
    ],
    "game-plod": [
        # Lemmings-style: dismiss the start modal via its PLAY button, then let
        # the plodders spawn from the hatch and march the destructible terrain.
        ("click", (0.50, 0.665)), ("wait", 4200),  # PLAY -> plodders march out
    ],
    "game-battleship-toys": [
        # Menu -> "Play the computer" (#b-ai) starts a match immediately. Sail the
        # Red ship (WASD) toward the action and fire so the shot catches the
        # isometric sea, both fleets and a cannon splash, not the title card.
        ("select", "#b-ai"), ("wait", 1600),        # start vs computer
        ("down", "KeyD"), ("wait", 650), ("up", "KeyD"),   # sail east
        ("press", "Space"), ("wait", 220),          # cannon
        ("down", "KeyS"), ("wait", 380), ("up", "KeyS"),
        ("press", "KeyE"), ("wait", 220),           # torpedo
        ("press", "Space"), ("wait", 320),          # another salvo
    ],
    "game-voxel-sandbox": [
        # "CLICK TO PLAY" drops into a first-person pointer-lock world. It starts
        # facing the sky, so pitch the camera down (~35 deg) with a slight yaw to
        # frame the terrain/trees, then step forward for depth.
        ("click", (0.50, 0.69)), ("wait", 1200),   # enter the world
        ("look", (16, 44)), ("wait", 45), ("look", (16, 44)), ("wait", 45),
        ("look", (16, 44)), ("wait", 45), ("look", (16, 44)), ("wait", 45),
        ("look", (16, 44)), ("wait", 45), ("look", (16, 44)), ("wait", 45),
        ("look", (16, 44)), ("wait", 60),
        ("down", "KeyW"), ("wait", 500), ("up", "KeyW"),
        ("wait", 500),
    ],
    "game-sky-fury": [
        # First Enter: menu -> playing (parked on deck, "rearming"). It needs
        # ~2.6s on deck before a second Enter is accepted to start the
        # takeoff roll; that finishes airborne in well under a second.
        ("click", CENTER), ("press", "Enter"), ("wait", 2900),
        ("press", "Enter"), ("wait", 900),
        ("down", "ArrowUp"), ("wait", 260), ("up", "ArrowUp"),  # nose up off the deck
        ("down", "ArrowRight"), ("wait", 400), ("up", "ArrowRight"),
        ("press", "Space"), ("wait", 200), ("press", "Space"), ("wait", 200),
    ],
    "game-cluck-and-load": [
        # Click on the menu starts a round. Just wait -- clicking again fires
        # the shotgun (crosshair follows the mouse), which scares off/removes
        # the very birds we want in frame. Letting the round run ~5.4s without
        # firing lets 3 birds accumulate on screen instead of 1 (verified live
        # against https://github.freaxnx01.ch/game-cluck-and-load/).
        ("click", CENTER), ("wait", 5400),
    ],
    # game-nibbles intentionally has no recipe: the play field is huge
    # relative to the snake, so even a successfully-grown snake reads as a
    # near-empty blue rectangle (tried a closed-loop pixel-chase to force
    # growth -- still looked like an empty menu, and crash-recovery could
    # reset it to smaller than the start). The title screen (big "NIBBLES"
    # logo, rules, high score) is a strictly better hub thumbnail and is
    # shot as-is like any other title-screen-is-fine game.
    "game-maze-muncher": [
        # Attract screen -> Space starts, ~1.8s ready countdown, then play.
        # Steer the muncher through the maze so pellets, a ghost and the
        # HUD are all visible in frame.
        ("click", CENTER), ("press", "Space"), ("wait", 2200),  # start + ready
        ("down", "ArrowRight"), ("wait", 900), ("up", "ArrowRight"),
        ("down", "ArrowDown"), ("wait", 500), ("up", "ArrowDown"),
        ("wait", 300),
    ],
    "game-zen-sudoku": [
        # No title screen — it opens straight into a live puzzle, so just
        # select a couple of cells and place digits for a shot that shows
        # off the peer/selection highlighting, not just a static grid.
        ("click", (0.30, 0.40)), ("wait", 150),
        ("press", "7"), ("wait", 150),
        ("click", (0.36, 0.52)), ("wait", 150),
        ("press", "3"), ("wait", 150),
        ("click", (0.42, 0.46)), ("wait", 300),
    ],
    "game-neon-pong": [
        # Menu -> LOCAL 2P starts an immediate match. Nudge both paddles so
        # the shot catches a live rally (ball + both paddles in frame) and
        # not the serve-start moment.
        ("click", (0.50, 0.33)), ("wait", 1300),
        ("down", "KeyW"), ("wait", 350), ("up", "KeyW"),
        ("down", "ArrowUp"), ("wait", 350), ("up", "ArrowUp"),
        ("wait", 300),
    ],
    "game-photo-puzzler": [
        # No title screen -- opens straight into a live board with the photo
        # tiles as CSS background-images. Those can still be mid-decode at
        # the default 2s RENDER_DELAY_MS, producing a blank/grey-tile shot;
        # a longer settle wait avoids that race.
        ("wait", 2000),
    ],
    "game-wortduell": [
        # "Gegen den Computer" (vs Computer, Mittel difficulty preselected)
        # -> Spiel starten drops straight into a live board: the crossword
        # grid, both racks/scores, and the compact WORTDUELL tile-logo in
        # the header (the menu's big tile banner isn't shown once in-game,
        # so this is the only in-game shot that still carries the logo).
        ("click", CENTER), ("wait", 800),
        ("select", "text=Spiel starten"), ("wait", 2000),
    ],
}


TAP_JS = """text => {
    const button = [...document.querySelectorAll("button")]
        .find(b => b.textContent.includes(text));
    if (!button) return false;
    button.click();
    return true;
}"""


def tap_button(page, text: str) -> None:
    """Click a button by its text from JS, bypassing Playwright's actionability wait."""
    for _ in range(240):
        if page.evaluate(TAP_JS, text):
            return
        page.wait_for_timeout(500)
    raise TimeoutError(f"no button with text {text!r} after 2 min")


def run_actions(page, steps) -> None:
    """Execute an action recipe, tracking held keys so they're always released."""
    held = []
    try:
        for verb, arg in steps:
            if verb == "wait":
                page.wait_for_timeout(arg)
            elif verb == "click":
                page.mouse.click(int(VIEWPORT["width"] * arg[0]),
                                 int(VIEWPORT["height"] * arg[1]))
            elif verb == "select":
                # 15s, not 5s: Playwright's actionability check runs on the page's
                # rAF loop, so a heavy WebGL game under software rendering (headless
                # has no GPU) can take >5s just to scroll the element into view --
                # game-wipfelkratzer measured 7.2s for a plainly visible button.
                page.click(arg, timeout=15000)
            elif verb == "tap":
                tap_button(page, arg)
            elif verb == "press":
                page.keyboard.press(arg)
            elif verb == "down":
                page.keyboard.down(arg)
                held.append(arg)
            elif verb == "up":
                page.keyboard.up(arg)
                if arg in held:
                    held.remove(arg)
            elif verb == "look":
                # Pointer-lock mouse-look: dispatch a synthetic mousemove so
                # first-person games (which read movementX/Y) pan/pitch the camera.
                page.evaluate(
                    "([dx, dy]) => document.dispatchEvent("
                    "new MouseEvent('mousemove', {movementX: dx, movementY: dy, bubbles: true}))",
                    [arg[0], arg[1]],
                )
    finally:
        for key in held:
            page.keyboard.up(key)


def make_icon(full_png: Path, icon_png: Path) -> None:
    """Center-crop the full screenshot to the card's 16:10 aspect, then resize."""
    with Image.open(full_png) as img:
        img = img.convert("RGB")
        w, h = img.size
        target_h = w / ICON_ASPECT
        if target_h <= h:
            new_w, new_h = w, target_h
        else:
            new_w, new_h = h * ICON_ASPECT, h
        left = (w - new_w) / 2
        top = (h - new_h) / 2
        cropped = img.crop((int(left), int(top), int(left + new_w), int(top + new_h)))
        cropped = cropped.resize((ICON_WIDTH, ICON_HEIGHT), Image.LANCZOS)
        cropped.save(icon_png, "PNG")


def repos_to_capture(args: list[str]) -> list[str]:
    """The named repos, or every repo in REPOS without a hand-made image."""
    return list(args) or [r for r in REPOS if r not in MANUAL_IMAGES]


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    skipped = []
    repos = repos_to_capture(sys.argv[1:])
    kept = [r for r in REPOS if r in MANUAL_IMAGES and r not in repos]
    if kept:
        print("Keeping hand-made images (name a repo to capture it anyway): " + ", ".join(kept))

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for repo in repos:
            url = URL_OVERRIDES.get(repo, game_url(repo))
            full_png = ASSETS_DIR / f"{repo}.png"
            icon_png = ASSETS_DIR / f"{repo}-icon.png"
            print(f"→ {repo}: {url}")
            try:
                page = browser.new_page(viewport=VIEWPORT)
                page.goto(url, wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(RENDER_DELAY_MS)
                if repo in ACTIONS:
                    run_actions(page, ACTIONS[repo])
                page.screenshot(path=str(full_png), timeout=60000)  # heavy WebGL renders ~2 fps headless
                page.close()
                make_icon(full_png, icon_png)
                print(f"  ✓ saved {full_png.name} + {icon_png.name}")
            except Exception as exc:  # noqa: BLE001 — log and continue
                print(f"  ✗ FAILED ({exc}); skipping", file=sys.stderr)
                skipped.append(repo)
        browser.close()

    if skipped:
        print("\nSKIPPED (drop in a placeholder by hand):")
        for repo in skipped:
            print(f"  - {repo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
