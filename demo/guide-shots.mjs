// Captures the screenshots the /guide page shows, into frontend/public/guide/<name>.jpg.
//   node guide-shots.mjs              all shots
//   ONLY=ledgers,practice node guide-shots.mjs
// Needs the stack on BASE with demo data (generate_demo_data). Light theme, 1440×900.
// Shot names must match the `screens` entries in frontend/lib/guide.ts (a test checks the files exist).
import { mkdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { chromium } from "playwright";

const BASE = process.env.BASE ?? "http://localhost:3000";
// Demo seeder's documented login (generate_demo_data), not a real credential.
const EMAIL = process.env.DEMO_EMAIL ?? "demo@nexren.ai";
const PASSWORD = process.env.DEMO_PASSWORD ?? "demo1234";
const OUT = resolve("../frontend/public/guide");

const settle = async (page) => {
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(900);
};
const go = async (page, path) => {
  await page.goto(BASE + path);
  await settle(page);
};
const tab = async (page, name) => {
  await page.getByRole("tab", { name, exact: true }).click();
  await settle(page);
};
const firstOutwardInvoice = (page) =>
  page.evaluate(async () => (await (await fetch("/api/invoices/?direction=outward&status=confirmed")).json()).results[0].id);

// name → how to reach the screen. `scrollTo` puts an element at the top before the shot.
const SHOTS = {
  "upload": (p) => go(p, "/upload"),
  "review": (p) => go(p, "/review"),
  "invoices-list": (p) => go(p, "/invoices"),
  "tax-invoice": async (p) => {
    await go(p, `/invoices/${await firstOutwardInvoice(p)}`);
    await p.getByRole("article", { name: "Invoice document" }).scrollIntoViewIfNeeded();
  },
  "letterhead-settings": async (p) => {
    await go(p, "/settings");
    await p.getByRole("heading", { name: "Invoice letterhead" }).scrollIntoViewIfNeeded();
  },
  "bank": (p) => go(p, "/bank"),
  "payments": (p) => go(p, "/payments"),
  "reports-summary": (p) => go(p, "/reports"),
  "tax-liability": async (p) => {
    await go(p, "/reports");
    await tab(p, "Tax liability");
  },
  "gstr1-precheck": async (p) => {
    await go(p, "/reports");
    await p.getByLabel("GST return month").fill("2026-11");
    await settle(p);
    await p.getByRole("region", { name: "Exports" }).scrollIntoViewIfNeeded();
  },
  "reconciliation": (p) => go(p, "/reconciliation"),
  "ledgers": (p) => go(p, "/reports/ledgers"),
  "ledger-statement": async (p) => {
    await go(p, "/reports/ledgers");
    await p.getByLabel("Search ledgers").fill("Tata");
    await settle(p);
    await p.locator("main a[href^='/reports/ledgers/']").first().click();
    await settle(p);
  },
  "pnl": async (p) => {
    await go(p, "/reports/statements");
    await tab(p, "P&L");
  },
  "balance-sheet": async (p) => {
    await go(p, "/reports/statements");
    await tab(p, "Balance sheet");
  },
  "ratios": async (p) => {
    await go(p, "/reports/statements");
    await tab(p, "Ratios");
  },
  "cost-centres-settings": async (p) => {
    await go(p, "/settings");
    await tab(p, "Cost centres");
  },
  "cost-centre-tag": async (p) => {
    // A tagged invoice, so the Details card shows a cost centre rather than "Untagged".
    const id = await p.evaluate(async () => {
      const centres = (await (await fetch("/api/cost-centres/")).json()).results;
      const tata = centres.find((c) => c.name === "Tata Steel retrofit") ?? centres[0];
      return (await (await fetch(`/api/invoices/?direction=outward&cost_centre=${tata.id}`)).json()).results[0].id;
    });
    await go(p, `/invoices/${id}`);
    await p.getByRole("region", { name: "Details" }).scrollIntoViewIfNeeded();
  },
  "cost-centres-report": async (p) => {
    await go(p, "/reports");
    await tab(p, "Cost centres");
  },
  "practice": (p) => go(p, "/practice"),
  "actions": (p) => go(p, "/actions"),
  "dashboard": (p) => go(p, "/dashboard"),
  "forecast": (p) => go(p, "/forecast"),
};

async function main() {
  mkdirSync(OUT, { recursive: true });
  const only = process.env.ONLY?.split(",").map((s) => s.trim());
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/login`);
  await page.fill("input[type=email]", EMAIL);
  await page.fill("input[type=password]", PASSWORD);
  await page.locator("button[type=submit]").click();
  await page.waitForURL((u) => !u.pathname.startsWith("/login"), { timeout: 20000 });
  await page.evaluate(() => localStorage.setItem("renata-theme", "light"));
  let failed = 0;
  for (const [name, reach] of Object.entries(SHOTS)) {
    if (only && !only.some((o) => name.startsWith(o))) continue;
    try {
      await reach(page);
      await page.screenshot({ path: join(OUT, `${name}.jpg`), type: "jpeg", quality: 82 });
      console.log("✓", name);
    } catch (err) {
      failed += 1;
      console.log("✗", name, err.message.split("\n")[0]);
    }
  }
  await browser.close();
  if (failed) process.exitCode = 1;
}

await main();
