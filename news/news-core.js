/* News logic without DOM: shared by news.js (news page) and news-hub.js (hub root).
   Classic script — it sets window.GGNews in the browser and module.exports under
   node --test (tests/news/core.test.mjs). */
(function () {
  "use strict";

  var ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  var HUB = "https://freax.games/";
  var MAX_IMAGES = 3;
  var MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December"];
  // Same three YouTube URL shapes scripts/build_news.py accepts.
  var YT_RE = new RegExp(
    "^https://(?:www\\.)?youtube\\.com/watch\\?v=([\\w-]{6,})" +
    "|^https://youtu\\.be/([\\w-]{6,})" +
    "|^https://(?:www\\.)?youtube\\.com/shorts/([\\w-]{6,})");

  var STRINGS = {
    de: {
      play: "Jetzt spielen",
      video: "Video ansehen",
      all: "Alle News →",
      empty: "Keine News verfügbar.",
      strip: "News",
      back: "← Alle Spiele",
      intro: "Was es Neues gibt in den Spielen auf freax.games — kurz und ohne Fachchinesisch.",
    },
    en: {
      play: "Play it",
      video: "Watch the video",
      all: "All news →",
      empty: "No news available.",
      strip: "News",
      back: "← All games",
      intro: "What is new across the games on freax.games — short notes, no jargon.",
    },
  };

  function esc(text) {
    return String(text == null ? "" : text).replace(/[&<>"']/g, function (ch) {
      return ESCAPES[ch];
    });
  }

  // Plain text with **bold** only: escape everything first, then turn the
  // surviving ** pairs into <strong>, so markup in a post stays literal text.
  function escapeAndBold(text) {
    return esc(text).replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  }

  function pickLang(navigatorLang, stored) {
    if (stored === "de" || stored === "en") return stored;
    return String(navigatorLang || "").toLowerCase().indexOf("de") === 0 ? "de" : "en";
  }

  function strings(lang) {
    return STRINGS[lang] || STRINGS.en;
  }

  function youtubeId(url) {
    var m = YT_RE.exec(String(url || ""));
    return m ? m[1] || m[2] || m[3] || null : null;
  }

  function formatDate(iso, lang) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ""));
    if (!m) return String(iso == null ? "" : iso);
    if (lang === "de") return m[3] + "." + m[2] + "." + m[1];
    return String(Number(m[3])) + " " + MONTHS_EN[Number(m[2]) - 1] + " " + m[1];
  }

  // Repo-relative paths (news/img/…, assets/…) become root-absolute so the same
  // HTML works on the hub root and one level down in /news/.
  function absUrl(path) {
    var s = String(path == null ? "" : path);
    if (/^https?:\/\//.test(s) || s.charAt(0) === "/") return s;
    return "/" + s.replace(/^\.?\//, "");
  }

  // Only http(s) and site-absolute links survive, so a hand-edited posts.json
  // cannot smuggle a javascript: URL into an href.
  function safeUrl(url) {
    var s = String(url == null ? "" : url);
    return /^https?:\/\//.test(s) || s.charAt(0) === "/" ? s : "";
  }

  function pick(field, lang) {
    if (!field || typeof field !== "object") return "";
    return field[lang] || field.de || field.en || "";
  }

  /* One post as the HTML of an <article class="news-post">. cards maps a hub slug
     to { title, thumb, play } (news.js parses it out of the hub root); a post whose
     game has no card renders without thumbnail and game name and falls back to the
     hub for its play link. */
  function renderPost(post, lang, cards) {
    post = post || {};
    var card = (cards || {})[post.game] || null;
    var id = esc(post.id);
    var plainTitle = pick(post.title, lang).replace(/\*\*/g, "");
    var out = ['<article class="news-post" id="' + id + '">'];

    out.push('<header class="news-post__head">');
    if (card && card.thumb) {
      out.push('<img class="news-post__icon" src="' + esc(absUrl(card.thumb)) +
        '" alt="" loading="lazy">');
    }
    out.push('<div class="news-post__headtext">');
    out.push('<p class="news-post__meta"><time datetime="' + esc(post.date) + '">' +
      esc(formatDate(post.date, lang)) + "</time>" +
      (card && card.title ? ' · <span class="news-post__game">' + esc(card.title) +
        "</span>" : "") + "</p>");
    out.push('<h2 class="news-post__title"><a href="#' + id + '">' +
      escapeAndBold(pick(post.title, lang)) + "</a></h2>");
    out.push("</div></header>");

    pick(post.text, lang).split(/\n{2,}/).forEach(function (para) {
      out.push('<p class="news-post__text">' + escapeAndBold(para) + "</p>");
    });

    var images = Array.isArray(post.images) ? post.images.slice(0, MAX_IMAGES) : [];
    if (images.length) {
      out.push('<div class="news-post__images">');
      images.forEach(function (rel) {
        var url = esc(absUrl(rel));
        out.push('<img class="news-post__img" src="' + url + '" alt="' + esc(plainTitle) +
          '" loading="lazy" data-lightbox data-full="' + url + '" data-title="' +
          esc(plainTitle) + '" tabindex="0" role="button">');
      });
      out.push("</div>");
    }

    // A link with the YouTube thumbnail, never an embedded player (no YouTube
    // cookies on the hub).
    var yt = youtubeId(post.video);
    if (yt) {
      out.push('<p class="news-post__video"><a href="' + esc(post.video) +
        '" target="_blank" rel="noopener"><img src="https://i.ytimg.com/vi/' + esc(yt) +
        '/hqdefault.jpg" alt="" width="240" height="180" loading="lazy"><span>▶ ' +
        strings(lang).video + "</span></a></p>");
    }

    out.push('<a class="news-post__play" href="' +
      esc(safeUrl(post.play) || (card && safeUrl(card.play)) || HUB) +
      '" target="_blank" rel="noopener">▶ ' + strings(lang).play + "</a>");
    out.push("</article>");
    return out.join("");
  }

  var api = {
    HUB: HUB,
    STRINGS: STRINGS,
    strings: strings,
    escapeAndBold: escapeAndBold,
    pickLang: pickLang,
    youtubeId: youtubeId,
    formatDate: formatDate,
    absUrl: absUrl,
    renderPost: renderPost,
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.GGNews = api;
})();
