/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#F8F1FF",
          100: "#F0E2FF",
          200: "#DFC4FF",
          300: "#C99BFF",
          400: "#AD6BFA",
          500: "#913BE8",
          600: "#7925C5",
          700: "#641BA3",
          800: "#50177F",
          900: "#351052",
        },
        ivory: "#FFFCFA",
        lavender: "#F7F0FC",
        coral: "#F28BA4",
        champagne: "#F5D9A8",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        soft: "0 8px 28px rgba(68, 36, 92, 0.07)",
        card: "0 3px 14px rgba(68, 36, 92, 0.06)",
        purple: "0 8px 22px rgba(145, 59, 232, 0.22)",
      },
      borderRadius: {
        card: "20px",
        panel: "24px",
      },
    },
  },
  plugins: [],
};
