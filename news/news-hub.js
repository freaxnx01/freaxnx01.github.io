/* The hub root's news bits: the strip with the latest posts above the Featured row
   and the NEU/NEW marker on a card whose game has an unseen post. Pure logic lives
   in news-core.js. Showing the strip never marks a post seen — only a click on the
   card's or the teaser's play link does, so the marker survives an ordinary visit. */
(function () {
  "use strict";

  var core = window.GGNews;
  var strip = document.getElementById("news-strip");
  if (!core || !strip) return;

  var grid = strip.querySelector(".news-strip__grid");
  var all = strip.querySelector("[data-news-all]");
  var label = strip.querySelector("[data-news-strip-label]");
  var lang = core.pickLang(navigator.language, read(core.LANG_KEY));
  var posts = [];

  function store() {
    try {
      return window.localStorage || null;
    } catch (e) {
      return null;
    }
  }

  function read(key) {
    try {
      return store() ? store().getItem(key) : null;
    } catch (e) {
      return null;
    }
  }

  function postsOf(slug) {
    return posts.filter(function (post) {
      return post && post.game === slug;
    }).map(function (post) {
      return post.id;
    });
  }

  // Every card of the game counts as read at once: the reader is now in the game.
  function markGameSeen(slug) {
    var ids = postsOf(slug);
    if (!ids.length) return;
    core.markSeen(store(), ids);
    document.querySelectorAll('.card[data-news-game="' + slug + '"]').forEach(function (card) {
      card.removeAttribute("data-news-game");
      var badge = card.querySelector(".card__news-badge");
      if (badge) badge.remove();
    });
  }

  function renderStrip(cards) {
    if (!grid) return;
    grid.innerHTML = posts.slice(0, core.STRIP_POSTS).map(function (post) {
      return core.renderTeaser(post, lang, cards);
    }).join("");
    if (all) all.textContent = core.strings(lang).all;
    if (label) label.textContent = core.strings(lang).strip;
    strip.hidden = false;
  }

  function markBadges() {
    var unseen = core.unseenGames(posts, core.readSeen(store()), core.todayISO(),
      core.hasSeenStore(store()));
    if (!unseen.size) return;
    // Grid cards and their Featured copies both get the marker.
    document.querySelectorAll("article.card").forEach(function (card) {
      var thumb = card.querySelector(".card__thumb");
      var match = /assets\/game-(.+)-icon\.png/.exec((thumb && thumb.getAttribute("src")) || "");
      if (!match || !unseen.has(match[1]) || card.querySelector(".card__news-badge")) return;
      card.setAttribute("data-news-game", match[1]);
      var badge = document.createElement("span");
      badge.className = "badge card__news-badge";
      badge.textContent = core.strings(lang).badge;
      badge.title = core.strings(lang).strip;
      var badges = card.querySelector(".card__badges");
      if (badges) {
        badges.appendChild(badge);
      } else {
        card.appendChild(badge);
      }
    });
  }

  // One delegated listener, so it also covers the Featured copies and the teasers.
  document.addEventListener("click", function (e) {
    var link = e.target.closest && e.target.closest(".card__play, .news-teaser__play");
    if (!link) return;
    var card = link.closest("article.card");
    if (card) {
      var thumb = card.querySelector(".card__thumb");
      var match = /assets\/game-(.+)-icon\.png/.exec((thumb && thumb.getAttribute("src")) || "");
      if (match) markGameSeen(match[1]);
      return;
    }
    var teaser = link.closest(".news-teaser");
    if (teaser) markGameSeen(teaser.getAttribute("data-news-game"));
  });

  fetch("/news/posts.json", { cache: "no-cache" }).then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function (data) {
    posts = Array.isArray(data) ? data : [];
    if (!posts.length) return;
    renderStrip(core.cardsFrom(document));
    markBadges();
  }).catch(function () {
    // No posts, bad JSON or offline: the hub stays exactly as it is.
  });
})();
