/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: "#0A0B0D",       // Near-black, not pure black
          surface: "#13151A",       // Card/panel background
          elevated: "#1A1D25",      // Hover/focus states
          border: "#252832",        // Subtle borders
        },
        accent: {
          blue: "#3B82F6",          // Primary actions, links
          blueGlow: "rgba(59, 130, 246, 0.12)",
        },
        decision: {
          allow: "#22C55E",         // ALLOW decisions
          allowBg: "rgba(34, 197, 94, 0.1)",
          block: "#EF4444",         // BLOCK decisions
          blockBg: "rgba(239, 68, 68, 0.1)",
          pending: "#F59E0B",       // PENDING APPROVAL
          pendingBg: "rgba(245, 158, 11, 0.1)",
          signed: "#8B5CF6",        // Cryptographically signed indicator
          signedBg: "rgba(139, 92, 246, 0.1)",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
    },
  },
  plugins: [],
};
