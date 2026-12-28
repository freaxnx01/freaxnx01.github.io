// Pure data helpers of the hub gallery (#64): slug of a card thumbnail, the
// gallery.json normalizer, the item list of a card and the nocookie embed URL.
import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const gallery = require("../../gallery.js");

test("slugOf reads the slug of a card thumbnail", () => {
  assert.equal(gallery.slugOf("assets/game-rhyflitzer-zuerich-icon.png"), "rhyflitzer-zuerich");
  assert.equal(gallery.slugOf("assets/game-kit-racer-icon.png"), "kit-racer");
});

test("slugOf returns null for anything that is not a card thumbnail", () => {
  assert.equal(gallery.slugOf("assets/dogwash-icon.png"), null);
  assert.equal(gallery.slugOf("assets/game-rhyflitzer-zuerich.png"), null);
  assert.equal(gallery.slugOf(""), null);
  assert.equal(gallery.slugOf(null), null);
  assert.equal(gallery.slugOf(undefined), null);
});

test("normalize keeps valid image and video entries", () => {
  const out = gallery.normalize({
    zuerich: [
      { type: "image", src: "gallery/zuerich/a.webp", caption: "A" },
      { type: "video", youtube: "dQw4w9WgXcQ", poster: "gallery/zuerich/p.webp", caption: "Clip" },
    ],
  });
  assert.deepEqual(out, {
    zuerich: [
      { type: "image", src: "gallery/zuerich/a.webp", caption: "A" },
      { type: "video", youtube: "dQw4w9WgXcQ", poster: "gallery/zuerich/p.webp", caption: "Clip" },
    ],
  });
});

test("normalize defaults a missing caption to an empty string", () => {
  const out = gallery.normalize({ x: [{ type: "image", src: "a.webp" }] });
  assert.equal(out.x[0].caption, "");
});

test("normalize drops an image without src", () => {
  const out = gallery.normalize({
    x: [{ type: "image" }, { type: "image", src: "", caption: "empty" },
      { type: "image", src: "ok.webp" }],
  });
  assert.equal(out.x.length, 1);
  assert.equal(out.x[0].src, "ok.webp");
});

test("normalize drops a video without a poster", () => {
  const out = gallery.normalize({ x: [{ type: "video", youtube: "dQw4w9WgXcQ" }] });
  assert.deepEqual(out, {});
});

test("normalize rejects a youtube id with characters outside [A-Za-z0-9_-]", () => {
  for (const id of ["a b", "abc/def", "<script>", "ab", "x".repeat(21), 42]) {
    const out = gallery.normalize({ x: [{ type: "video", youtube: id, poster: "p.webp" }] });
    assert.deepEqual(out, {}, `id ${String(id)} must be rejected`);
  }
});

test("normalize ignores unknown types, non-array slugs and non-object input", () => {
  assert.deepEqual(gallery.normalize({ x: [{ type: "audio", src: "a.mp3" }] }), {});
  assert.deepEqual(gallery.normalize({ x: "nope" }), {});
  assert.deepEqual(gallery.normalize({ x: [null, 7, "s"] }), {});
  assert.deepEqual(gallery.normalize([1, 2, 3]), {});
  assert.deepEqual(gallery.normalize(null), {});
  assert.deepEqual(gallery.normalize("{}"), {});
  assert.deepEqual(gallery.normalize(undefined), {});
});

test("itemsFor puts the card screenshot first, then the gallery entries", () => {
  const data = gallery.normalize({
    x: [
      { type: "image", src: "gallery/x/a.webp", caption: "A" },
      { type: "video", youtube: "dQw4w9WgXcQ", poster: "gallery/x/p.webp", caption: "Clip" },
    ],
  });
  const items = gallery.itemsFor("assets/game-x.png", "Game X", data, "x");
  assert.equal(items.length, 3);
  assert.deepEqual(items[0], { type: "image", src: "assets/game-x.png", caption: "Game X" });
  assert.equal(items[1].src, "gallery/x/a.webp");
  assert.equal(items[2].type, "video");
});

test("itemsFor returns just the card screenshot for an unknown slug", () => {
  const data = gallery.normalize({ x: [{ type: "image", src: "gallery/x/a.webp" }] });
  for (const slug of ["y", null, ""]) {
    const items = gallery.itemsFor("assets/game-y.png", "Game Y", data, slug);
    assert.deepEqual(items, [{ type: "image", src: "assets/game-y.png", caption: "Game Y" }]);
  }
  assert.deepEqual(gallery.itemsFor("a.png", "", {}, "x"),
    [{ type: "image", src: "a.png", caption: "" }]);
});

test("embedUrl builds the nocookie embed URL", () => {
  assert.equal(gallery.embedUrl("dQw4w9WgXcQ"),
    "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?autoplay=1&rel=0");
});

test("normalize keeps a self-hosted mp4 with a poster", () => {
  const entry = { type: "video", src: "gallery/x/a-b.mp4", poster: "gallery/x/p.webp", caption: "Clip" };
  assert.deepEqual(gallery.normalize({ x: [entry] }), { x: [entry] });
});

test("normalize rejects a video file outside the gallery folder or without a poster", () => {
  for (const src of ["https://example.com/a.mp4", "//example.com/a.mp4", "gallery/../a.mp4", "gallery/x/a.webm", "", 42]) {
    const out = gallery.normalize({ x: [{ type: "video", src, poster: "p.webp" }] });
    assert.deepEqual(out, {}, `src ${String(src)} must be rejected`);
  }
  assert.deepEqual(gallery.normalize({ x: [{ type: "video", src: "gallery/x/a.mp4" }] }), {});
});
