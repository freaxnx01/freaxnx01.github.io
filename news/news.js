/* The /news/ page: renders news/posts.json newest first, in German or English.
   Pure logic lives in news-core.js; this file only talks to the DOM. */
(function () {
  "use strict";

  var core = window.GGNews;
  var list = document.getElementById("news-list");
  if (!core || !list) return;

  var LANG_KEY = "gg-news-lang";
  /* The Brevo double-opt-in form of the newsletter. The maintainer pastes its URL in
     here; while it is empty the sign-up box stays hidden (nothing to sign up to). */
  var NEWSLETTER_FORM = "https://93197f20.sibforms.com/v2/serve/MUIFAJIeoIrvDdY19dv_TEbStBJmHoj101QPTa8z138AZCvlU0jZpYzdQqV0kn0RhTlP-KSZWRJwFoYrPm64bO3TER3Wcjtui8z-SRaEJqRk0QcnLgzlXzLJCFf2PrTQExkxTWbSsIrpSWyPAlPDJcFAHwPkkoU1qsH7TTV0Hf5YIFkx5UqBWviBG-JrLMXxowl5lmM1rSlnDC2CNA==";
  // Header, subscribe box and the like: one data attribute per string in news-core.js.
  var TEXTS = {
    "[data-news-intro]": "intro",
    "[data-news-back]": "back",
    "[data-news-mail-title]": "mailTitle",
    "[data-news-mail-text]": "mailText",
    "[data-news-mail-privacy]": "mailPrivacy",
    "[data-news-mail-jump]": "mailJump",
  };
  var buttons = { de: document.getElementById("news-lang-de"),
                  en: document.getElementById("news-lang-en") };

  var lang = core.pickLang(navigator.language, read(LANG_KEY));
  var posts = [];
  var cards = {};
  var failed = false;

  // Private mode can make localStorage throw on mere access — never break the page.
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

  function write(key, value) {
    try {
      if (store()) store().setItem(key, value);
    } catch (e) {
      /* ignored */
    }
  }

  function parseCards(html) {
    return core.cardsFrom(html ? new DOMParser().parseFromString(html, "text/html") : null);
  }

  /* A post counts as read once at least half of it has been on screen (or it fills
     half the viewport, for a post taller than the window). That is what clears the
     NEU/NEW marker of its game on the hub. */
  function watchForSeen() {
    if (!window.IntersectionObserver) return;
    var observer = new IntersectionObserver(function (entries) {
      var ids = [];
      entries.forEach(function (entry) {
        var enough = entry.intersectionRatio >= 0.5 ||
          entry.intersectionRect.height >= window.innerHeight * 0.5;
        if (!entry.isIntersecting || !enough) return;
        ids.push(entry.target.id);
        observer.unobserve(entry.target);
      });
      if (ids.length) core.markSeen(store(), ids);
    }, { threshold: [0, 0.25, 0.5, 0.75, 1] });
    list.querySelectorAll(".news-post").forEach(function (post) {
      observer.observe(post);
    });
  }

  /* The sign-up box: hidden without a form URL, otherwise the Brevo form in an
     iframe (loaded lazily, created once, its title follows the language). */
  function newsletter(text) {
    var box = document.getElementById("news-newsletter");
    if (!box || !NEWSLETTER_FORM) return;
    box.hidden = false;
    // The box sits below every post; the header link is how visitors find it.
    document.querySelectorAll("[data-news-mail-jump], [data-news-mail-jump-sep]")
      .forEach(function (el) { el.hidden = false; });
    var slot = box.querySelector("[data-news-mail-frame]");
    if (!slot) return;
    var frame = slot.querySelector("iframe");
    if (!frame) {
      frame = document.createElement("iframe");
      frame.className = "news-newsletter__iframe";
      frame.setAttribute("loading", "lazy");
      frame.setAttribute("src", NEWSLETTER_FORM);
      slot.appendChild(frame);
    }
    frame.setAttribute("title", text.mailFrame);
  }

  function scrollToHash() {
    var id = decodeURIComponent((location.hash || "").slice(1));
    var el = id && document.getElementById(id);
    if (el) el.scrollIntoView();
  }

  function render() {
    var text = core.strings(lang);
    Object.keys(TEXTS).forEach(function (selector) {
      var el = document.querySelector(selector);
      if (el) el.textContent = text[TEXTS[selector]];
    });
    document.documentElement.setAttribute("lang", lang);
    Object.keys(buttons).forEach(function (code) {
      if (buttons[code]) {
        buttons[code].setAttribute("aria-pressed", String(code === lang));
        buttons[code].classList.toggle("is-active", code === lang);
      }
    });

    // The sign-up box does not depend on the posts loading.
    newsletter(text);

    if (failed || posts.length === 0) {
      list.innerHTML = '<p class="news-empty">' + text.empty + "</p>";
      return;
    }
    list.setAttribute("lang", lang);
    list.innerHTML = posts.map(function (post) {
      return core.renderPost(post, lang, cards);
    }).join("");
    watchForSeen();
    scrollToHash();
  }

  // Opening a game straight from its post counts as having read that post.
  list.addEventListener("click", function (e) {
    var link = e.target.closest && e.target.closest(".news-post__play");
    var post = link && link.closest(".news-post");
    if (post) core.markSeen(store(), [post.id]);
  });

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
