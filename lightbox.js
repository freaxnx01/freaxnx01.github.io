(function () {
  "use strict";

  var overlay = document.getElementById("lightbox");
  if (!overlay) return;

  var img = overlay.querySelector(".lightbox__img");
  var caption = overlay.querySelector(".lightbox__caption");
  var closeBtn = overlay.querySelector(".lightbox__close");
  // The gallery parts (#64) exist on the hub only; /news/ keeps the single image.
  var stage = overlay.querySelector(".lightbox__stage");
  var strip = overlay.querySelector(".lightbox__strip");
  var counter = overlay.querySelector(".lightbox__counter");
  var prevBtn = overlay.querySelector(".lightbox__prev");
  var nextBtn = overlay.querySelector(".lightbox__next");
  var gg = window.GGGallery || null;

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

  // --- Gallery (#64) -------------------------------------------------------
  // gallery/gallery.json holds the extra screenshots and videos per card slug.
  // Fetched once; a missing, broken or empty file leaves every card as it was.
  var gallery = {};
  var items = [];
  var index = 0;

  function slugOfCard(el) {
    var card = el.closest ? el.closest(".card") : null;
    var thumb = card && card.querySelector(".card__thumb");
    return thumb && gg ? gg.slugOf(thumb.getAttribute("src")) : null;
  }

  // A video keeps playing in its iframe, so every render and close drops it.
  function clearStage() {
    if (!stage) return;
    var block = stage.querySelector(".lightbox__video");
    if (block) block.remove();
  }

  function videoBlock(item) {
    var block = document.createElement("div");
    block.className = "lightbox__video";

    // Our own mp4: the browser's player, nothing is downloaded before play.
    if (item.src) {
      var video = document.createElement("video");
      video.src = item.src;
      video.poster = item.poster;
      video.controls = true;
      video.playsInline = true;
      video.preload = "none";
      video.setAttribute("aria-label", item.caption || "Video");
      block.appendChild(video);
      // Before anything is loaded a click on the picture does nothing in Chrome, so
      // our clips get the same big button as the YouTube ones.
      var start = document.createElement("button");
      start.type = "button";
      start.className = "lightbox__play";
      start.setAttribute("aria-label", "Play video" + (item.caption ? ": " + item.caption : ""));
      start.textContent = "▶";
      start.addEventListener("click", function () { video.play(); video.focus(); });
      video.addEventListener("play", function () { start.remove(); });
      block.appendChild(start);
      return block;
    }

    var poster = document.createElement("img");
    poster.className = "lightbox__poster";
    poster.src = item.poster;
    poster.alt = item.caption;
    block.appendChild(poster);

    var play = document.createElement("button");
    play.type = "button";
    play.className = "lightbox__play";
    play.setAttribute("aria-label", "Play video" + (item.caption ? ": " + item.caption : ""));
    play.textContent = "▶";
    // Only this click contacts YouTube — nothing is requested before it.
    play.addEventListener("click", function () {
      var frame = document.createElement("iframe");
      frame.src = gg.embedUrl(item.youtube);
      frame.title = item.caption || "Video";
      frame.setAttribute("allow", "autoplay; encrypted-media; picture-in-picture; fullscreen");
      frame.setAttribute("allowfullscreen", "");
      frame.setAttribute("frameborder", "0");
      block.innerHTML = "";
      block.appendChild(frame);
    });
    block.appendChild(play);
    poster.addEventListener("click", function () { play.click(); });
    return block;
  }

  function buildStrip() {
    if (!strip) return;
    strip.innerHTML = "";
    strip.hidden = items.length < 2;
    if (items.length < 2) return;
    items.forEach(function (item, i) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "lightbox__thumb";
      btn.setAttribute("aria-label", item.caption || "Item " + (i + 1));
      var thumb = document.createElement("img");
      thumb.src = item.type === "video" ? item.poster : item.src;
      thumb.alt = "";
      btn.appendChild(thumb);
      if (item.type === "video") btn.classList.add("lightbox__thumb--video");
      btn.addEventListener("click", function () {
        show(i);
      });
      strip.appendChild(btn);
    });
  }

  function show(i) {
    if (i < 0 || i >= items.length) return;
    index = i;
    var item = items[i];
    clearStage();

    if (item.type === "video" && gg && stage) {
      img.hidden = true;
      img.removeAttribute("src");
      stage.appendChild(videoBlock(item));
    } else {
      img.hidden = false;
      img.src = item.src;
      img.alt = item.caption;
    }
    caption.textContent = item.caption;
    img.classList.toggle("lightbox__img--next", i < items.length - 1);

    var many = items.length > 1;
    if (counter) {
      counter.hidden = !many;
      counter.textContent = (i + 1) + " / " + items.length;
    }
    [prevBtn, nextBtn].forEach(function (btn) {
      if (btn) btn.hidden = !many;
    });
    if (prevBtn) prevBtn.disabled = i === 0;
    if (nextBtn) nextBtn.disabled = i === items.length - 1;
    if (strip) {
      strip.querySelectorAll(".lightbox__thumb").forEach(function (btn, n) {
        if (n === i) {
          btn.setAttribute("aria-current", "true");
        } else {
          btn.removeAttribute("aria-current");
        }
      });
      var active = strip.children[i];
      if (active && active.scrollIntoView) {
        active.scrollIntoView({ block: "nearest", inline: "nearest" });
      }
    }
  }

  function step(by) {
    if (items.length > 1) show(index + by);
  }

  // The thumbnail's own screenshot is item 1; a card's gallery entries follow.
  function open(full, title, el) {
    items = gg
      ? gg.itemsFor(full, title, gallery, el ? slugOfCard(el) : null)
      : [{ type: "image", src: full, caption: title }];
    buildStrip();
    show(0);
    overlay.classList.add("is-open");
  }

  function close() {
    overlay.classList.remove("is-open");
    clearStage();
    img.removeAttribute("src");
  }

  // 🖼 N on every card with a gallery (grid card and Featured copy alike), so a
  // visitor sees which games have more to look at. N counts the card screenshot.
  function markCards() {
    document.querySelectorAll("article.card").forEach(function (card) {
      if (card.querySelector(".card__gallery-count")) return;
      var thumb = card.querySelector(".card__thumb");
      var slug = thumb && gg ? gg.slugOf(thumb.getAttribute("src")) : null;
      var entries = slug ? gallery[slug] : null;
      if (!entries || !entries.length) return;
      var tag = document.createElement("span");
      tag.className = "card__gallery-count";
      tag.textContent = "🖼 " + (entries.length + 1);
      tag.title = (entries.length + 1) + " screenshots and videos";
      card.insertBefore(tag, thumb.nextSibling);
    });
  }

  if (gg && stage) {
    fetch("gallery/gallery.json", { cache: "no-cache" }).then(function (r) {
      return r.ok ? r.json() : {};
    }).then(function (data) {
      gallery = gg.normalize(data);
      markCards();
    }).catch(function () {
      // No gallery file, bad JSON or offline: every card opens as it did before.
    });
  }

  // A click on the picture goes one on; show() ignores the step past the end.
  img.addEventListener("click", function () { step(1); });
  if (prevBtn) prevBtn.addEventListener("click", function () { step(-1); });
  if (nextBtn) nextBtn.addEventListener("click", function () { step(1); });

  // Any element carrying data-full opens the lightbox. Delegated, so the post
  // images news.js renders after its fetch work the same as the static cards.
  function target(node) {
    return node && node.closest ? node.closest("[data-full]") : null;
  }

  document.addEventListener("click", function (e) {
    var el = target(e.target);
    if (el) open(el.getAttribute("data-full"), el.getAttribute("data-title") || "", el);
  });

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " ") return;
    var el = target(e.target);
    if (!el) return;
    e.preventDefault();
    open(el.getAttribute("data-full"), el.getAttribute("data-title") || "", el);
  });

  overlay.addEventListener("click", function (e) {
    if (e.target === overlay) close();
  });
  closeBtn.addEventListener("click", close);
  document.addEventListener("keydown", function (e) {
    if (!overlay.classList.contains("is-open")) return;
    if (e.key === "Escape") close();
    // On a focused video player the arrow keys seek.
    if (e.target && e.target.tagName === "VIDEO") return;
    if (e.key === "ArrowRight") step(1);
    if (e.key === "ArrowLeft") step(-1);
  });
})();
