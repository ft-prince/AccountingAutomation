import { describe, expect, test } from "vitest";
import { canCommentOnActions, canCompleteActions, canManageActions, canRunPractice, clientCanOpen, visibleNav } from "./roles";
import { APP_NAV } from "./routes";

const org = (role: string) => ({ id: role, name: role, role });
const hrefs = (me: Parameters<typeof visibleNav>[1]) => visibleNav(APP_NAV, me).map((route) => route.href);

describe("visibleNav (§16.1)", () => {
  test("client sees only Dashboard, Upload, Reports, Actions — even with several orgs", () => {
    expect(hrefs({ role: "client", orgs: [org("client"), org("accountant")] })).toEqual(["/dashboard", "/upload", "/reports", "/reports/statements", "/actions"]);
  });

  test("Practice shows for any owner/accountant membership", () => {
    expect(hrefs({ role: "viewer", orgs: [org("viewer")] })).not.toContain("/practice");
    expect(hrefs({ role: "owner", orgs: [org("owner")] })).toContain("/practice");
    expect(hrefs({ role: "viewer", orgs: [org("viewer"), org("accountant")] })).toContain("/practice");
  });

  test("Practice shows for a member of two orgs whatever the roles", () => {
    expect(hrefs({ role: "reviewer", orgs: [org("reviewer"), org("viewer")] })).toContain("/practice");
  });

  test("CA roles keep the full nav including Inbox and Settings", () => {
    const nav = hrefs({ role: "accountant", orgs: [org("accountant")] });
    expect(nav).toEqual(expect.arrayContaining(["/inbox", "/settings", "/review", "/actions"]));
  });

  test("nothing until the user is known, so a client never sees CA links flash", () => {
    expect(hrefs(undefined)).toEqual([]);
  });
});

describe("action item permissions mirror §16.1", () => {
  test.each([
    ["owner", true, true, true],
    ["accountant", true, false, true],
    ["reviewer", false, false, true],
    ["viewer", false, false, false],
    ["client", false, true, true],
    [null, false, false, false],
  ])("%s: manage=%s complete=%s comment=%s", (role, manage, complete, comment) => {
    expect(canManageActions(role)).toBe(manage);
    expect(canCompleteActions(role)).toBe(complete);
    expect(canCommentOnActions(role)).toBe(comment);
  });

  test("canRunPractice needs an owner/accountant membership somewhere", () => {
    expect(canRunPractice({ orgs: [org("client")] })).toBe(false);
    expect(canRunPractice({ orgs: [org("client"), org("accountant")] })).toBe(true);
  });
});

describe("clientCanOpen (§16.1)", () => {
  test("the client's own pages and the guide open", () => {
    for (const path of ["/dashboard", "/upload", "/reports", "/reports/statements", "/actions", "/guide"]) expect(clientCanOpen(path)).toBe(true);
  });
  test("CA pages, including ledgers under /reports, do not", () => {
    for (const path of ["/invoices", "/invoices/abc", "/settings", "/inbox", "/reports/ledgers", "/reports/ledgers/x", "/practice", "/bank"]) expect(clientCanOpen(path)).toBe(false);
  });
});
