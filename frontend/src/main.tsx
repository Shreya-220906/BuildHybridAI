
import React from 'react';
import ReactDOM from 'react-dom/client';

import {
  initializeAppCheck,
  ReCaptchaEnterpriseProvider,
} from 'firebase/app-check';

import { firebaseApp } from './lib/firebase';

import './i18n';
import './styles/index.css';
import App from './App';

const siteKey = import.meta.env.VITE_RECAPTCHA_ENTERPRISE_SITE_KEY;

if (!siteKey) {
  throw new Error(
    'Missing VITE_RECAPTCHA_ENTERPRISE_SITE_KEY in frontend/.env.local'
  );
}

// Initialize production App Check before the app makes Firebase requests.
initializeAppCheck(firebaseApp, {
  provider: new ReCaptchaEnterpriseProvider(siteKey),
  isTokenAutoRefreshEnabled: true,
});

async function boot() {
  if (import.meta.env.VITE_USE_MOCKS === 'true') {
    const { worker } = await import('./mocks/browser');

    await worker.start({
      onUnhandledRequest: 'bypass',
      quiet: true,
    });
  }

  ReactDOM.createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
}

boot();
