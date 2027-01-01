(function () {
  "use strict";

  var panel = document.querySelector("[data-filters]");
  var grid = document.querySelector(".hub__grid");
  if (!panel || !grid) return;

  var cards = Array.prototype.slice.call(grid.querySelectorAll(".card"));
  var primaryBtns = Array.prototype.slice.call(panel.querySelectorAll("[data-filter]"));
  var subRow = panel.querySelector(".filter-row--sub");
  var subBtns = Array.prototype.slice.call(panel.querySelectorAll("[data-sub]"));
  var categoryBtns = Array.prototype.slice.call(panel.querySelectorAll("[data-category]"));
  var count = panel.querySelector(".hub__count");
  var searchInput = document.getElementById("game-search");
  var kidsToggle = document.getElementById("kids-toggle");
  var mobileToggle = document.getElementById("mobile-toggle");
  var retroToggle = document.getElementById("retro-toggle");
  var inspiredToggle = document.getElementById("inspired-toggle");
  var randomBtn = document.getElementById("random-game-btn");
  var featured = document.getElementById("featured");
  // Grid cards plus their Featured copies: both get the NEW/MOBILE tags.
  var taggedCards = Array.prototype.slice.call(document.querySelectorAll(".card"));

  // Current selection. primary: all | solo | mp. sub applies only when primary === "mp".
  var primary = "all";
  var sub = "all";
  var category = "all";
  var search = "";
  var kidsOnly = false;
  var mobileOnly = false;
  var retroOnly = false;
  var inspiredOnly = false;

  // Does a card's mode list satisfy the active mode filter?
  function matchesMode(modes) {
    if (primary === "all") return true;
    if (primary === "solo") return modes.indexOf("solo") !== -1;
    // primary === "mp"
    if (sub === "local") return modes.indexOf("local") !== -1;
    if (sub === "p2p") return modes.indexOf("p2p") !== -1;
    // sub === "all": any multiplayer mode
    return modes.indexOf("local") !== -1 || modes.indexOf("p2p") !== -1;
  }

  // Does a card's category satisfy the active category filter?
  function matchesCategory(cardCategory) {
    return category === "all" || cardCategory === category;
  }

  // Does a card's searchable text (own title, original title, keywords) contain
  // the active search text (case-insensitive)?
  function matchesSearch(text) {
    return search === "" || text.toLowerCase().indexOf(search) !== -1;
  }

  // Does a card satisfy the active Kids-only filter?
  function matchesKids(cardKids) {
    return !kidsOnly || cardKids === true;
  }

  // Does a card satisfy the active Mobile-only filter?
  function matchesMobile(cardMobile) {
    return !mobileOnly || cardMobile === true;
  }

  // Does a card satisfy the active Retro/Clones-only filter?
  function matchesRetro(cardRetro) {
    return !retroOnly || cardRetro === true;
  }

  // Does a card satisfy the active Inspired-by-only filter?
  function matchesInspired(cardInspired) {
    return !inspiredOnly || cardInspired === true;
  }

  // WIP games are hidden under every other primary mode and shown only
  // when "Under construction" itself is the active filter. Beta prototypes
  // show under "All" and the mode filters (always last, see sortCards) and
  // are the only cards left under "Beta & Prototypes"; a beta card is never WIP.
  function matches(modes, cardCategory, title, cardKids, cardWip, cardRetro, cardInspired, cardMobile, cardBeta) {
    var common = matchesCategory(cardCategory) && matchesSearch(title) && matchesKids(cardKids) && matchesMobile(cardMobile) && matchesRetro(cardRetro) && matchesInspired(cardInspired);
    if (primary === "beta") return cardBeta && common;
    if (primary === "wip") return cardWip && common;
    if (cardWip) return false;
    return matchesMode(modes) && common;
  }

  function apply() {
    var visible = 0;
    var visiblePlayable = 0; // visible non-beta cards: what 🎲 Random may pick
    cards.forEach(function (card) {
      var modes = (card.getAttribute("data-modes") || "").split(/\s+/);
      var cardCategory = card.getAttribute("data-category") || "";
      var titleEl = card.querySelector(".card__title");
      // One line per name, so a search never matches across two of them.
      var title = [
        titleEl ? titleEl.textContent : "",
        card.getAttribute("data-original-title") || "",
        card.getAttribute("data-keywords") || ""
      ].join("\n");
      var cardKids = card.hasAttribute("data-kids");
      var cardWip = card.hasAttribute("data-wip");
      var cardRetro = card.hasAttribute("data-retro");
      var cardInspired = card.hasAttribute("data-original-title");
      var cardMobile = card.hasAttribute("data-mobile");
      var cardBeta = card.hasAttribute("data-beta");
      var show = matches(modes, cardCategory, title, cardKids, cardWip, cardRetro, cardInspired, cardMobile, cardBeta);
      if (show) {
        visible++;
        if (!cardBeta) visiblePlayable++;
        card.classList.remove("card--hidden");
        // Re-trigger the enter animation.
        card.classList.remove("card--enter");
        void card.offsetWidth; // force reflow so the animation restarts
        card.classList.add("card--enter");
      } else {
        card.classList.add("card--hidden");
        card.classList.remove("card--enter");
      }
    });
    if (count) {
      count.textContent =
        visible === cards.length
          ? "Showing all " + cards.length + " games"
          : "Showing " + visible + " of " + cards.length + " games";
    }
    if (randomBtn) {
      randomBtn.disabled = visiblePlayable === 0;
    }
    // Featured shows only on the unfiltered view, so search results start at the top.
    if (featured && featured.querySelector(".card")) {
      featured.hidden = primary !== "all" || category !== "all" || search !== "" ||
        kidsOnly || mobileOnly || retroOnly || inspiredOnly;
    }
    syncAddress();
  }

  // --- Shareable address: every filter lives in the query string, so
  // freax.games/?mobile=1 opens the hub already filtered. ---
  var PARAMS = ["mode", "genre", "kids", "mobile", "retro", "inspired", "q", "sort"];
  var DEFAULT_SORT = "popular";
  var sort = DEFAULT_SORT;
  var sortSelect = document.getElementById("sort-select");

  // Write the current state into `params`; defaults are left out.
  function stateTo(params) {
    var state = {
      mode: primary === "mp" && sub !== "all" ? sub : primary === "all" ? "" : primary,
      genre: category === "all" ? "" : category,
      kids: kidsOnly ? "1" : "",
      mobile: mobileOnly ? "1" : "",
      retro: retroOnly ? "1" : "",
      inspired: inspiredOnly ? "1" : "",
      q: search,
      sort: sort === DEFAULT_SORT ? "" : sort
    };
    // Delete all first, so the same filters always give the same address.
    PARAMS.forEach(function (name) { params.delete(name); });
    PARAMS.forEach(function (name) { if (state[name]) params.set(name, state[name]); });
    return params.toString();
  }

  // Keep the address bar in step; parameters of others (utm_…) stay.
  function syncAddress() {
    var query = stateTo(new URLSearchParams(location.search));
    var url = location.pathname + (query ? "?" + query : "") + location.hash;
    if (url === location.pathname + location.search + location.hash) return;
    try {
      history.replaceState(history.state, "", url);
    } catch (e) { /* Safari limits how often this may be called */ }
  }

  // The link to share: only our own parameters, and a filtered one jumps to the games.
  function shareLink() {
    var query = stateTo(new URLSearchParams());
    return location.origin + location.pathname + (query ? "?" + query + "#all-games" : "");
  }

  function setPressed(buttons, activeBtn) {
    buttons.forEach(function (b) {
      var on = b === activeBtn;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  primaryBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      primary = btn.getAttribute("data-filter");
      setPressed(primaryBtns, btn);

      var isMp = primary === "mp";
      if (subRow) {
        subRow.hidden = !isMp;
        var mpBtn = panel.querySelector('[data-filter="mp"]');
        if (mpBtn) mpBtn.setAttribute("aria-expanded", isMp ? "true" : "false");
      }
      // Reset the sub-filter whenever leaving/entering Multiplayer.
      if (!isMp) {
        sub = "all";
        var allSub = panel.querySelector('[data-sub="all"]');
        if (allSub) setPressed(subBtns, allSub);
      }
      apply();
    });
  });

  subBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      sub = btn.getAttribute("data-sub");
      setPressed(subBtns, btn);
      // Choosing a connection sub-mode implies Multiplayer: keep the first
      // row in sync so the parent button reflects the active filter.
      if (primary !== "mp") {
        primary = "mp";
        var mpBtn = panel.querySelector('[data-filter="mp"]');
        setPressed(primaryBtns, mpBtn);
        if (subRow) {
          subRow.hidden = false;
          if (mpBtn) mpBtn.setAttribute("aria-expanded", "true");
        }
      }
      apply();
    });
  });

  categoryBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      category = btn.getAttribute("data-category");
      setPressed(categoryBtns, btn);
      apply();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      search = searchInput.value.trim().toLowerCase();
      apply();
    });
  }

  if (kidsToggle) {
    kidsToggle.addEventListener("click", function () {
      kidsOnly = !kidsOnly;
      kidsToggle.classList.toggle("is-active", kidsOnly);
      kidsToggle.setAttribute("aria-pressed", kidsOnly ? "true" : "false");
      apply();
    });
  }

  if (mobileToggle) {
    mobileToggle.addEventListener("click", function () {
      mobileOnly = !mobileOnly;
      mobileToggle.classList.toggle("is-active", mobileOnly);
      mobileToggle.setAttribute("aria-pressed", mobileOnly ? "true" : "false");
      apply();
    });
  }

  if (retroToggle) {
    retroToggle.addEventListener("click", function () {
      retroOnly = !retroOnly;
      retroToggle.classList.toggle("is-active", retroOnly);
      retroToggle.setAttribute("aria-pressed", retroOnly ? "true" : "false");
      apply();
    });
  }

  if (inspiredToggle) {
    inspiredToggle.addEventListener("click", function () {
      inspiredOnly = !inspiredOnly;
      inspiredToggle.classList.toggle("is-active", inspiredOnly);
      inspiredToggle.setAttribute("aria-pressed", inspiredOnly ? "true" : "false");
      apply();
    });
  }

  if (randomBtn) {
    randomBtn.addEventListener("click", function () {
      // 🎲 Random is meant to land on a game, so beta prototypes are skipped.
      var visibleCards = cards.filter(function (c) {
        return !c.classList.contains("card--hidden") && !c.hasAttribute("data-beta");
      });
      if (visibleCards.length === 0) return;
      var pick = visibleCards[Math.floor(Math.random() * visibleCards.length)];
      var playLink = pick.querySelector(".card__play");
      if (!playLink) return;
      window.open(playLink.getAttribute("href"), "_blank", "noopener");
    });
  }

  // Sort control: popular (the hand-kept data-popular ranks, then the rest newest
  // first; the default), A-Z (document order, cached once), newest-added-first.
  var originalOrder = cards.slice();

  function popularRank(card) {
    return Number(card.getAttribute("data-popular")) || Infinity;
  }

  function sortCards(mode) {
    var ordered;
    if (mode === "newest" || mode === "popular") {
      ordered = cards.slice().sort(function (a, b) {
        if (mode === "popular") {
          var ra = popularRank(a);
          var rb = popularRank(b);
          if (ra !== rb) return ra < rb ? -1 : 1;
        }
        var da = a.getAttribute("data-added") || "";
        var db = b.getAttribute("data-added") || "";
        if (da === db) return 0;
        return da < db ? 1 : -1; // descending: newest first
      });
    } else {
      ordered = originalOrder;
    }
    // Beta prototypes always come after the regular cards, in every sort order
    // (the newest card may well be a prototype). Stable within each group.
    var regular = ordered.filter(function (c) { return !c.hasAttribute("data-beta"); });
    var beta = ordered.filter(function (c) { return c.hasAttribute("data-beta"); });
    regular.concat(beta).forEach(function (card) {
      grid.appendChild(card);
    });
  }

  if (sortSelect) {
    sortSelect.addEventListener("change", function () {
      sort = sortSelect.value;
      sortCards(sort);
      apply(); // reapply hidden state + re-trigger enter animation in new order
    });
    // Browsers restore form fields from history on back/forward and reload
    // without firing "change", after DOMContentLoaded. The address holds the
    // state, so put the fields back in step with it once the page is shown.
    window.addEventListener("pageshow", function () {
      sortSelect.value = sort;
      if (searchInput && searchInput.value.trim().toLowerCase() !== search) searchInput.value = search;
    });
  }

  // Mark cards added within the last 14 days as NEW. Computed once at load;
  // does not change as filters/sort are toggled.
  var NEW_WINDOW_DAYS = 14;
  function markNewBadges() {
    var now = Date.now();
    taggedCards.forEach(function (card) {
      var added = card.getAttribute("data-added");
      if (!added) return;
      var addedTime = new Date(added + "T00:00:00Z").getTime();
      if (isNaN(addedTime)) return;
      var ageDays = (now - addedTime) / (1000 * 60 * 60 * 24);
      if (ageDays > NEW_WINDOW_DAYS) return;
      if (card.querySelector(".badge--new")) return;
      var badge = document.createElement("span");
      badge.className = "badge badge--new";
      badge.textContent = "NEW";
      card.insertBefore(badge, card.firstChild);
    });
  }
  markNewBadges();

  // Mark cards flagged data-mobile (status "mobile-ready" in
  // docs/mobile-readiness.md) with a MOBILE tag, top right on the thumbnail.
  function markMobileBadges() {
    taggedCards.forEach(function (card) {
      if (!card.hasAttribute("data-mobile")) return;
      if (card.querySelector(".badge--mobile")) return;
      var badge = document.createElement("span");
      badge.className = "badge badge--mobile";
      badge.textContent = "📱 MOBILE";
      card.insertBefore(badge, card.firstChild);
    });
  }
  markMobileBadges();

  if (searchInput) {
    document.addEventListener("keydown", function (e) {
      var tag = e.target.tagName;
      var isInput = tag === "INPUT" || tag === "TEXTAREA" || e.target.hasAttribute("contenteditable");
      if (e.key === "/") {
        if (!isInput && !e.ctrlKey && !e.metaKey && !e.altKey) {
          e.preventDefault();
          searchInput.focus();
        }
      } else if (e.key === "Escape" && searchInput === document.activeElement) {
        searchInput.value = "";
        search = "";
        searchInput.blur();
        apply();
      }
    });
  }

  // Open with the filters named in the address. Unknown values are ignored.
  function readAddress() {
    var params = new URLSearchParams(location.search);
    function press(buttons, attribute, value) {
      buttons.forEach(function (b) {
        if (value && value !== "all" && b.getAttribute(attribute) === value) b.click();
      });
    }
    press(primaryBtns, "data-filter", params.get("mode"));
    press(subBtns, "data-sub", params.get("mode"));
    press(categoryBtns, "data-category", params.get("genre"));
    [["kids", kidsToggle], ["mobile", mobileToggle], ["retro", retroToggle], ["inspired", inspiredToggle]]
      .forEach(function (pair) {
        if (params.get(pair[0]) === "1" && pair[1]) pair[1].click();
      });
    if (searchInput) {
      search = (params.get("q") || "").trim().toLowerCase();
      searchInput.value = search;
    }
    var wanted = params.get("sort");
    if (sortSelect) {
      var known = Array.prototype.some.call(sortSelect.options, function (o) { return o.value === wanted; });
      sort = known ? wanted : DEFAULT_SORT;
      sortSelect.value = sort;
    }
  }

  // Copy link buttons: an installed web app has no address bar to copy from.
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(function () { return copyOldWay(text); });
    }
    return new Promise(function (resolve) { resolve(copyOldWay(text)); });
  }

  function copyOldWay(text) {
    var field = document.createElement("textarea");
    field.value = text;
    field.style.cssText = "position:fixed;top:0;opacity:0";
    document.body.appendChild(field);
    field.select();
    var ok = document.execCommand("copy");
    field.remove();
    if (!ok) throw new Error("copy refused");
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-copy-link]"), function (btn) {
    var label = btn.textContent;
    var timer;
    btn.addEventListener("click", function () {
      function say(text) {
        btn.textContent = text;
        clearTimeout(timer);
        timer = setTimeout(function () { btn.textContent = label; }, 2000);
      }
      copyText(shareLink()).then(
        function () { say("✅ Copied"); },
        function () { say("⚠️ Not copied"); }
      );
    });
  });

  readAddress();
  sortCards(sort);
  apply();
})();
