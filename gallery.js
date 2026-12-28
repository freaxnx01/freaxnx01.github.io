/* Data helpers of the hub gallery (#64): gallery/gallery.json maps a card slug to
   screenshots and videos, lightbox.js turns that into the items of the lightbox.
   Pure functions only, no DOM — the browser gets them on window.GGGallery, the
   node tests require this file like news/news-core.js. */
(function () {
  "use strict";

  var THUMB = /^assets\/game-(.+)-icon\.png$/;
  // A video file of our own: only below gallery/, so an entry never loads a foreign host.
  var FILE = /^gallery\/[a-z0-9-]+\/[a-z0-9-]+\.mp4$/;
  var YT_ID = /^[A-Za-z0-9_-]{6,20}$/;

  // "assets/game-kit-racer-icon.png" -> "kit-racer"; anything else -> null.
  function slugOf(src) {
    var match = typeof src === "string" ? THUMB.exec(src) : null;
    return match ? match[1] : null;
  }

  function text(value) {
    return typeof value === "string" ? value : "";
  }

  // One entry of gallery.json, or null when it is unusable. A video needs a
  // self-hosted poster (a YouTube thumbnail would already contact YouTube) and
  // either a short mp4 of our own (src) or a YouTube id that cannot escape the
  // embed URL.
  function item(raw) {
    if (!raw || typeof raw !== "object") return null;
    if (raw.type === "image") {
      if (!text(raw.src)) return null;
      return { type: "image", src: raw.src, caption: text(raw.caption) };
    }
    if (raw.type === "video") {
      if (!text(raw.poster)) return null;
      if (FILE.test(text(raw.src))) {
        return { type: "video", src: raw.src, poster: raw.poster, caption: text(raw.caption) };
      }
      if (typeof raw.youtube !== "string" || !YT_ID.test(raw.youtube)) return null;
      return {
        type: "video",
        youtube: raw.youtube,
        poster: raw.poster,
        caption: text(raw.caption),
      };
    }
    return null;
  }

  // Whatever gallery.json held -> {slug: [item]}, invalid entries dropped. A slug
  // without a single valid entry is left out, so a card shows no gallery at all.
  function normalize(raw) {
    var out = {};
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return out;
    Object.keys(raw).forEach(function (slug) {
      if (!Array.isArray(raw[slug])) return;
      var items = raw[slug].map(item).filter(Boolean);
      if (items.length) out[slug] = items;
    });
    return out;
  }

  // The card's own screenshot is always item 1, the gallery entries follow.
  function itemsFor(mainFull, title, gallery, slug) {
    var items = [{ type: "image", src: mainFull, caption: text(title) }];
    var entries = gallery && slug ? gallery[slug] : null;
    return Array.isArray(entries) ? items.concat(entries) : items;
  }

  function embedUrl(id) {
    return "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&rel=0";
  }

  var api = {
    slugOf: slugOf,
    normalize: normalize,
    itemsFor: itemsFor,
    embedUrl: embedUrl,
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.GGGallery = api;
})();
