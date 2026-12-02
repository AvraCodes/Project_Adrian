/*
 * PostCSS setup: the only plugin is Tailwind CSS v4, which reads our design
 * tokens from src/styles/tokens.css (via @theme) and builds the utility classes.
 */
const config = {
  plugins: {
    "@tailwindcss/postcss": {},
  },
};

export default config;
