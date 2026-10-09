/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#111210",
        paper: "#FAF9F6",
        accent: "#1D4ED8",
        ember: "#E4572E",
        line: "#E5E2DA",
        muted: "#6B6A65",
      },
      fontFamily: {
        display: ['"Instrument Serif"', "Georgia", "serif"],
        sans: ['"Inter Tight"', "Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
