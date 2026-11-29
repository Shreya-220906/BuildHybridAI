import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import en from './en.json'; import ta from './ta.json'; import hi from './hi.json';

// Namespaces: common, status, patient, staff, barriers, explainer. Backend-provided text (explainer, notifications) is already localised.
// TODO before freeze: native-speaker review of ta/hi strings (risk register).
i18n.use(initReactI18next).init({
  resources: { en, ta, hi } as any,
  lng: localStorage.getItem('s2c-lang') || 'en', fallbackLng: 'en',
  ns: ['common', 'status', 'patient', 'staff', 'barriers', 'explainer'], defaultNS: 'common',
  interpolation: { escapeValue: false },
});
const setHtmlLang = (l: string) => { document.documentElement.lang = l; };
setHtmlLang(i18n.language); i18n.on('languageChanged', setHtmlLang);
export default i18n;
