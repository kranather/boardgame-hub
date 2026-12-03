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

      return webpackConfig;
    },
  },
};

module.exports = webpackConfig;
