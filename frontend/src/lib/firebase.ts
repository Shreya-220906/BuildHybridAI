import { getApp, getApps, initializeApp } from 'firebase/app';
import {
  initializeAppCheck,
  ReCaptchaEnterpriseProvider,
} from 'firebase/app-check';
import {
  getAI,
  getGenerativeModel,
  GoogleAIBackend,
  InferenceMode,
} from 'firebase/ai';

const firebaseConfig = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
  measurementId: import.meta.env.VITE_FIREBASE_MEASUREMENT_ID,
};

const requiredConfig = {
  apiKey: firebaseConfig.apiKey,
  authDomain: firebaseConfig.authDomain,
  projectId: firebaseConfig.projectId,
  appId: firebaseConfig.appId,
};

const missingConfig = Object.entries(requiredConfig)
  .filter(([, value]) => !value)
  .map(([key]) => key);

if (missingConfig.length > 0) {
  throw new Error(
    `Missing Firebase configuration: ${missingConfig.join(', ')}`
  );
}

// Initialize Firebase.
export const firebaseApp = getApps().length
  ? getApp()
  : initializeApp(firebaseConfig);

// Configure App Check BEFORE initializing Firebase AI Logic.
const siteKey = import.meta.env.VITE_RECAPTCHA_ENTERPRISE_SITE_KEY;

if (!siteKey) {
  throw new Error(
    'Missing VITE_RECAPTCHA_ENTERPRISE_SITE_KEY in frontend/.env.local'
  );
}

// Local development uses the registered Firebase debug token.
// Production uses the actual reCAPTCHA Enterprise provider.
if (import.meta.env.DEV) {
  (
    self as typeof self & {
      FIREBASE_APPCHECK_DEBUG_TOKEN: boolean;
    }
  ).FIREBASE_APPCHECK_DEBUG_TOKEN = true;
}

export const appCheck = initializeAppCheck(firebaseApp, {
  provider: new ReCaptchaEnterpriseProvider(siteKey),
  isTokenAutoRefreshEnabled: true,
});

// Initialize Firebase AI Logic only AFTER App Check.
const ai = getAI(firebaseApp, {
  backend: new GoogleAIBackend(),
});

const model = getGenerativeModel(ai, {
  mode: InferenceMode.PREFER_ON_DEVICE,
});

let deviceModelInitialization: Promise<void> | undefined;

export async function generateScreen2CareExplanation(
  prompt: string
): Promise<{ text: string; inferenceSource: string }> {
  if (!prompt.trim()) {
    throw new Error('Please provide text for the AI explanation.');
  }

  if (!deviceModelInitialization) {
    deviceModelInitialization = model
      .initializeDeviceModel((progress) => {
        console.info(
          `On-device model download: ${Math.round(progress * 100)}%`
        );
      })
      .catch((error) => {
        console.warn(
          'On-device model unavailable; cloud fallback will be used:',
          error
        );
      });
  }

  const result = await model.generateContent(prompt);

  return {
    text: result.response.text(),
    inferenceSource: result.response.inferenceSource ?? 'UNKNOWN',
  };
}