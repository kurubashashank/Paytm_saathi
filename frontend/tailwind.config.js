/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          navy: "#002970",
          blue: "#00BAF2",
          deep: "#0A3A82",
          teal: "#0D9488",
          surface: "#F4F7FB",
        },
      },
    },
  },
  plugins: [],
};
