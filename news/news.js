/* The /news/ page: renders news/posts.json newest first, in German or English.
   Pure logic lives in news-core.js; this file only talks to the DOM. */
(function () {
  "use strict";

  var core = window.GGNews;
  var list = document.getElementById("news-list");
  if (!core || !list) return;

  var LANG_KEY = "gg-news-lang";
  var intro = document.querySelector("[data-news-intro]");
  var back = document.querySelector("[data-news-back]");
  var buttons = { de: document.getElementById("news-lang-de"),
                  en: document.getElementById("news-lang-en") };

  var lang = core.pickLang(navigator.language, read(LANG_KEY));
  var posts = [];
  var cards = {};
  var failed = false;

  // Private mode can make localStorage throw on access — never break the page for it.
  function read(key) {
    try {
      return localStorage.getItem(key);
    } catch (e) {
      return null;
    }
  }

  function write(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (e) {
      /* ignored */
    }
  }

  /* The hub cards, from the hub root's HTML: slug out of the icon file name,
     title out of the heading, play link out of .card__play. */
  function parseCards(html) {
    var out = {};
    if (!html) return out;
    var doc = new DOMParser().parseFromString(html, "text/html");
    Array.prototype.forEach.call(doc.querySelectorAll("article.card"), function (card) {
      var thumb = card.querySelector(".card__thumb");
      var match = /assets\/game-(.+)-icon\.png/.exec((thumb && thumb.getAttribute("src")) || "");
      if (!match) return;
      var title = card.querySelector(".card__title");
      var play = card.querySelector(".card__play");
      out[match[1]] = {
        title: title ? title.textContent.trim() : match[1],
        thumb: core.absUrl(thumb.getAttribute("src")),
        play: play ? play.getAttribute("href") : "",
      };
    });
    return out;
  }

  function scrollToHash() {
    var id = decodeURIComponent((location.hash || "").slice(1));
    var el = id && document.getElementById(id);
    if (el) el.scrollIntoView();
  }

  function render() {
    var text = core.strings(lang);
    if (intro) intro.textContent = text.intro;
    if (back) back.textContent = text.back;
    Object.keys(buttons).forEach(function (code) {
      if (buttons[code]) {
        buttons[code].setAttribute("aria-pressed", String(code === lang));
        buttons[code].classList.toggle("is-active", code === lang);
      }
    });

    if (failed || posts.length === 0) {
      list.innerHTML = '<p class="news-empty">' + text.empty + "</p>";
      return;
    }
    list.setAttribute("lang", lang);
    list.innerHTML = posts.map(function (post) {
      return core.renderPost(post, lang, cards);
    }).join("");
    scrollToHash();
  }

  Object.keys(buttons).forEach(function (code) {
    if (!buttons[code]) return;
    buttons[code].addEventListener("click", function () {
      lang = code;
      write(LANG_KEY, code);
      render();
    });
  });

  window.addEventListener("hashchange", scrollToHash);

  function json(url) {
    return fetch(url, { cache: "no-cache" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  Promise.all([
    json("posts.json"),
    // The hub root is the single source for card titles, thumbnails and play links.
    fetch("/", { cache: "no-cache" }).then(function (r) {
      return r.ok ? r.text() : "";
    }).catch(function () {
      return "";
    }),
  ]).then(function (result) {
    posts = Array.isArray(result[0]) ? result[0] : [];
    cards = parseCards(result[1]);
  }).catch(function () {
    failed = true;
  }).then(render);
})();
