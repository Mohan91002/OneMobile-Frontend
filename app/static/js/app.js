/* OneMobile storefront — minimal progressive enhancement.
   The app is fully functional without JS (Post/Redirect/Get everywhere);
   this only adds the account menu and live order-status polling. */
(function () {
  "use strict";

  // --- Dark-mode toggle ---
  var root = document.documentElement;
  var themeBtn = document.querySelector("[data-theme-toggle]");
  var mql = window.matchMedia("(prefers-color-scheme: dark)");

  function effectiveTheme() {
    var explicit = root.getAttribute("data-theme");
    if (explicit === "dark" || explicit === "light") return explicit;
    return mql.matches ? "dark" : "light";
  }
  function syncThemeIcon() {
    if (themeBtn) themeBtn.classList.toggle("is-dark", effectiveTheme() === "dark");
  }
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = effectiveTheme() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("om-theme", next); } catch (e) {}
      syncThemeIcon();
    });
  }
  // Follow OS changes while the user hasn't made an explicit choice.
  if (mql.addEventListener) mql.addEventListener("change", syncThemeIcon);
  syncThemeIcon();

  // --- Account dropdown menu ---
  document.addEventListener("click", function (e) {
    var toggle = e.target.closest("[data-menu-toggle]");
    var menu = document.querySelector(".menu");
    if (toggle && menu) {
      menu.classList.toggle("open");
      toggle.setAttribute("aria-expanded", menu.classList.contains("open"));
      e.stopPropagation();
      return;
    }
    if (menu && !e.target.closest("[data-menu-panel]")) {
      menu.classList.remove("open");
    }
  });

  // --- Auto-dismiss flash messages ---
  document.querySelectorAll(".flash").forEach(function (el) {
    setTimeout(function () {
      el.style.transition = "opacity .4s, transform .4s";
      el.style.opacity = "0";
      el.style.transform = "translateY(-6px)";
      setTimeout(function () { el.remove(); }, 400);
    }, 6000);
  });

  // --- Live order-status polling ---
  var host = document.getElementById("order-status");
  if (host && host.dataset.pollUrl) {
    var url = host.dataset.pollUrl;
    var interval = parseInt(host.dataset.pollInterval || "1500", 10);

    function isLive() {
      var card = host.querySelector("[data-live]");
      return card && card.getAttribute("data-live") === "true";
    }

    function poll() {
      if (!isLive()) return;
      fetch(url, { headers: { "HX-Request": "true" }, cache: "no-store" })
        .then(function (r) { return r.ok ? r.text() : null; })
        .then(function (html) {
          if (html) host.innerHTML = html;
          if (isLive()) {
            setTimeout(poll, interval);
          }
        })
        .catch(function () { setTimeout(poll, interval * 2); });
    }

    if (isLive()) setTimeout(poll, interval);
  }
})();
