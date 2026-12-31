// Shared site chrome for coddy.dev: the mobile nav drawer, in-page anchor
// scrolling that clears the sticky header, and the release pill that reads the
// latest tag from the GitHub API. Loaded by every page so the header behaves
// the same on the landing page and on /compare/.
(function () {
  var isRussian = document.documentElement.lang === "ru";
  var openMenuLabel = isRussian ? "Открыть меню" : "Open menu";
  var closeMenuLabel = isRussian ? "Закрыть меню" : "Close menu";
  var burger = document.querySelector(".nav-burger");
  var drawer = document.getElementById("site-nav");
  var scrim = document.getElementById("nav-scrim");
  function isMobileNav() {
    return window.matchMedia("(max-width: 720px)").matches;
  }

  function scrollHeaderOffset() {
    if (!isMobileNav()) return 0;
    var header = document.querySelector(".site-header");
    return header ? Math.ceil(header.getBoundingClientRect().height) + 8 : 56;
  }

  function sectionScrollTop(hash) {
    var id = (hash || "").replace(/^#/, "");
    if (!id) return null;
    var target = document.getElementById(id);
    if (!target) return null;
    var margin = target.closest(".journey") ? parseFloat(getComputedStyle(target).scrollMarginTop) : 0;
    var offset = scrollHeaderOffset() + margin;
    return Math.max(0, target.getBoundingClientRect().top + readScrollY() - offset);
  }

  function navScrollBehavior() {
    return isMobileNav() || window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
  }

  function scrollToSection(hash, behavior) {
    var top = sectionScrollTop(hash);
    if (top == null) return;
    window.scrollTo({ top: top, left: 0, behavior: behavior || navScrollBehavior() });
  }

  var navScrollLockY = 0;

  function readScrollY() {
    return window.scrollY || window.pageYOffset || 0;
  }

  function syncSiteHeaderOffset() {
    var header = document.querySelector(".site-header");
    if (!header) return;
    if (!isMobileNav()) {
      document.documentElement.style.removeProperty("--site-header-offset");
      return;
    }
    document.documentElement.style.setProperty(
      "--site-header-offset",
      Math.ceil(header.getBoundingClientRect().height) + "px"
    );
  }

  function captureNavScrollY() {
    if (!isMobileNav()) return;
    navScrollLockY = readScrollY();
  }

  function lockPageScroll(lock) {
    if (!isMobileNav()) return;
    var root = document.documentElement;
    if (lock) {
      navScrollLockY = readScrollY();
      root.classList.add("nav-scroll-lock");
    } else {
      root.classList.remove("nav-scroll-lock");
    }
  }

  function unlockPageScroll(scrollTop, behavior) {
    if (!isMobileNav()) return;
    var root = document.documentElement;
    root.classList.remove("nav-scroll-lock");
    document.body.classList.remove("nav-open");
    window.scrollTo({ top: scrollTop, left: 0, behavior: behavior || "auto" });
  }

  function setNavOpen(open, scrollTarget) {
    if (!burger || !drawer || !scrim) return;
    if (!isMobileNav()) {
      drawer.classList.remove("is-open");
      scrim.classList.remove("is-open");
      scrim.hidden = true;
      document.body.classList.remove("nav-open");
      document.documentElement.classList.remove("nav-scroll-lock");
      burger.setAttribute("aria-expanded", "false");
      burger.setAttribute("aria-label", openMenuLabel);
      drawer.setAttribute("aria-hidden", "false");
      return;
    }
    burger.setAttribute("aria-expanded", open ? "true" : "false");
    burger.setAttribute("aria-label", open ? closeMenuLabel : openMenuLabel);
    if (open) {
      captureNavScrollY();
      lockPageScroll(true);
      document.body.classList.add("nav-open");
    } else {
      var hadLock = document.documentElement.classList.contains("nav-scroll-lock");
      document.body.classList.remove("nav-open");
      drawer.classList.remove("is-open");
      drawer.setAttribute("aria-hidden", "true");
      scrim.classList.remove("is-open");
      scrim.hidden = true;
      if (hadLock) {
        var unlockY = typeof scrollTarget === "number" ? scrollTarget : navScrollLockY;
        unlockPageScroll(unlockY, typeof scrollTarget === "number" ? navScrollBehavior() : "auto");
      } else if (typeof scrollTarget === "number") {
        window.scrollTo({ top: scrollTarget, left: 0, behavior: navScrollBehavior() });
      }
      requestAnimationFrame(syncSiteHeaderOffset);
      return;
    }
    drawer.classList.toggle("is-open", open);
    drawer.setAttribute("aria-hidden", open ? "false" : "true");
    scrim.classList.toggle("is-open", open);
    scrim.hidden = !open;
    requestAnimationFrame(syncSiteHeaderOffset);
  }

  syncSiteHeaderOffset();
  window.addEventListener("resize", syncSiteHeaderOffset);

  if (burger && drawer && scrim) {
    setNavOpen(false);
    burger.addEventListener("pointerdown", captureNavScrollY, { passive: true });
    burger.addEventListener("touchstart", captureNavScrollY, { passive: true });
    burger.addEventListener("mousedown", function (e) {
      if (!isMobileNav()) return;
      e.preventDefault();
    });
    burger.addEventListener("click", function () {
      setNavOpen(!drawer.classList.contains("is-open"));
    });
    scrim.addEventListener("click", function () {
      setNavOpen(false);
    });
    drawer.querySelectorAll(".nav-drawer-link, .nav-release").forEach(function (link) {
      link.addEventListener("click", function (e) {
        var href = link.getAttribute("href") || "";
        if (href.charAt(0) === "#" && href.length > 1) {
          e.preventDefault();
          if (history.pushState) {
            history.pushState(null, "", href);
            syncLanguageLinks();
          } else {
            location.hash = href;
          }
          if (isMobileNav()) {
            setNavOpen(false, sectionScrollTop(href));
          } else {
            setNavOpen(false);
            scrollToSection(href, navScrollBehavior());
          }
          return;
        }
        setNavOpen(false);
      });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && drawer.classList.contains("is-open")) {
        setNavOpen(false);
      }
    });
    window.addEventListener("resize", function () {
      setNavOpen(false);
      syncSiteHeaderOffset();
    });
  }

  if (location.hash) {
    window.requestAnimationFrame(function () {
      scrollToSection(location.hash, "auto");
    });
  }

  window.addEventListener("hashchange", function () {
    scrollToSection(location.hash, navScrollBehavior());
  });

  // Each translated page keeps the same section IDs. Preserve the section
  // while switching language, without making the links depend on JavaScript.
  function syncLanguageLinks() {
    Array.prototype.slice.call(document.querySelectorAll(".lang-switch a")).forEach(function (link) {
      var base = link.getAttribute("data-base-href") || link.getAttribute("href");
      link.setAttribute("data-base-href", base);
      link.setAttribute("href", base + (location.hash || ""));
    });
  }
  syncLanguageLinks();
  window.addEventListener("hashchange", syncLanguageLinks);

  var releaseVersion = document.getElementById("release-pill-version");
  if (releaseVersion && window.fetch) {
    fetch("https://api.github.com/repos/coddy-project/coddy-agent/releases/latest", {
      headers: { Accept: "application/vnd.github+json" }
    })
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (data) {
        var tag = data && data.tag_name ? String(data.tag_name).replace(/^v/, "") : "";
        if (!/^\d+\.\d+\.\d+/.test(tag)) return;
        releaseVersion.textContent = "v" + tag;
        // The package install commands name an asset file, so they carry the
        // version too. Fill them from the same answer instead of pinning a
        // number in the markup that goes stale on the next release.
        Array.prototype.slice.call(document.querySelectorAll(".pkg-version")).forEach(function (el) {
          el.textContent = tag;
        });
      })
      .catch(function () {});
  }
})();

// One New Year at the spaceport, through January 10 in the visitor's time zone.
(function () {
  var now = Date.now();
  var end = new Date(2027, 0, 11).getTime();
  if (now < new Date(2026, 11, 31).getTime() || now >= end) return;

  var sky = document.querySelector(".launch, .atlas");
  if (!sky) return;
  var snow = document.createElement("div");
  snow.className = "new-year-snow";
  snow.setAttribute("aria-hidden", "true");
  var style = document.createElement("link");
  style.rel = "stylesheet";
  style.href = "/assets/new-year/scene.css";
  style.onload = function () {
    if (style.isConnected) sky.prepend(snow);
  };
  document.head.appendChild(style);

  // Timers can be suspended while the tab is hidden or in the back-forward cache.
  function expire() {
    if (Date.now() < end) return;
    snow.remove();
    style.remove();
    window.clearTimeout(timer);
    window.removeEventListener("pageshow", expire);
    document.removeEventListener("visibilitychange", expire);
  }
  var timer = window.setTimeout(expire, end - now);
  window.addEventListener("pageshow", expire);
  document.addEventListener("visibilitychange", expire);
})();
