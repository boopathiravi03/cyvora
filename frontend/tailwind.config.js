/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: {
          bg: "#09090B",
          secondary: "#111114",
          card: "#18181B",
          border: "#27272A",
          hover: "#202024",
        },
        cyvora: {
          text: "#FAFAFA",
          muted: "#A1A1AA",
          emerald: "#10B981",
          "emerald-dim": "#059669",
          warning: "#F59E0B",
          danger: "#EF4444",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
