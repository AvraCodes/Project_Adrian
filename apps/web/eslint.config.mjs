/*
 * ESLint setup (flat config).
 *
 * Big picture: we use Next.js's recommended rules (core-web-vitals + TypeScript).
 * Those still ship in the older "eslintrc" format, so FlatCompat translates them.
 * We also forbid `any` outright — API shapes come from src/lib/api-types.ts.
 */
import { dirname } from "path";
import { fileURLToPath } from "url";
import { FlatCompat } from "@eslint/eslintrc";

const __dirname = dirname(fileURLToPath(import.meta.url));
const compat = new FlatCompat({ baseDirectory: __dirname });

const eslintConfig = [
  // Build output, generated files and vendored scripts (the hairline figures, MIT, kept
  // as published) are not ours to lint.
  { ignores: ["node_modules/**", ".next/**", "out/**", "next-env.d.ts", "public/hairline/**"] },
  ...compat.extends("next/core-web-vitals", "next/typescript"),
  {
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
    },
  },
];

export default eslintConfig;
