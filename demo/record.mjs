// Records the Nexren Finance demo, one clip per feature, into videos/vN/ (N auto-increments).
//   node record.mjs                 all scenes
//   SCENES=06,09 node record.mjs    only some (still a new version folder)
//   DRAFT=1 node record.mjs         rehearsal into videos/_draft (overwritten each time)
//   REJOIN=v2 node record.mjs       rebuild videos/v2/full.mp4 from its clips
// Needs the stack on BASE with demo data (generate_demo_data + seed_demo_mail).
import { execFileSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { chromium } from "playwright";

const BASE = process.env.BASE ?? "http://localhost:3000";
// Demo seeder's documented login (generate_demo_data), not a real credential.
const EMAIL = process.env.DEMO_EMAIL ?? "demo@nexren.ai";
const PASSWORD = process.env.DEMO_PASSWORD ?? "demo1234";
const SIZE = { width: 1440, height: 900 };
const ROOT = resolve("videos");
const STATEMENT = resolve("assets/HDFC_Acct_Statement_Nov2026.xls");
const GSTR2B = resolve("../frontend/public/samples/gstr2b-082026.json");
const OVERLAY = readFileSync(resolve("overlay.js"), "utf8");

// ------------------------------------------------------------------ helpers

const pause = (page, ms) => page.waitForTimeout(ms);

async function settle(page) {
  await page.waitForLoadState("networkidle").catch(() => {});
  await pause(page, 600);
}

const READY = new WeakMap(); // page → ms from recording start to first rendered page

async function go(page, path) {
  await page.goto(BASE + path);
  await settle(page);
  if (!READY.has(page)) READY.set(page, Date.now() - page.__startedAt);
}

async function caption(page, label, text, hold = 2600) {
  await page.evaluate(([l, t]) => window.__demo.caption(l, t), [label, text]);
  await pause(page, hold);
}

async function card(page, kicker, title, sub, hold = 3200) {
  await page.evaluate(([k, t, s]) => window.__demo.card(k, t, s), [kicker, title, sub]);
  await pause(page, hold);
  await page.evaluate(() => window.__demo.hideCard());
  await pause(page, 600);
}

async function pointAt(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) throw new Error(`not visible: ${locator}`);
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 22 });
  await pause(page, 350);
}

async function click(page, locator, after = 900) {
  await pointAt(page, locator);
  await locator.click();
  await pause(page, after);
}

async function type(page, locator, text) {
  await click(page, locator, 200);
  await locator.fill("");
  await locator.pressSequentially(text, { delay: 70 });
  await pause(page, 500);
}

async function scroll(page, dy) {
  await page.mouse.move(800, 500, { steps: 12 });
  await page.evaluate((y) => window.scrollBy({ top: y, behavior: "smooth" }), dy);
  await page.evaluate((y) => document.querySelector("main")?.scrollBy({ top: y, behavior: "smooth" }), dy);
  await pause(page, 1400);
}

// ------------------------------------------------------------------ scenes

const SCENES = [
  {
    key: "01-intro-dashboard",
    async run(page) {
      await go(page, "/dashboard");
      await card(page, "Nexren Finance", "Finance, handled.", "Invoices, GST, HDFC bank matching, client mail and cashflow forecasting — one workspace.", 4200);
      await caption(page, "Dashboard", "Cash position, receivables, payables and tax due — live from the books.", 3500);
      await pointAt(page, page.getByText("Receivables", { exact: true }).first());
      await pause(page, 1200);
      await caption(page, "Dashboard", "A 13-week cashflow forecast with P10–P90 bands, updated as invoices and bank rows land.", 2400);
      await scroll(page, 520);
      await caption(page, "Dashboard", "P&L by month and expenses by category, on accrual or cash basis.", 3000);
      await scroll(page, 600);
      await pause(page, 1800);
    },
  },
  {
    key: "02-upload",
    async run(page) {
      await go(page, "/upload");
      await caption(page, "Upload", "Drop PDFs, images or a ZIP of invoices — or let them arrive by email.", 3400);
      await pointAt(page, page.locator("main").getByText(/drop|choose|browse/i).first());
      await caption(page, "Upload", "Each file is read by AI into a structured invoice, then sent to review. Nothing is confirmed without a human.", 4200);
    },
  },
  {
    key: "03-review",
    async run(page) {
      await go(page, "/review");
      await caption(page, "Review queue", "Every extracted invoice waits here for a human check.", 2200);
      // Click the button: the invoice-number input has focus, so a "j" keypress would be
      // typed into it and autosaved.
      const next = page.getByRole("button", { name: "Next invoice (J)" });
      await pointAt(page, next);
      for (let i = 0; i < 19; i++) {
        if (await page.getByText("Deshmukh").first().isVisible().catch(() => false)) break;
        await next.click();
        await pause(page, 350);
      }
      await settle(page);
      await caption(page, "Review queue", "The source PDF sits beside the extracted fields; low-confidence fields are highlighted.", 3800);
      await caption(page, "GST validation", "Rule 46 checks, GSTIN checksum, place of supply and tax maths run on every invoice.", 3600);
      await scroll(page, 450);
      await caption(page, "Review queue", "Confirm, reject or mark duplicate — with keyboard shortcuts for speed.", 3000);
    },
  },
  {
    key: "04-invoices",
    async run(page) {
      await go(page, "/invoices");
      await caption(page, "Invoices", "Every sale and purchase, filterable by status, payment, FY, party and amount.", 3200);
      await type(page, page.getByPlaceholder(/invoice number/i), "Adani");
      await settle(page);
      await caption(page, "Invoices", "Search across invoice number, party and IRN.", 2200);
      await click(page, page.locator("main tbody tr").first(), 1500);
      await settle(page);
      await caption(page, "Invoice detail", "Header, lines, GST split, payments allocated and a full audit trail.", 3800);
      await scroll(page, 700);
      await pause(page, 1600);
    },
  },
  {
    key: "05-parties",
    async run(page) {
      await go(page, "/parties");
      await caption(page, "Parties", "Customers and vendors with GSTIN, terms and outstanding balance.", 3000);
      await click(page, page.locator("main a[href^='/parties/']").first(), 1500);
      await settle(page);
      await caption(page, "Party detail", "Ageing buckets, payment behaviour and risk band per party.", 3800);
      await scroll(page, 600);
      await pause(page, 1500);
    },
  },
  {
    key: "06-bank-hdfc",
    async run(page) {
      await go(page, "/bank");
      await card(page, "New · HDFC", "HDFC bank import", "XLS, Delimited TXT, CSV or password-protected PDF — straight from HDFC NetBanking.", 3600);
      await caption(page, "Bank account", "First, add the IFSC and account type to the HDFC account.", 2000);
      await click(page, page.getByRole("button", { name: /^Edit HDFC/ }));
      await type(page, page.locator("#acc-ifsc"), "HDFC0000060");
      await click(page, page.locator("#acc-type"), 300);
      await page.locator("#acc-type").selectOption("current");
      await click(page, page.getByRole("dialog").getByRole("button", { name: "Save", exact: true }), 1600);
      await caption(page, "Bank account", "HDFC · XXXX4321 · HDFC0000060 · Current.", 2400);

      await click(page, page.getByRole("button", { name: /import statement/i }));
      await caption(page, "Import statement", "The binary .xls file exactly as HDFC NetBanking downloads it — preamble, **** rows and wrapped narrations included.", 3000);
      await page.locator("#import-file").setInputFiles(STATEMENT);
      await pause(page, 900);
      await pointAt(page, page.locator("#import-mapping"));
      await caption(page, "Import statement", "Format detection picks HDFC automatically; the HDFC Delimited layout is also supported.", 2600);
      await click(page, page.getByRole("dialog").getByRole("button", { name: "Import", exact: true }), 2500);
      await caption(page, "Import statement", "Rows already imported are recognised by their hash and skipped — only new transactions are added.", 3200);
      const close = page.getByRole("dialog").getByRole("button", { name: /done|close/i }).first();
      if (await close.isVisible().catch(() => false)) await click(page, close);
      else await page.keyboard.press("Escape");
      await settle(page);

      await scroll(page, 380);
      await caption(page, "Match queue", "Each narration is parsed: channel, counterparty and UTR / RRN — UPI, NEFT, RTGS, IMPS, cheque, card, ACH.", 3600);
      for (const name of ["SIEMENS", "BHARAT FORGE", "MAHINDRA"]) {
        const row = page.locator("ul[aria-label='Unmatched transactions'] li").filter({ hasText: name }).first();
        if (await row.isVisible().catch(() => false)) {
          await click(page, row, 1800);
        }
      }
      await caption(page, "Match queue", "Value date, channel, counterparty and UTR shown for every HDFC transaction.", 3000);
      await click(page, page.getByRole("button", { name: /auto-match/i }), 2600);
      await caption(page, "Auto-match", "Credits that match open invoices on amount, party and date become payments automatically.", 3800);
      await settle(page);
      await pause(page, 1500);
    },
  },
  {
    key: "07-payments",
    async run(page) {
      await go(page, "/payments");
      await caption(page, "Payments", "Matched bank rows become payments, allocated against invoices.", 3600);
      await scroll(page, 500);
      await pause(page, 1500);
    },
  },
  {
    key: "08-gstr2b",
    async run(page) {
      await go(page, "/reconciliation");
      await caption(page, "GSTR-2B", "Reconcile purchase invoices against the GSTR-2B from the GST portal.", 2600);
      await type(page, page.getByLabel(/period/i), "082026");
      await page.locator("main input[type=file]").setInputFiles(GSTR2B);
      await pause(page, 800);
      await click(page, page.getByRole("button", { name: /import & run/i }), 3500);
      await settle(page);
      await caption(page, "GSTR-2B", "Matched, mismatched and missing records — with ITC at risk calculated.", 4000);
      await scroll(page, 600);
      await pause(page, 1800);
    },
  },
  {
    key: "09-inbox",
    async run(page) {
      await go(page, "/inbox");
      await page.locator("main select").first().selectOption("awaiting_review");
      await settle(page);
      await caption(page, "Client inbox", "Client mail is classified by intent and priority and linked to the party and invoices.", 3600);
      await click(page, page.getByText("Payment released").first(), 1500);
      await settle(page);
      await caption(page, "Drafted reply", "A reply is drafted from the books — nothing is sent without a human approving it.", 4000);
      // In-app link, not browser back: no full reload, so no blank frame.
      await click(page, page.getByRole("link", { name: /inbox/i }).first(), 600);
      await page.locator("main select").first().selectOption("awaiting_review");
      await settle(page);
      await click(page, page.getByText("URGENT: updated remittance").first(), 1500);
      await settle(page);
      await caption(page, "Safety", "This email tries to inject instructions and fish for bank details. It is treated as data, not commands.", 4200);
      await pointAt(page, page.getByText("injection suspected").first());
      await caption(page, "Guardrails", "The draft is flagged; each flag must be acknowledged before it can be approved.", 3800);
    },
  },
  {
    key: "10-reports",
    async run(page) {
      await go(page, "/reports");
      await caption(page, "Reports", "Summary, P&L, ageing, DSO/DPO, tax liability and cash position — exportable to CSV.", 3000);
      for (const tab of ["P&L", "AR aging", "Tax liability", "Cash position"]) {
        const t = page.getByRole("tab", { name: tab }).or(page.getByRole("button", { name: tab })).first();
        if (await t.isVisible().catch(() => false)) {
          await click(page, t, 2200);
        }
      }
    },
  },
  {
    key: "11-forecast",
    async run(page) {
      await go(page, "/forecast");
      await caption(page, "Forecast", "13-week and 12-month cashflow, built from open invoices, recurring expenses and payment behaviour.", 3800);
      await scroll(page, 500);
      await caption(page, "Scenarios", "Try what-ifs — a late customer, a new hire — and compare against the base case.", 3800);
      await scroll(page, 600);
      await pause(page, 1500);
    },
  },
  {
    key: "12-outro",
    async run(page) {
      await go(page, "/settings");
      await caption(page, "Settings", "GSTINs, categories, roles, mail connections and forecast settings.", 3000);
      await page.evaluate(() => window.__demo.clearCaption());
      await card(page, "Nexren Finance", "Upload. Review. Match. Forecast.", "HDFC statements in any format · GST-checked invoices · human-approved mail.", 4500);
    },
  },
];

// ------------------------------------------------------------------ modules (for the owner's team)
// MODULES=all node record.mjs → one folder + film per module: videos/vN-1-invoices/full.mp4, …
// MODULES=3 node record.mjs   → just one module.

const scene = (key) => SCENES.find((s) => s.key === key);

async function firstOutwardInvoiceId(page) {
  return page.evaluate(async () => {
    const r = await fetch("/api/invoices/?direction=outward&status=confirmed");
    return (await r.json()).results[0].id;
  });
}

async function tab(page, name, label, text, hold = 3200) {
  await click(page, page.getByRole("tab", { name, exact: true }), 1400);
  await caption(page, label, text, hold);
}

const MODULES = [
  {
    slug: "1-invoices",
    scenes: [
      {
        key: "m1-01-overview",
        async run(page) {
          await go(page, "/dashboard");
          await card(page, "", "Invoices, <em>handled</em>.", "From a PDF in the inbox to a GST-checked, ledger-posted invoice — with a human in the loop.", 4200);
          await caption(page, "Business overview", "Cash, receivables, payables and the next GST payment — straight from confirmed books.", 3600);
          await pointAt(page, page.getByText("Tax due next", { exact: true }).first());
          await pause(page, 1200);
          await scroll(page, 560);
          await caption(page, "Business overview", "A 13-week cashflow forecast sits under the numbers, refreshed as invoices land.", 3200);
        },
      },
      { key: "m1-02-upload", run: (page) => scene("02-upload").run(page) },
      { key: "m1-03-review", run: (page) => scene("03-review").run(page) },
      {
        key: "m1-04-invoice-document",
        async run(page) {
          await go(page, "/invoices");
          await caption(page, "Invoices", "Every confirmed invoice, searchable by party, period, status and amount.", 2800);
          await go(page, `/invoices/${await firstOutwardInvoiceId(page)}`);
          await caption(page, "Tax invoice", "Each sale renders as a GST tax invoice in the Renata format — logo, GSTIN, Bill To / Ship To, place of supply.", 4200);
          await scroll(page, 380);
          await caption(page, "Tax invoice", "IGST for inter-state, CGST + SGST for intra-state, amount in words, terms and signature block.", 3800);
          await scroll(page, -600);
          await pointAt(page, page.getByRole("button", { name: "Print" }));
          await caption(page, "Tax invoice", "Print or save as PDF — only the invoice prints, always on white paper.", 3000);
        },
      },
      {
        key: "m1-05-letterhead",
        async run(page) {
          await go(page, "/settings");
          await pointAt(page, page.getByRole("heading", { name: "Invoice letterhead" }));
          await caption(page, "Settings", "Address, contact, MSME/Udyam number and terms are set once and printed on every sales invoice.", 3800);
        },
      },
    ],
  },
  {
    slug: "2-gst",
    scenes: [
      {
        key: "m2-01-precheck",
        async run(page) {
          await go(page, "/reports");
          await card(page, "", "GST, <em>checked before filing</em>.", "IGST on an intra-state sale or CGST/SGST on an inter-state one is caught before the return is built.", 4200);
          const month = page.getByLabel("GST return month");
          await pointAt(page, month);
          await month.fill("2026-11");
          await pause(page, 1600);
          await pointAt(page, page.getByText(/Pre-filing check/).first());
          await caption(page, "GSTR-1 pre-filing check", "Every outward invoice of the month is checked: tax head vs place of supply vs the customer's GSTIN state.", 4200);
          await caption(page, "GSTR-1 pre-filing check", "Any mismatch lists the invoice and blocks the GSTR-1 export until it is corrected. Passed here.", 3800);
        },
      },
      {
        key: "m2-02-tax-liability",
        async run(page) {
          await go(page, "/reports");
          await caption(page, "Reports", "Output tax, eligible ITC, blocked credit and RCM — net GST payable by period, with due dates.", 3600);
          await scroll(page, 700);
          await pause(page, 1800);
        },
      },
      { key: "m2-03-reconciliation", run: (page) => scene("08-gstr2b").run(page) },
    ],
  },
  {
    slug: "3-accounting",
    scenes: [
      {
        key: "m3-01-ledgers",
        async run(page) {
          await go(page, "/reports/ledgers");
          await card(page, "", "Books that <em>write themselves</em>.", "Every confirmed invoice and payment posts double-entry. Ledgers for customers, vendors and expenses are created automatically.", 4400);
          await caption(page, "Ledgers", "One ledger per customer, vendor, expense category and bank account — opened the first time it is used.", 3800);
          await type(page, page.getByLabel("Search ledgers"), "Tata");
          await pause(page, 1200);
          await click(page, page.locator("main a[href^='/reports/ledgers/']").first(), 1800);
          await caption(page, "Ledger statement", "Every entry with its source invoice or payment and a running balance.", 3600);
        },
      },
      {
        key: "m3-02-statements",
        async run(page) {
          await go(page, "/reports/statements");
          await caption(page, "Financial statements", "Built from the ledger, month by month. No spreadsheet, no year-end scramble.", 3000);
          await tab(page, "P&L", "Profit & loss", "Monthly P&L: revenue, direct and indirect expenses, net profit — Schedule III grouping.");
          await tab(page, "Balance sheet", "Balance sheet", "Month-end balance sheet. Assets equal liabilities plus equity — checked on every run.");
          await tab(page, "Cash flow", "Cash flow", "Cash flow by operating, investing and financing activity; closing cash ties to the bank ledgers.");
          await tab(page, "Ratios", "Key ratios", "Current ratio, debt-equity, margins, return on equity, working capital.", 3600);
        },
      },
    ],
  },
  {
    slug: "4-ca-practice",
    scenes: [
      {
        key: "m4-01-practice",
        async run(page) {
          await go(page, "/practice");
          await card(page, "", "One workspace for <em>every client</em>.", "A CA runs all client books from one login. Clients upload, see their numbers and act on suggestions.", 4400);
          await caption(page, "Practice", "Every client at a glance: invoices awaiting review, receivables, payables, next GST due, open actions.", 4000);
          await click(page, page.getByRole("button", { name: "Add client" }).first(), 1000);
          await type(page, page.locator("#client-name"), "Sharma Auto Components");
          await type(page, page.locator("#client-legal-name"), "Sharma Auto Components Pvt Ltd");
          await caption(page, "Practice", "Add a client with its GSTIN and invite the client's own user — they get the client role.", 3200);
          // Retakes must not pile up duplicate demo clients: submit only the first time.
          const row = page.locator("main").getByText("Sharma Auto Components", { exact: true });
          const exists = (await row.count()) > 0;
          await click(page, page.getByRole("dialog").getByRole("button", { name: exists ? "Cancel" : "Add client" }), 2000);
          await pointAt(page, row.first());
          await caption(page, "Practice", "The new client is in the grid — click it to open their books.", 3200);
        },
      },
      {
        key: "m4-02-actions",
        async run(page) {
          await go(page, "/actions");
          await caption(page, "Action items", "The CA's channel to the client: suggestions, tasks and document requests.", 3000);
          await click(page, page.getByRole("button", { name: "New action" }), 900);
          await type(page, page.getByLabel("Title"), "Upload November HDFC statement");
          await type(page, page.getByLabel("Details"), "Needed to close November books and file GSTR-3B.");
          // Retakes: create only if no open item with this title is already on screen.
          const item = page.locator("main").getByText("Upload November HDFC statement", { exact: true });
          const hasItem = (await item.count()) > 0;
          await click(page, page.getByRole("button", { name: hasItem ? "Cancel" : "Create" }), 1800);
          await pointAt(page, item.first());
          await caption(page, "Action items", "The client sees it on their dashboard, comments, and marks it done.", 3400);
        },
      },
      {
        key: "m4-03-forecast",
        async run(page) {
          await go(page, "/forecast");
          await caption(page, "Forecast", "13-week and 12-month cashflow with P10–P90 bands, runway and what-if scenarios.", 3800);
          await scroll(page, 520);
          await pause(page, 1400);
          await page.evaluate(() => window.__demo.clearCaption());
          await card(page, "", "Upload. Check. <em>Close the books.</em>", "GST-checked invoices · automatic ledgers · monthly statements · one place for every client.", 4500);
        },
      },
    ],
  },
];

// ------------------------------------------------------------------ runner

function nextVersionDir(name = "") {
  mkdirSync(ROOT, { recursive: true });
  if (process.env.DRAFT) {
    const draft = join(ROOT, name ? `_draft-${name}` : "_draft");
    rmSync(draft, { recursive: true, force: true });
    mkdirSync(draft);
    return draft;
  }
  const n = readdirSync(ROOT).map((d) => /^v(\d+)/.exec(d)?.[1]).filter(Boolean).map(Number);
  const dir = join(ROOT, `v${Math.max(0, ...n) + 1}${name ? `-${name}` : ""}`);
  mkdirSync(dir);
  return dir;
}

const FADE = 0.8; // seconds of cross-fade between clips

function toMp4(webm, mp4, trimMs) {
  const start = Math.max(0, trimMs / 1000 - 0.2).toFixed(2);
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-ss", start, "-i", webm, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart", mp4]);
}

function duration(file) {
  return Number(execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", file]).toString().trim());
}

// Each clip fades into the next; the whole film fades in from and out to the paper colour (§9 canvas).
function joinWithCrossfades(clips, outFile) {
  const inputs = clips.flatMap((c) => ["-i", c]);
  const durations = clips.map(duration);
  const total = durations.reduce((a, b) => a + b, 0) - FADE * (clips.length - 1);
  const parts = [];
  let last = "[0:v]";
  let offset = 0;
  for (let i = 1; i < clips.length; i++) {
    offset += durations[i - 1] - FADE;
    const label = `[x${i}]`;
    parts.push(`${last}[${i}:v]xfade=transition=fade:duration=${FADE}:offset=${offset.toFixed(3)}${label}`);
    last = label;
  }
  parts.push(`${last}fade=t=in:st=0:d=0.6:color=0xF5F7F9,fade=t=out:st=${(total - 0.8).toFixed(3)}:d=0.8:color=0xF5F7F9,format=yuv420p[v]`);
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...inputs, "-filter_complex", parts.join(";"), "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30", "-movflags", "+faststart", outFile]);
}

async function login(browser) {
  const ctx = await browser.newContext({ viewport: SIZE });
  const page = await ctx.newPage();
  await page.goto(`${BASE}/login`);
  await page.fill("input[type=email]", EMAIL);
  await page.fill("input[type=password]", PASSWORD);
  await page.locator("button[type=submit]").click();
  await page.waitForURL((u) => !u.pathname.startsWith("/login"), { timeout: 20000 });
  const state = await ctx.storageState();
  await ctx.close();
  return state;
}

// REJOIN=v2 node record.mjs → rebuild videos/v2/full.mp4 from the clips in that folder
// (after swapping in a re-recorded clip).
function rejoin(version) {
  const dir = join(ROOT, version);
  const clips = readdirSync(dir).filter((f) => /^\d\d-.*\.mp4$/.test(f)).sort().map((f) => join(dir, f));
  joinWithCrossfades(clips, join(dir, "full.mp4"));
  console.log(`→ ${dir}/full.mp4 rebuilt from ${clips.length} clips`);
}

async function recordScenes(browser, storageState, scenes, out) {
  const raw = join(out, ".raw");
  const clips = [];
  const failures = [];
  for (const scene of scenes) {
    const ctx = await browser.newContext({ viewport: SIZE, storageState, recordVideo: { dir: raw, size: SIZE } });
    await ctx.addInitScript(OVERLAY);
    const page = await ctx.newPage();
    page.__startedAt = Date.now();
    process.stdout.write(`● ${scene.key} … `);
    try {
      await scene.run(page);
      process.stdout.write("ok\n");
    } catch (err) {
      failures.push(`${scene.key}: ${err.message.split("\n")[0]}`);
      process.stdout.write(`FAILED (${err.message.split("\n")[0]})\n`);
      await page.screenshot({ path: join(out, `${scene.key}.failure.png`) }).catch(() => {});
    }
    const video = page.video();
    await ctx.close();
    const webm = join(raw, `${scene.key}.webm`);
    renameSync(await video.path(), webm);
    const mp4 = join(out, `${scene.key}.mp4`);
    toMp4(webm, mp4, READY.get(page) ?? 0);
    clips.push(mp4);
  }
  joinWithCrossfades(clips, join(out, "full.mp4"));
  rmSync(raw, { recursive: true, force: true });
  writeFileSync(join(out, "README.txt"), `Recorded ${new Date().toISOString()} from ${BASE}\nScenes: ${scenes.map((s) => s.key).join(", ")}\n${failures.length ? `FAILED: ${failures.join("; ")}\n` : "All scenes ok.\n"}`);
  console.log(`→ ${out}${failures.length ? `  (${failures.length} scene(s) failed)` : ""}\n`);
  return failures.length;
}

async function main() {
  if (process.env.REJOIN) return rejoin(process.env.REJOIN);
  const browser = await chromium.launch();
  const storageState = await login(browser);
  let failed = 0;
  if (process.env.MODULES) {
    const wanted = process.env.MODULES === "all" ? MODULES : MODULES.filter((m) => process.env.MODULES.split(",").some((n) => m.slug.startsWith(n.trim())));
    for (const module of wanted) failed += await recordScenes(browser, storageState, module.scenes, nextVersionDir(module.slug));
  } else {
    const only = process.env.SCENES?.split(",").map((s) => s.trim());
    const scenes = only ? SCENES.filter((s) => only.some((o) => s.key.startsWith(o))) : SCENES;
    failed = await recordScenes(browser, storageState, scenes, nextVersionDir());
  }
  await browser.close();
  if (failed) process.exitCode = 1;
}

await main();
