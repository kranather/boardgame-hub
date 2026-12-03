// craco.config.js: ESLint rules and the @ alias over Create React App.
// (The visual-edits and health-check plugins of the generator the project
// started from, Emergent, were removed in F5-08.)
const path = require("path");
require("dotenv").config();

const webpackConfig = {
  eslint: {
    configure: {
      // Full Create React App rule set (no-unused-vars, no-undef, ...) plus the
      // hooks rules. CRA's own base config is minimal: the full one normally
      // comes from package.json "eslintConfig", which this project does not
      // have. eslint-config-react-app lives inside react-scripts, so it is
      // resolved from there (F2-08). In CI (CI=true, set by the CI) every
      // warning fails the build.
      extends: [
        require.resolve("eslint-config-react-app", {
          paths: [require.resolve("react-scripts/package.json")],
        }),
        "plugin:react-hooks/recommended",
      ],
      rules: {
        "react-hooks/rules-of-hooks": "error",
        "react-hooks/exhaustive-deps": "warn",
      },
    },
  },
  webpack: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
    configure: (webpackConfig) => {

      // Add ignored patterns to reduce watched directories
        webpackConfig.watchOptions = {
          ...webpackConfig.watchOptions,
          ignored: [
            '**/node_modules/**',
            '**/.git/**',
            '**/build/**',
            '**/dist/**',
            '**/coverage/**',
            '**/public/**',
        ],
      };

      // @codetrix-studio/capacitor-google-auth ships source maps that point
      // to .ts files it does not ship: CRA's source-map-loader warns about
      // each one at every build. Only those warnings are dropped (F9-08).
      webpackConfig.ignoreWarnings = [
        ...(webpackConfig.ignoreWarnings || []),
        {
          module: /@codetrix-studio[\\/]capacitor-google-auth/,
          message: /Failed to parse source map/,
        },
      ];

      return webpackConfig;
    },
  },
};

// Jest resolves the same @ alias as webpack (F5-11): the ui components import
// each other as "@/lib/utils", and tests can render them for real.
webpackConfig.jest = {
  // a function, not an object: craco would merge an object into the patterns
  // of Create React App, which ignore every package in node_modules
  configure: (jestConfig) => ({
    ...jestConfig,
    moduleNameMapper: {
      ...jestConfig.moduleNameMapper,
      "^@/(.*)$": "<rootDir>/src/$1",
    },
    // date-fns 4 (used by the calendar, react-day-picker) is shipped as ES
    // modules: Jest must transform it like the app code. [/\\] matches the
    // path separator on Windows too.
    transformIgnorePatterns: [
      "[/\\\\]node_modules[/\\\\](?!(date-fns|react-day-picker)[/\\\\]).+\\.(js|jsx|mjs|cjs|ts|tsx)$",
      "^.+\\.module\\.(css|sass|scss)$",
    ],
  }),
};

module.exports = webpackConfig;
