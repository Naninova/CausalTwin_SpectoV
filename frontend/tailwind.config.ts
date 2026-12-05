import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        obsidian: "#070B14",
        navy: {
          950: "#0A101E",
          900: "#0F172A",
          850: "#141E33",
          800: "#1B2742",
        },
        cyan: {
          400: "#22D3EE",
          500: "#06B6D4",
        },
        azure: {
          400: "#60A5FA",
          500: "#3B82F6",
        },
        violet: {
          400: "#A78BFA",
          500: "#8B5CF6",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "Cascadia Code", "Consolas", "ui-monospace", "monospace"],
      },
      boxShadow: {
        panel: "0 1px 2px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.04)",
      },
    },
  },
  plugins: [],
};

export default config;
