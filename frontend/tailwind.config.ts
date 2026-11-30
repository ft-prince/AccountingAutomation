import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";
import { LIGHT_TOKENS, PAPER_TOKENS } from "./lib/tokens";

// PROJECT_SPECS §9 — the only permitted colours and fonts.
// shadcn/ui colour names (primary, card, popover, secondary, destructive, input, ring)
// are aliases onto those tokens via the CSS variables declared in app/globals.css.
const config: Config = {
  darkMode: ["selector", '[data-theme="dark"]'],
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // accent is theme-dependent (indigo is too dark on navy), channels keep /opacity modifiers working
        accent: { DEFAULT: "rgb(var(--accent-rgb) / <alpha-value>)", 600: LIGHT_TOKENS["accent-600"], foreground: LIGHT_TOKENS.paper },
        ink: { DEFAULT: LIGHT_TOKENS.ink, muted: LIGHT_TOKENS["ink-muted"] },
        doc: { ink: PAPER_TOKENS["doc-ink"], line: PAPER_TOKENS["doc-line"], band: PAPER_TOKENS["doc-band"] },
        success: "var(--success)",
        warning: "var(--warning)",
        danger: "var(--danger)",
        info: "var(--info)",
        // theme-dependent surfaces, addressed via CSS variables so components stay theme-agnostic
        background: "var(--background)",
        surface: "var(--surface)",
        border: "var(--border)",
        foreground: "var(--foreground)",
        muted: { DEFAULT: "var(--muted)", foreground: "var(--muted)" },
        // shadcn aliases
        card: { DEFAULT: "var(--card)", foreground: "var(--card-foreground)" },
        popover: { DEFAULT: "var(--popover)", foreground: "var(--popover-foreground)" },
        primary: { DEFAULT: "var(--primary)", foreground: "var(--primary-foreground)" },
        secondary: { DEFAULT: "var(--secondary)", foreground: "var(--secondary-foreground)" },
        destructive: { DEFAULT: "var(--destructive)", foreground: "var(--destructive-foreground)" },
        input: "var(--input)",
        ring: "var(--ring)",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
      borderRadius: {
        card: "var(--radius)",
        lg: "var(--radius)",
        md: "calc(var(--radius) - 4px)",
        sm: "calc(var(--radius) - 6px)",
      },
      transitionDuration: { DEFAULT: "150ms" },
    },
  },
  plugins: [animate],
};
export default config;
