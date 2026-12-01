import { languages } from './locale.mjs';

export const themes = ['dark', 'light', 'auto'];
const key = 'parallelvpn-preview.preferences';
const desktopDark = matchMedia('(prefers-color-scheme: dark)');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');

export function telegram() {
  const app = globalThis.Telegram?.WebApp;
  return app?.platform && app.platform !== 'unknown' ? app : null;
}

export function getPreferences() {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(key)) || {}; }
  catch { /* The preview works when storage is unavailable. */ }
  const detected = (navigator.language || 'en').split('-')[0].toLowerCase();
  return {
    theme: themes.includes(saved.theme) ? saved.theme : 'dark',
    language: Object.hasOwn(languages, saved.language) ? saved.language : Object.hasOwn(languages, detected) ? detected : 'en',
    motion: typeof saved.motion === 'boolean' ? saved.motion : true,
  };
}

export function savePreferences(prefs) {
  try { localStorage.setItem(key, JSON.stringify(prefs)); }
  catch { /* Apply changes for this session. */ }
}

export function themeFor(choice) {
  if (choice !== 'auto') return choice;
  const color = telegram()?.colorScheme;
  return color === 'dark' || color === 'light' ? color : desktopDark.matches ? 'dark' : 'light';
}

let lowBattery = false;

export function motionState(enabled) {
  if (!enabled || reduced.matches) return 'off';
  return document.hidden || lowBattery ? 'paused' : 'on';
}

export function watchAppearance(update) {
  desktopDark.addEventListener('change', update);
  reduced.addEventListener('change', update);
  document.addEventListener('visibilitychange', update);
  telegram()?.onEvent?.('themeChanged', update);
  navigator.getBattery?.().then(battery => {
    const updateBattery = () => {
      lowBattery = !battery.charging && battery.level <= 0.2;
      update();
    };
    battery.addEventListener('chargingchange', updateBattery);
    battery.addEventListener('levelchange', updateBattery);
    updateBattery();
  }).catch(() => {});
}
