// Injected into every page of the recording: title cards, lower-third caption, a visible
// cursor (headless Chromium draws none), and privacy masking of real mailbox data.
(() => {
  const ACCENT = "#E8562A";
  const INK = "#1F1B16";
  const PAPER = "#F7F2EA";
  const KEY = "__demo_caption";

  const css = `
    #__demo-cursor{position:fixed;z-index:2147483647;width:22px;height:22px;margin:-11px 0 0 -11px;
      border-radius:50%;background:${ACCENT}33;border:2px solid ${ACCENT};pointer-events:none;
      transition:transform .12s ease;left:-100px;top:-100px}
    #__demo-cursor.down{transform:scale(.7);background:${ACCENT}88}
    #__demo-caption{position:fixed;z-index:2147483646;left:268px;bottom:22px;pointer-events:none;
      background:${INK}EE;color:${PAPER};border-left:5px solid ${ACCENT};border-radius:10px;
      padding:10px 18px;font:500 15px/1.35 system-ui,sans-serif;max-width:900px;
      box-shadow:0 8px 30px #0004;opacity:0;transform:translateY(8px);transition:all .35s ease}
    #__demo-caption.on{opacity:1;transform:none}
    #__demo-caption b{color:${ACCENT};font-weight:700;letter-spacing:.04em;text-transform:uppercase;
      font-size:11px;display:block;margin-bottom:2px}
    #__demo-card{position:fixed;inset:0;z-index:2147483645;display:flex;flex-direction:column;
      align-items:center;justify-content:center;background:${PAPER};color:${INK};
      font-family:system-ui,sans-serif;opacity:0;transition:opacity .5s ease;pointer-events:none}
    #__demo-card.on{opacity:1}
    #__demo-card .k{color:${ACCENT};font:700 15px/1 system-ui;letter-spacing:.18em;text-transform:uppercase}
    #__demo-card h1{font:600 54px/1.1 Georgia,serif;margin:18px 0 14px;text-align:center;max-width:1100px}
    #__demo-card p{font:400 22px/1.45 system-ui;color:#5b544b;max-width:900px;text-align:center;margin:0}
    #__demo-card .bar{width:90px;height:5px;background:${ACCENT};border-radius:3px;margin-top:28px}
    .__demo-blur{filter:blur(7px)!important}
    .__demo-hide{display:none!important}
  `;

  function el(id, tag = "div") {
    let n = document.getElementById(id);
    if (!n) {
      n = document.createElement(tag);
      n.id = id;
      document.body.appendChild(n);
    }
    return n;
  }

  function renderCaption() {
    const saved = sessionStorage.getItem(KEY);
    const n = el("__demo-caption");
    if (!saved) return n.classList.remove("on");
    const { label, text } = JSON.parse(saved);
    n.innerHTML = `<b>${label}</b>${text}`;
    requestAnimationFrame(() => n.classList.add("on"));
  }

  // Real Gmail data must not appear in a demo video.
  function mask() {
    if (location.pathname.startsWith("/dashboard")) {
      for (const h of document.querySelectorAll("main h2, main h3, main p, main span")) {
        if (h.textContent.trim() === "Mailbox") h.closest("section,article,div.rounded-card,div[class*='rounded']")?.classList.add("__demo-blur");
      }
    }
    if (location.pathname === "/inbox") {
      for (const row of document.querySelectorAll("main li, main tr, main a")) {
        if (row.textContent.includes("Unresolved party")) row.classList.add("__demo-hide");
      }
    }
  }

  window.__demo = {
    caption(label, text) {
      sessionStorage.setItem(KEY, JSON.stringify({ label, text }));
      renderCaption();
    },
    clearCaption() {
      sessionStorage.removeItem(KEY);
      renderCaption();
    },
    card(kicker, title, sub) {
      const n = el("__demo-card");
      n.innerHTML = `<div class="k">${kicker}</div><h1>${title}</h1><p>${sub || ""}</p><div class="bar"></div>`;
      requestAnimationFrame(() => n.classList.add("on"));
    },
    hideCard() {
      document.getElementById("__demo-card")?.classList.remove("on");
    },
  };

  function boot() {
    const style = document.createElement("style");
    style.textContent = css;
    document.head.appendChild(style);
    const cur = el("__demo-cursor");
    addEventListener("mousemove", (e) => { cur.style.left = e.clientX + "px"; cur.style.top = e.clientY + "px"; }, true);
    addEventListener("mousedown", () => cur.classList.add("down"), true);
    addEventListener("mouseup", () => cur.classList.remove("down"), true);
    renderCaption();
    mask();
    setInterval(mask, 250);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
