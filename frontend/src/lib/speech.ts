const LOCALE: Record<string, string> = { en: 'en-IN', ta: 'ta-IN', hi: 'hi-IN' };
export const canSpeak = () => typeof window !== 'undefined' && 'speechSynthesis' in window;
export function speak(text: string, lang: string, audioUrl?: string | null) {
  if (canSpeak()) { const u = new SpeechSynthesisUtterance(text); u.lang = LOCALE[lang] || 'en-IN'; speechSynthesis.cancel(); speechSynthesis.speak(u); return true; }
  if (audioUrl) { new Audio(audioUrl).play(); return true; }
  return false;
}
