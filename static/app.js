/* Small, optional helpers. The page is complete without this file:
   the reveal is CSS-only, so nothing here is needed to read a result. */
(function () {
  "use strict";

  var root = document.documentElement;
  var skip = document.querySelector("[data-skip]");

  function revealNow() {
    root.classList.add("reveal-skip");
    if (skip) {
      skip.hidden = true;
    }
  }

  if (skip) {
    skip.addEventListener("click", revealNow);
    window.setTimeout(function () {
      if (!skip.hidden) {
        revealNow();
      }
    }, 1700);
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !skip.hidden) {
        revealNow();
      }
    });
  }

  /* Section nav: mark the section the reader is in. */
  var links = Array.prototype.slice.call(
    document.querySelectorAll(".rail-nav a[href^='#']")
  );

  var sections = links
    .map(function (link) {
      var id = link.getAttribute("href");
      return { link: link, node: id && id.length > 1 ? document.querySelector(id) : null };
    })
    .filter(function (item) {
      return item.node;
    });

  function mark(active) {
    links.forEach(function (link) {
      if (link === active) {
        link.setAttribute("aria-current", "true");
      } else {
        link.removeAttribute("aria-current");
      }
    });
  }

  links.forEach(function (link) {
    link.addEventListener("click", function () {
      mark(link);
    });
  });

  if (!sections.length) {
    return;
  }

  var queued = false;

  function update() {
    queued = false;
    var line = window.scrollY + window.innerHeight * 0.32;
    var current = sections[0];
    sections.forEach(function (item) {
      var top = item.node.getBoundingClientRect().top + window.scrollY;
      if (top <= line) {
        current = item;
      }
    });
    mark(current.link);
  }

  function onScroll() {
    if (!queued) {
      queued = true;
      window.requestAnimationFrame(update);
    }
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  update();
})();
