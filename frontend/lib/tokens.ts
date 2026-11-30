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
  background: "#0E0F12", // graphite, neutral — no navy/purple tint
  surface: "#16181D", // cards, sidebar
  popover: "#1D2026", // menus, dialogs: one step above surface
  border: "#272B33",
  text: "#E8EAEE",
  muted: "#9BA1AB",
  accent: "#8F8AF4", // indigo text/links/active state (6.0:1 on surface)
  "accent-fill": "#5A52E6", // filled buttons, white text 5.5:1
  success: "#5BB884",
  warning: "#D9A84E",
  danger: "#E57A6E",
  info: "#6AA6DC",
} as const;

/** Invoice paper (§9): always white, black ink, grey rules — the GST tax-invoice look, whatever the app theme. */
export const PAPER_TOKENS = {
  "doc-ink": "#1F1F1F",
  "doc-line": "#BDBDBD",
  "doc-band": "#F2F3F4",
} as const;

export type TokenName = keyof typeof LIGHT_TOKENS;
