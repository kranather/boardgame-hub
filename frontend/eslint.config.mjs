// ESLint (F6-02): with Create React App the build ran ESLint, Vite's does not,
// so `pnpm lint` runs it as its own step (--max-warnings 0: every warning
// fails, as the build did with CI=true).
import js from "@eslint/js";
import globals from "globals";
import react from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default [
  { ignores: ["build/**", "android/**", "node_modules/**"] },
  js.configs.recommended,
  // TypeScript (F6-03): the recommended rules, for .ts and .tsx only
  ...tseslint.configs.recommended.map((config) => ({ ...config, files: ["**/*.{ts,tsx}"] })),
  {
    files: ["**/*.{js,jsx,ts,tsx}"],
    plugins: { react, "react-hooks": reactHooks },
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: { ...globals.browser, ...globals.node },
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    linterOptions: { reportUnusedDisableDirectives: "off" },
    settings: { react: { version: "detect" } },
    rules: {
      "react/jsx-uses-vars": "error",
      "react/jsx-uses-react": "error",
      "react-hooks/rules-of-hooks": "error",
      "react-hooks/exhaustive-deps": "warn",
      "no-unused-vars": ["warn", { args: "none", ignoreRestSiblings: true, caughtErrors: "none" }],
    },
  },
  {
    files: ["**/*.test.{js,jsx,ts,tsx}", "src/setupTests.js"],
    languageOptions: { globals: { ...globals.vitest } },
  },
  {
    // the same unused-variable options as for JavaScript
    files: ["**/*.{ts,tsx}"],
    rules: {
      "@typescript-eslint/no-unused-vars": ["warn", { args: "none", ignoreRestSiblings: true, caughtErrors: "none" }],
    },
  },
];
