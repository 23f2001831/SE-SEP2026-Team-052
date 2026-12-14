/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        ink: "rgb(var(--ink) / <alpha-value>)",
        haze: "rgb(var(--haze) / <alpha-value>)",
        card: "rgb(var(--card) / <alpha-value>)",
        fg: "rgb(var(--fg) / <alpha-value>)",
        // Purple in light mode; cobalt blue in dark mode (see app.css).
        grape: {
          DEFAULT: "rgb(var(--grape) / <alpha-value>)",
          50: "rgb(var(--grape-50) / <alpha-value>)",
          100: "rgb(var(--grape-100) / <alpha-value>)",
          600: "rgb(var(--grape-600) / <alpha-value>)",
          700: "rgb(var(--grape-700) / <alpha-value>)",
        },
        // DEFAULT is the bright fill (dark text on it); -700 / -800 is the readable text shade, lighter in dark mode.
        lime: { DEFAULT: "#C8F23A", 50: "rgb(var(--lime-50) / <alpha-value>)", 800: "rgb(var(--lime-800) / <alpha-value>)" },
        bubble: { DEFAULT: "#FF5FA2", 50: "rgb(var(--bubble-50) / <alpha-value>)", 700: "rgb(var(--bubble-700) / <alpha-value>)" },
        sky: { DEFAULT: "#3EC5FF", 50: "rgb(var(--sky-50) / <alpha-value>)", 700: "rgb(var(--sky-700) / <alpha-value>)" },
        tang: { DEFAULT: "#FF8A3D", 50: "rgb(var(--tang-50) / <alpha-value>)", 700: "rgb(var(--tang-700) / <alpha-value>)" },
        facebook: "rgb(var(--facebook) / <alpha-value>)",
        linkedin: "rgb(var(--linkedin) / <alpha-value>)",
        line: "rgb(var(--line) / <alpha-value>)",
        muted: "rgb(var(--muted) / <alpha-value>)",
      },
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        pop: "4px 4px 0 0 rgb(var(--pop))",
        "pop-sm": "2px 2px 0 0 rgb(var(--pop))",
        soft: "0 10px 30px -12px rgba(76, 52, 200, 0.25)",
      },
      keyframes: {
        blob: {
          "0%, 100%": { transform: "translate(0,0) scale(1)" },
          "33%": { transform: "translate(30px,-40px) scale(1.1)" },
          "66%": { transform: "translate(-20px,20px) scale(0.95)" },
        },
        shimmer: { "100%": { transform: "translateX(100%)" } },
        marquee: { "100%": { transform: "translateX(-50%)" } },
      },
      animation: {
        blob: "blob 14s ease-in-out infinite",
        shimmer: "shimmer 1.6s infinite",
        marquee: "marquee 28s linear infinite",
      },
    },
  },
  plugins: [],
};
