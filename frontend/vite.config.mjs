// Plugins
import Components from "unplugin-vue-components/vite";
import Vue from "@vitejs/plugin-vue";
import Vuetify, { transformAssetUrls } from "vite-plugin-vuetify";
import ViteFonts from "unplugin-fonts/vite";
import VueRouter from "unplugin-vue-router/vite";
import path from "path";


// Utilities
import { defineConfig } from "vite";
import { fileURLToPath, URL } from "node:url";
import fs from "fs";
import settings from "./settings";

// Dynamic detection of shared-project-v4 path across local, Windows, and Linux environments
const candidatePaths = [
  path.resolve("../../../shared-project-v4"),
  "/home/mahdi/Desktop/m/shared-project-v4",
  path.resolve("../../shared-project-v4"),
  path.resolve("../shared-project-v4"),
  "C:/Users/ebrahim/Desktop/MyWork/sharing/shared-project-v4",
  fileURLToPath(new URL("./shared-project-v4", import.meta.url)),
];
const sharedProjectPath = candidatePaths.find(p => fs.existsSync(p)) || candidatePaths[0];
console.log("🔗 [Vite] Using shared-project-v4 from:", sharedProjectPath);

const backendProxy = {
  '/api': { target: 'http://localhost:5001', changeOrigin: true },
  '/auth': { target: 'http://localhost:5001', changeOrigin: true },
  '/screens': { target: 'http://localhost:5001', changeOrigin: true },
  '/user-manager': { target: 'http://localhost:5001', changeOrigin: true },
  '/common': { target: 'http://localhost:5001', changeOrigin: true },
  '/choices': { target: 'http://localhost:5001', changeOrigin: true },
  '/chat': { target: 'http://localhost:5001', changeOrigin: true },
  '/hijri-dates': { target: 'http://localhost:5001', changeOrigin: true },
  '/get-header': { target: 'http://localhost:5001', changeOrigin: true },
  '/media': { target: 'http://localhost:5001', changeOrigin: true },
  '/sso': { target: 'http://localhost:5001', changeOrigin: true },
  '/sync': {
    target: 'http://localhost:5001',
    changeOrigin: true,
    bypass(req) {
      if (req.headers.accept && req.headers.accept.includes('text/html')) {
        return '/index.html';
      }
    },
  },
  '/platform-sync': { target: 'http://localhost:5001', changeOrigin: true },
  '/ws': { target: 'ws://localhost:5001', ws: true, changeOrigin: true },
};

// Fix Vuetify 3.7.x VTimePicker import in read-only shared CustomDate.vue without editing shared-project-v4
const customDateVTimePickerCompat = () => ({
  name: "custom-date-vtimepicker-compat",
  enforce: "pre",
  transform(code, id) {
    if (!id.endsWith("CustomDate.vue") || !code.includes("VTimePicker")) return null;
    const patched = code.replace(
      /import\s*\{\s*VMenu\s*,\s*VDialog\s*,\s*VTimePicker\s*,\s*VCol\s*\}\s*from\s*["']vuetify\/components["'];?/,
      'import { VMenu, VDialog, VCol } from "vuetify/components";\nimport { VTimePicker } from "vuetify/labs/VTimePicker";'
    );
    return patched === code ? null : { code: patched, map: null };
  },
});

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [
    customDateVTimePickerCompat(),
    VueRouter(),
    Vue({
      template: {
        transformAssetUrls,
        compilerOptions: {
          isCustomElement: (tag) => tag === "math-field",
        },
      },
    }),
    // https://github.com/vuetifyjs/vuetify-loader/tree/master/packages/vite-plugin#readme
    Vuetify({
      autoImport: true,
      styles: {
        configFile: "src/styles/settings.scss",
      },
    }),
    Components(),
    ViteFonts({
      google: {
        families: [
          {
            name: "Roboto",
            styles: "wght@100;300;400;500;700;900",
          },
        ],
      },
    }),
  ],
  define: { "process.env": {} },
  resolve: {
    alias: {
      "@/components/FormInput": path.resolve(sharedProjectPath, "components/FormInput"),
      "@/components/Display": path.resolve(sharedProjectPath, "components/Display"),
      "@/components/dialog": path.resolve(sharedProjectPath, "components/dialog"),
      "@": fileURLToPath(new URL("./src", import.meta.url)),
      "external-components": path.resolve(sharedProjectPath, "index.js"),
      "datalist": path.resolve('./src/utils/DataAutoList'),
      "headers": path.resolve("./src/utils/Headers.js"),
      "crypto-js": path.resolve("./node_modules/crypto-js"),
      "lodash": path.resolve("./node_modules/lodash"),
      "pinia": path.resolve("./node_modules/pinia"),
      "vue": path.resolve("./node_modules/vue"),
    },
    dedupe: ["vue", "vuetify", "crypto-js", "lodash", "axios", "pinia"],
    extensions: [".js", ".json", ".jsx", ".mjs", ".ts", ".tsx", ".vue"],
  },
  server: {
    port: settings.port,
    allowedHosts: true,
    proxy: backendProxy,
    fs: {
      allow: [
        ".",
        sharedProjectPath,
        "C:/Users/ebrahim/Desktop/MyWork/sharing/shared-project-v4"
      ],
    },
  },
  preview: {
    port: 4173,
    host: '0.0.0.0',
    allowedHosts: true,
    proxy: backendProxy,
  },
});
