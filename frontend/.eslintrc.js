/* eslint-env node */
module.exports = {
  root: true,
  env: {
    browser: true,
    es2022: true,
    node: true,
  },
  extends: [
    'plugin:vue/vue3-essential',
    'eslint:recommended',
  ],
  parserOptions: {
    ecmaVersion: 'latest',
    sourceType: 'module',
  },
  rules: {
    // Anti-slop & Core reuse guardrails (compatible with ESLint v8.57.1)
    'no-alert': 'error',
    'no-empty': ['error', { allowEmptyCatch: false }],
    'no-debugger': 'error',
    'no-unused-vars': ['warn', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
    'vue/multi-word-component-names': 'off',
    'vue/no-v-html': 'warn',
  },
  ignorePatterns: [
    'dist/',
    'node_modules/',
    'public/mathlive/',
    'public/data/',
  ],
}
