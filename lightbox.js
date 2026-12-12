(function () {
  "use strict";

  var overlay = document.getElementById("lightbox");
  if (!overlay) return;

  var img = overlay.querySelector(".lightbox__img");
  var caption = overlay.querySelector(".lightbox__caption");
  var closeBtn = overlay.querySelector(".lightbox__close");

  // Retro-clone cards: show what the game is inspired by, if known.
  document.querySelectorAll(".card[data-original-title]").forEach(function (card) {
    var title = card.getAttribute("data-original-title");
    var url = card.getAttribute("data-original-url");
    var screenshot = card.getAttribute("data-original-screenshot");
    var body = card.querySelector(".card__body");
    if (!title || !body) return;

    var p = document.createElement("p");
    p.className = "card__inspired";

    if (url) {
      p.appendChild(document.createTextNode("Inspired by "));
      var a = document.createElement("a");
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener";
      a.textContent = title;
      p.appendChild(a);
    } else {
      p.appendChild(document.createTextNode("Inspired by " + title));
    }

    if (screenshot) {
      p.appendChild(document.createTextNode(" ("));
      var s = document.createElement("a");
      s.href = screenshot;
      s.target = "_blank";
      s.rel = "noopener";
      s.textContent = "screenshot";
      p.appendChild(s);
      p.appendChild(document.createTextNode(")"));
    }

    var badges = body.querySelector(".card__badges");
    if (badges) {
      body.insertBefore(p, badges);
    } else {
      body.appendChild(p);
    }
  });

  function open(full, title) {
    img.src = full;
    img.alt = title;
    caption.textContent = title;
    overlay.classList.add("is-open");
  }

  function close() {
    overlay.classList.remove("is-open");
    img.removeAttribute("src");
  }

  // Any element carrying data-full opens the lightbox. Delegated, so the post
  // images news.js renders after its fetch work the same as the static cards.
  function target(node) {
    return node && node.closest ? node.closest("[data-full]") : null;
  }

  document.addEventListener("click", function (e) {
    var el = target(e.target);
    if (el) open(el.getAttribute("data-full"), el.getAttribute("data-title") || "");
  });

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " ") return;
    var el = target(e.target);
    if (!el) return;
    e.preventDefault();
    open(el.getAttribute("data-full"), el.getAttribute("data-title") || "");
  });

  overlay.addEventListener("click", function (e) {
    if (e.target === overlay) close();
  });
  closeBtn.addEventListener("click", close);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && overlay.classList.contains("is-open")) close();
  });
})();
