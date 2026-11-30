import Big from "big.js";

// PROJECT_SPECS §9: Indian digit grouping, formatter takes a STRING, never a Number.
const LAKH = new Big("100000");
const CRORE = new Big("10000000");

function groupIndian(intPart: string): string {
  if (intPart.length <= 3) return intPart;
  const last3 = intPart.slice(-3);
  const rest = intPart.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  return `${rest},${last3}`;
}

/** "123456.7" → "₹1,23,456.70"; with `paise: false` → "₹1,23,457" (big.js default rounding = ROUND_HALF_UP). */
export function formatINR(amount: string, opts: { symbol?: boolean; paise?: boolean } = {}): string {
  const showPaise = opts.paise !== false;
  const value = new Big(amount).toFixed(showPaise ? 2 : 0);
  const negative = value.startsWith("-");
  const [intPart, frac] = (negative ? value.slice(1) : value).split(".");
  const symbol = opts.symbol === false ? "" : "₹";
  return `${negative ? "-" : ""}${symbol}${groupIndian(intPart)}${showPaise ? `.${frac}` : ""}`;
}

/** Axis labels above 1,00,000: "250000" → "₹2.5L", "12500000" → "₹1.25Cr" */
export function abbreviateINR(amount: string): string {
  const v = new Big(amount);
  const abs = v.abs();
  const sign = v.lt(0) ? "-" : "";
  if (abs.gte(CRORE)) return `${sign}₹${trim(abs.div(CRORE).toFixed(2))}Cr`;
  if (abs.gte(LAKH)) return `${sign}₹${trim(abs.div(LAKH).toFixed(2))}L`;
  return formatINR(amount);
}

function trim(s: string): string {
  return s.replace(/\.?0+$/, "");
}

/** API money fields are optional on some schemas; treat absent as zero without ever touching a Number. */
export function orZero(amount: string | null | undefined): string {
  return amount === null || amount === undefined || amount === "" ? "0" : amount;
}

/** Sums decimal strings exactly. */
export function sumINR(amounts: readonly (string | null | undefined)[]): string {
  return amounts.reduce((total, amount) => total.plus(new Big(orZero(amount))), new Big(0)).toFixed(2);
}

const ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"];
const TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"];

/** 0–99 as words; the argument is a digit group, not money. */
function twoDigits(n: number): string {
  if (n < 20) return ONES[n];
  return [TENS[Math.floor(n / 10)], ONES[n % 10]].filter(Boolean).join(" ");
}

// BigInt() calls, not 123n literals: tsconfig targets below ES2020.
const [B0, B100, B1000, B_LAKH, B_CRORE] = [0, 100, 1_000, 100_000, 10_000_000].map((n) => BigInt(n));

/** Indian grouping: crore (recursive above 99), lakh, thousand, hundred. BigInt, never Number, on the amount. */
function indianWords(n: bigint): string {
  if (n === B0) return "";
  const crore = n / B_CRORE;
  const rest = n % B_CRORE;
  const groups: [bigint, string][] = [
    [rest / B_LAKH, "Lakh"],
    [(rest % B_LAKH) / B1000, "Thousand"],
    [(rest % B1000) / B100, "Hundred"],
  ];
  const parts = crore > B0 ? [`${indianWords(crore)} Crore`] : [];
  for (const [value, unit] of groups) if (value > B0) parts.push(`${twoDigits(Number(value))} ${unit}`);
  if (rest % B100 > B0) parts.push(twoDigits(Number(rest % B100)));
  return parts.join(" ");
}

/** Invoice footer: "320000" → "Indian Rupee Three Lakh Twenty Thousand Only" (paise rounded half-up). */
export function amountInWords(amount: string): string {
  const fixed = new Big(amount).abs().toFixed(2);
  const [rupees, paise] = fixed.split(".");
  const rupeeWords = indianWords(BigInt(rupees)) || "Zero";
  const paiseWords = paise === "00" ? "" : ` and ${twoDigits(Number(paise))} Paise`;
  const sign = new Big(amount).lt(0) ? "Minus " : "";
  return `${sign}Indian Rupee ${rupeeWords}${paiseWords} Only`;
}
