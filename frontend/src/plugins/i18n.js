// <!-- added by samer -->

import {
  createI18n
} from "vue-i18n";
import shared from "external-components";
import arMessages from "@/locales/ar.json";
import enMessages from "@/locales/en.json";

const messages = {
  ar: {
    ...arMessages,
  }, // Use the messages from ar.js for Arabic
  en: {
    ...enMessages,
  }, // Use the messages from en.js for English
}

const i18n = createI18n({
  locale: 'ar', // Default locale
  fallbackLocale: 'en', // Fallback locale
  missingWarn: false,
  fallbackWarn: false,
  silentTranslationWarn: true,
  silentFallbackWarn: true,
  messages
});

export default i18n;
