// PROJECT_SPECS §9 — the only permitted colours (renataiot.com theme, Nov 2026). Single source for
// tailwind.config.ts, globals.css documentation, chart colours and the /dev/tokens page.
export const LIGHT_TOKENS = {
  canvas: "#F5F7F9", // page background — renataiot.com soft panel
  paper: "#FFFFFF", // cards, sidebar
  line: "#E4E7EC", // borders, dividers, table rules
  accent: "#4632DA", // renataiot.com indigo: headings emphasis, primary action, active state
  "accent-600": "#3725B8", // hover/pressed
  ink: "#3D4459", // renataiot.com navy-slate: headings, primary text
  "ink-muted": "#666A75", // site greys darkened to pass WCAG AA (4.5:1) on white
  success: "#2F7D4F",
  warning: "#B7791F",
  danger: "#B23A2E",
  info: "#2C5F8A",
} as const;

export const DARK_TOKENS = {
  background: "#0C0C23", // renataiot.com hero navy
  surface: "#15153A",
  border: "#2A2A55",
  text: "#F5F7F9",
  muted: "#A6A9AE",
  accent: "#8E80F5", // indigo lightened one step: #4632DA is 2.4:1 on navy, this is 5.7:1
  success: "#4A9D6A",
  warning: "#D29A3A",
  danger: "#D25A4C",
  info: "#4A80AC",
} as const;

/** Invoice paper (§9): always white, black ink, grey rules — the GST tax-invoice look, whatever the app theme. */
export const PAPER_TOKENS = {
  "doc-ink": "#1F1F1F",
  "doc-line": "#BDBDBD",
  "doc-band": "#F2F3F4",
} as const;

export type TokenName = keyof typeof LIGHT_TOKENS;
