import { describe, expect, test } from "vitest";
import { abbreviateINR, amountInWords, formatINR } from "./money";

describe("formatINR", () => {
  test("groups digits Indian-style with two decimals", () => {
    expect(formatINR("123456.7")).toBe("₹1,23,456.70");
    expect(formatINR("1234567890.5")).toBe("₹1,23,45,67,890.50");
    expect(formatINR("999")).toBe("₹999.00");
    expect(formatINR("1000")).toBe("₹1,000.00");
  });
  test("handles negatives and no-symbol", () => {
    expect(formatINR("-1234.5")).toBe("-₹1,234.50");
    expect(formatINR("1234.5", { symbol: false })).toBe("1,234.50");
  });
  test("keeps precision floats would lose", () => {
    expect(formatINR("0.1")).toBe("₹0.10");
    expect(formatINR("12345678901234.99")).toBe("₹1,23,45,67,89,01,234.99");
  });
  test("whole rupees rounds half-up and drops paise", () => {
    expect(formatINR("12792026.00", { paise: false })).toBe("₹1,27,92,026");
    expect(formatINR("1234.50", { paise: false })).toBe("₹1,235");
    expect(formatINR("1234.49", { paise: false })).toBe("₹1,234");
    expect(formatINR("-1234.50", { paise: false })).toBe("-₹1,235");
  });
});

describe("abbreviateINR", () => {
  test("lakh and crore above 1,00,000", () => {
    expect(abbreviateINR("250000")).toBe("₹2.5L");
    expect(abbreviateINR("100000")).toBe("₹1L");
    expect(abbreviateINR("12500000")).toBe("₹1.25Cr");
    expect(abbreviateINR("-30000000")).toBe("-₹3Cr");
  });
  test("plain format below one lakh", () => {
    expect(abbreviateINR("99999")).toBe("₹99,999.00");
  });
});

describe("amountInWords", () => {
  test("lakh, thousand — the invoice footer line", () => {
    expect(amountInWords("320000.00")).toBe("Indian Rupee Three Lakh Twenty Thousand Only");
    expect(amountInWords("194464")).toBe("Indian Rupee One Lakh Ninety Four Thousand Four Hundred Sixty Four Only");
  });
  test("crore and beyond", () => {
    expect(amountInWords("12792026")).toBe("Indian Rupee One Crore Twenty Seven Lakh Ninety Two Thousand Twenty Six Only");
    expect(amountInWords("1234567890")).toBe(
      "Indian Rupee One Hundred Twenty Three Crore Forty Five Lakh Sixty Seven Thousand Eight Hundred Ninety Only",
    );
  });
  test("paise, rounded half-up to two places", () => {
    expect(amountInWords("1234.50")).toBe("Indian Rupee One Thousand Two Hundred Thirty Four and Fifty Paise Only");
    expect(amountInWords("0.055")).toBe("Indian Rupee Zero and Six Paise Only");
  });
  test("edge numbers", () => {
    expect(amountInWords("0")).toBe("Indian Rupee Zero Only");
    expect(amountInWords("19")).toBe("Indian Rupee Nineteen Only");
    expect(amountInWords("100")).toBe("Indian Rupee One Hundred Only");
    expect(amountInWords("-500")).toBe("Minus Indian Rupee Five Hundred Only");
  });
});
