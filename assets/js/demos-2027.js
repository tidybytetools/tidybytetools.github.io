/* Tidy Byte Tools 2027 Live API Playground + Desktop Spotlight — progressive, zero cookies */
(function () {
  /* 1. Desktop-only subtle bento card cursor spotlight (zero work on touch/mobile) */
  if (
    window.matchMedia &&
    window.matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)").matches
  ) {
    var cards = document.querySelectorAll(".flagship-card");
    cards.forEach(function (card) {
      var raf = 0;
      card.addEventListener("pointermove", function (e) {
        if (raf) return;
        raf = requestAnimationFrame(function () {
          raf = 0;
          var r = card.getBoundingClientRect();
          card.style.setProperty("--mx", (e.clientX - r.left).toFixed(0) + "px");
          card.style.setProperty("--my", (e.clientY - r.top).toFixed(0) + "px");
        });
      }, { passive: true });
    });
  }

  /* 2. Live API Playground */
  var root = document.getElementById("demo-studio");
  if (!root) return;
  var API = "https://api.tidybytetools.com";
  var tabs = Array.prototype.slice.call(root.querySelectorAll('[role="tab"]'));
  var panels = Array.prototype.slice.call(root.querySelectorAll('[role="tabpanel"]'));

  function activate(id) {
    tabs.forEach(function (t) {
      var on = t.getAttribute("aria-controls") === id;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
    });
    panels.forEach(function (p) {
      p.hidden = p.id !== id;
    });
  }

  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () {
      activate(t.getAttribute("aria-controls"));
    });
    t.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        var next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
        next.focus();
        activate(next.getAttribute("aria-controls"));
      }
    });
  });

  function runDemo(panel) {
    var ep = panel.getAttribute("data-endpoint");
    var out = panel.querySelector("[data-demo-out]");
    var meta = panel.querySelector("[data-demo-meta]");
    var btn = panel.querySelector("[data-demo-run]");
    var payload = {};

    if (ep === "/v1/json-repair") {
      payload = { text: panel.querySelector('[name="text"]').value };
    } else if (ep === "/v1/text-diff") {
      payload = {
        a: panel.querySelector('[name="a"]').value,
        b: panel.querySelector('[name="b"]').value
      };
    } else if (ep === "/v1/md-chunk") {
      payload = {
        text: panel.querySelector('[name="text"]').value,
        max_tokens: Number(panel.querySelector('[name="max_tokens"]').value) || 80
      };
    } else if (ep === "/v1/cron-parse") {
      payload = { expression: panel.querySelector('[name="expression"]').value.trim() };
    }

    btn.disabled = true;
    meta.textContent = "Calling api.tidybytetools.com…";
    var t0 = performance.now();

    fetch(API + ep, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(function (r) {
        return r.json().then(function (data) {
          return { status: r.status, data: data };
        });
      })
      .then(function (res) {
        var ms = Math.round(performance.now() - t0);
        var d = res.data || {};
        if (d.ok) {
          var shown = d.result;
          if (ep === "/v1/text-diff" && shown && shown.patch) {
            out.textContent = shown.patch + "\n\n// +" + shown.added + " added, -" + shown.removed + " removed, " + shown.unchanged + " unchanged";
          } else {
            out.textContent = JSON.stringify(shown, null, 2);
          }
          var q = d.quota ? " · " + d.quota.remaining + "/" + d.quota.limit + " free calls left today" : "";
          meta.textContent = "200 OK · " + ms + " ms" + q;
        } else {
          out.textContent = JSON.stringify(d, null, 2);
          meta.textContent = "HTTP " + res.status + " · " + ms + " ms";
        }
      })
      .catch(function (err) {
        out.textContent = "Request failed: " + (err && err.message ? err.message : "network error");
        meta.textContent = "Offline or blocked";
      })
      .finally(function () {
        btn.disabled = false;
      });
  }

  panels.forEach(function (panel) {
    var form = panel.querySelector("form");
    if (form) {
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        runDemo(panel);
      });
    }
    var copyBtn = panel.querySelector("[data-demo-copy]");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var out = panel.querySelector("[data-demo-out]");
        if (!out || !navigator.clipboard) return;
        navigator.clipboard.writeText(out.textContent || "").then(function () {
          var orig = copyBtn.textContent;
          copyBtn.textContent = "Copied";
          setTimeout(function () { copyBtn.textContent = orig; }, 1400);
        });
      });
    }
  });
})();
