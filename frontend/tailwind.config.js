/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#16122B",
        haze: "#F6F4FF",
        grape: { DEFAULT: "#6D4AFF", 50: "#F1EDFF", 100: "#E3DBFF", 600: "#5A35F0", 700: "#4A26D6" },
        lime: { DEFAULT: "#C8F23A", 50: "#F6FDE0" },
        bubble: { DEFAULT: "#FF5FA2", 50: "#FFEAF3" },
        sky: { DEFAULT: "#3EC5FF", 50: "#E6F7FF" },
        tang: { DEFAULT: "#FF8A3D", 50: "#FFF1E6" },
        line: "#E7E3F6",
        muted: "#6F6A8A",
      },
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        pop: "4px 4px 0 0 #16122B",
        "pop-sm": "2px 2px 0 0 #16122B",
        soft: "0 10px 30px -12px rgba(76, 52, 200, 0.25)",
      },
      keyframes: {
        blob: {
          "0%, 100%": { transform: "translate(0,0) scale(1)" },
          "33%": { transform: "translate(30px,-40px) scale(1.1)" },
          "66%": { transform: "translate(-20px,20px) scale(0.95)" },
        },
        shimmer: { "100%": { transform: "translateX(100%)" } },
      },
      animation: {
        blob: "blob 14s ease-in-out infinite",
        shimmer: "shimmer 1.6s infinite",
      },
    },
  },
  plugins: [],
};
