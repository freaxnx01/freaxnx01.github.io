/* News logic without DOM: shared by news.js (news page) and news-hub.js (hub root).
   Classic script — it sets window.GGNews in the browser and module.exports under
   node --test (tests/news/core.test.mjs). */
(function () {
  "use strict";

  var ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  var HUB = "https://freax.games/";
  var MAX_IMAGES = 3;
  var STRIP_POSTS = 3;
  var SEEN_KEY = "gg-news-seen";
  var LANG_KEY = "gg-news-lang";
  // How old an unseen post may be and still mark its card. The shorter window
  // applies on a first visit, when nothing is stored yet, so a reader does not
  // meet a wall of markers.
  var UNSEEN_DAYS = 30;
  var UNSEEN_DAYS_FIRST_VISIT = 14;
  var DAY_MS = 24 * 60 * 60 * 1000;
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
      badge: "NEU",
      notifyTitle: "Push aufs Handy",
      notifyText: "Mit der ntfy-App (Android, iOS): den eigenen Server eintragen, " +
        "das Topic abonnieren — dann kommt zu jedem neuen Beitrag eine Meldung. " +
        "Kein Konto nötig, Mitlesen geht ohne Anmeldung.",
      notifyServer: "Server",
      notifyTopic: "Topic",
      mailTitle: "Newsletter per E-Mail",
      mailText: "Einmal pro Woche eine kurze Mail mit den Neuigkeiten — und nur dann, " +
        "wenn es welche gab. Nach der Anmeldung kommt eine Bestätigungsmail; " +
        "abmelden kannst Du in jeder Mail mit einem Klick.",
      mailFrame: "Newsletter-Anmeldung",
      mailPrivacy: "Datenschutz",
    },
    en: {
      play: "Play it",
      video: "Watch the video",
      all: "All news →",
      empty: "No news available.",
      strip: "News",
      back: "← All games",
      intro: "What is new across the games on freax.games — short notes, no jargon.",
      badge: "NEW",
      notifyTitle: "Push to your phone",
      notifyText: "With the ntfy app (Android, iOS): add the server below, subscribe to " +
        "the topic — you then get a notification for every new post. No account needed, " +
        "reading the topic works without signing in.",
      notifyServer: "Server",
      notifyTopic: "Topic",
      mailTitle: "Newsletter by e-mail",
      mailText: "One short mail a week with what is new — and only when there was " +
        "something. You get a confirmation mail after signing up, and every mail has " +
        "an unsubscribe link. The mails are written in German.",
      mailFrame: "Newsletter sign-up",
      mailPrivacy: "Privacy",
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

  /* One post as a compact teaser for the strip on the hub root. data-news-id and
     data-news-game let news-hub.js mark the post seen when its play link is used. */
  function renderTeaser(post, lang, cards) {
    post = post || {};
    var card = (cards || {})[post.game] || null;
    var id = esc(post.id);
    return [
      '<article class="news-teaser" data-news-id="' + id + '" data-news-game="' +
        esc(post.game) + '">',
      '<p class="news-teaser__meta"><time datetime="' + esc(post.date) + '">' +
        esc(formatDate(post.date, lang)) + "</time>" +
        (card && card.title ? ' · <span class="news-teaser__game">' + esc(card.title) +
          "</span>" : "") + "</p>",
      '<h3 class="news-teaser__title"><a href="/news/#' + id + '">' +
        escapeAndBold(pick(post.title, lang)) + "</a></h3>",
      '<p class="news-teaser__text">' + escapeAndBold(pick(post.text, lang)) + "</p>",
      '<a class="news-teaser__play" href="' +
        esc(safeUrl(post.play) || (card && safeUrl(card.play)) || HUB) +
        '" target="_blank" rel="noopener">▶ ' + strings(lang).play + "</a>",
      "</article>",
    ].join("");
  }

  /* The hub cards of a document: slug from the icon file name, title from the
     heading, play link from .card__play. news.js passes a document parsed out of
     the fetched hub root, news-hub.js the live document — one set of rules. */
  function cardsFrom(root) {
    var out = {};
    if (!root || !root.querySelectorAll) return out;
    Array.prototype.forEach.call(root.querySelectorAll("article.card"), function (card) {
      var thumb = card.querySelector(".card__thumb");
      var src = (thumb && thumb.getAttribute("src")) || "";
      var match = /assets\/game-(.+)-icon\.png/.exec(src);
      if (!match || out[match[1]]) return;
      var title = card.querySelector(".card__title");
      var play = card.querySelector(".card__play");
      out[match[1]] = {
        title: title ? title.textContent.trim() : match[1],
        thumb: absUrl(src),
        play: play ? play.getAttribute("href") : "",
      };
    });
    return out;
  }

  // localStorage can throw on mere access in private mode — never break a page for it.
  function readKey(storage, key) {
    try {
      return storage ? storage.getItem(key) : null;
    } catch (e) {
      return null;
    }
  }

  function writeKey(storage, key, value) {
    try {
      if (storage) storage.setItem(key, value);
    } catch (e) {
      /* ignored */
    }
  }

  function readSeen(storage) {
    try {
      var parsed = JSON.parse(readKey(storage, SEEN_KEY));
      return Array.isArray(parsed) ? parsed.filter(function (id) {
        return typeof id === "string";
      }) : [];
    } catch (e) {
      return [];
    }
  }

  // Has this reader a seen list at all? Decides the 30- vs 14-day window.
  function hasSeenStore(storage) {
    return readKey(storage, SEEN_KEY) !== null;
  }

  function markSeen(storage, ids) {
    var known = readSeen(storage);
    var merged = known.slice();
    (ids || []).forEach(function (id) {
      if (id && merged.indexOf(id) === -1) merged.push(id);
    });
    if (merged.length === known.length && hasSeenStore(storage)) return;
    writeKey(storage, SEEN_KEY, JSON.stringify(merged));
  }

  /* The card slugs that still have an unseen post worth a NEU/NEW marker.
     today is a YYYY-MM-DD date; hub-wide posts belong to no card. */
  function unseenGames(posts, seenIds, today, hasStored) {
    var limit = hasStored ? UNSEEN_DAYS : UNSEEN_DAYS_FIRST_VISIT;
    var seen = readSeenIndex(seenIds);
    var now = Date.parse(String(today) + "T00:00:00Z");
    var games = new Set();
    (posts || []).forEach(function (post) {
      if (!post || !post.game || post.game === "hub" || seen[post.id]) return;
      var stamp = Date.parse(String(post.date) + "T00:00:00Z");
      if (isNaN(stamp) || isNaN(now)) return;
      var age = (now - stamp) / DAY_MS;
      if (age < 0 || age > limit) return;
      games.add(post.game);
    });
    return games;
  }

  function readSeenIndex(seenIds) {
    var index = {};
    (seenIds || []).forEach(function (id) {
      index[id] = true;
    });
    return index;
  }

  function todayISO(date) {
    var d = date || new Date();
    return [d.getFullYear(),
      String(d.getMonth() + 1).padStart(2, "0"),
      String(d.getDate()).padStart(2, "0")].join("-");
  }

  var api = {
    HUB: HUB,
    SEEN_KEY: SEEN_KEY,
    LANG_KEY: LANG_KEY,
    STRIP_POSTS: STRIP_POSTS,
    STRINGS: STRINGS,
    strings: strings,
    escapeAndBold: escapeAndBold,
    pickLang: pickLang,
    youtubeId: youtubeId,
    formatDate: formatDate,
    absUrl: absUrl,
    renderPost: renderPost,
    renderTeaser: renderTeaser,
    cardsFrom: cardsFrom,
    readSeen: readSeen,
    hasSeenStore: hasSeenStore,
    markSeen: markSeen,
    unseenGames: unseenGames,
    todayISO: todayISO,
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.GGNews = api;
})();
