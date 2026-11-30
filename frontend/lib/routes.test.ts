import { describe, expect, test } from "vitest";
import { activeNavHref } from "./routes";

describe("activeNavHref", () => {
  test("the longest matching nav entry wins", () => {
    expect(activeNavHref("/reports")).toBe("/reports");
    expect(activeNavHref("/reports/ledgers")).toBe("/reports/ledgers");
    expect(activeNavHref("/reports/ledgers/abc")).toBe("/reports/ledgers");
    expect(activeNavHref("/reports/statements")).toBe("/reports/statements");
    expect(activeNavHref("/parties/1")).toBe("/parties");
  });

  test("no entry for an unknown path or a mere prefix", () => {
    expect(activeNavHref("/nowhere")).toBeUndefined();
    expect(activeNavHref("/reportsx")).toBeUndefined();
  });
});
