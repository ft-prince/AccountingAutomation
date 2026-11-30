// Injected into every page of the recording: title cards, lower-third caption, a visible
// cursor (headless Chromium draws none).
(() => {
  // renataiot.com theme (PROJECT_SPECS §9): indigo accent, navy-slate ink, soft white paper, Open Sans.
  const ACCENT = "#4632DA";
  const INK = "#3D4459";
  const PAPER = "#F5F7F9";
  const FONT = "var(--font-sans), 'Open Sans', system-ui, sans-serif";
  const KEY = "__demo_caption";

  const css = `
    #__demo-cursor{position:fixed;z-index:2147483647;width:22px;height:22px;margin:-11px 0 0 -11px;
      border-radius:50%;background:${ACCENT}26;border:2px solid ${ACCENT};pointer-events:none;
      transition:transform .12s ease;left:-100px;top:-100px}
    #__demo-cursor.down{transform:scale(.7);background:${ACCENT}66}
    #__demo-caption{position:fixed;z-index:2147483646;left:268px;bottom:24px;pointer-events:none;
      background:#16181DF2;color:#E8EAEE;border:1px solid #272B33;border-radius:12px;
      padding:12px 18px;font:400 15px/1.45 ${FONT};max-width:900px;
      box-shadow:0 10px 30px #0000004D;opacity:0;transform:translateY(8px);transition:all .35s cubic-bezier(.16,1,.3,1)}
    #__demo-caption.on{opacity:1;transform:none}
    #__demo-caption b{color:#8F8AF4;font-weight:600;font-size:13px;display:block;margin-bottom:2px}
    #__demo-card{position:fixed;inset:0;z-index:2147483645;display:flex;flex-direction:column;
      align-items:center;justify-content:center;background:${PAPER};color:${INK};
      font-family:${FONT};opacity:0;transition:opacity .5s ease;pointer-events:none}
    #__demo-card.on{opacity:1}
    #__demo-card img{height:64px;width:auto}
    #__demo-card h1{font:600 52px/1.15 ${FONT};letter-spacing:-.02em;margin:36px 0 16px;text-align:center;max-width:1100px}
    #__demo-card h1 em{font-style:normal;color:${ACCENT}}
    #__demo-card p{font:400 21px/1.5 ${FONT};color:#666A75;max-width:860px;text-align:center;margin:0}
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

  window.__demo = {
    caption(label, text) {
      sessionStorage.setItem(KEY, JSON.stringify({ label, text }));
      renderCaption();
    },
    clearCaption() {
      sessionStorage.removeItem(KEY);
      renderCaption();
    },
    // kicker kept for the call signature; the logo carries the brand instead of an eyebrow label.
    card(_kicker, title, sub) {
      const n = el("__demo-card");
      n.innerHTML = `<img src="/brand/renata-logo.png" alt="Renata IoT"><h1>${title}</h1><p>${sub || ""}</p>`;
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
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
