/* News logic without DOM: shared by news.js (news page) and news-hub.js (hub root).
   Classic script — it sets window.GGNews in the browser and module.exports under
   node --test (tests/news/core.test.mjs). */
(function () {
  "use strict";

  var ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

  // Plain text with **bold** only: escape everything first, then turn the
  // surviving ** pairs into <strong>, so markup in a post stays literal text.
  function escapeAndBold(text) {
    var escaped = String(text == null ? "" : text).replace(/[&<>"']/g, function (ch) {
      return ESCAPES[ch];
    });
    return escaped.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  }

  function pickLang(navigatorLang, stored) {
    if (stored === "de" || stored === "en") return stored;
    return String(navigatorLang || "").toLowerCase().indexOf("de") === 0 ? "de" : "en";
  }

  var api = {
    escapeAndBold: escapeAndBold,
    pickLang: pickLang,
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.GGNews = api;
})();
