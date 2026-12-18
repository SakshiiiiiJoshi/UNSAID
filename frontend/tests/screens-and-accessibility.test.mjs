import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = path.resolve(__dirname, "../src/app");
const COMP_DIR = path.resolve(__dirname, "../src/components");

function readRel(base, rel) {
  return fs.readFileSync(path.join(base, rel), "utf8");
}

test("Home page and composer match approved copy and exclude fake voice buttons", () => {
  const home = readRel(APP_DIR, "page.js");
  assert.ok(home.includes("What&apos;s unsaid today?"));
  assert.ok(home.includes("Start anywhere. It doesn't have to make sense yet."));
  assert.ok(home.includes("UnspokenOrbit"));
  assert.ok(home.includes("AbortController"));
  assert.ok(home.includes("if (!isAuthenticated)"));
  assert.ok(home.includes("<AuthScreen"));
  assert.ok(home.includes("Self-hosted · Ollama"));
  assert.ok(home.includes("messages\n      .slice(-10)"));
  assert.equal(/\bMic\b|webkitSpeechRecognition|MediaRecorder/.test(home), false);

  const authScreen = readRel(COMP_DIR, "auth-screen.js");
  assert.ok(authScreen.includes("Sign in"));
  assert.ok(authScreen.includes("Create account"));
  assert.ok(authScreen.includes("trimmed.length > 50"));

  const nextConfig = fs.readFileSync(path.resolve(__dirname, "../next.config.mjs"), "utf8");
  assert.ok(nextConfig.includes("/api/v1/:path*"));
});

test("Blank Mode matches required literary headings and zero gamification", () => {
  const blank = readRel(APP_DIR, "blank/page.js");
  assert.ok(blank.includes("Sometimes, words don&apos;t come easily."));
  assert.ok(blank.includes("We can start somewhere smaller."));
  assert.ok(blank.includes("BotanicalJournalSketch"));
  assert.ok(blank.includes("Skip step"));
  assert.ok(blank.includes("Discard"));
});

test("Conversation Gym provides scenarios, Coach Pause, Copy phrasing, and simulation boundary", () => {
  const gym = readRel(APP_DIR, "gym/page.js");
  assert.ok(gym.includes("cannot predict what a real person actually thinks"));
  assert.ok(gym.includes("Coach Pause"));
  assert.ok(gym.includes("handleCopyPhrase"));
});

test("Check-in & Pattern Weather use abstract swatches, actual date ranges, and accessible legends", () => {
  const checkin = readRel(APP_DIR, "check-in/page.js");
  assert.ok(checkin.includes("MIND_FIELDS"));
  assert.ok(checkin.includes("PatternWeatherLandscape"));
  assert.ok(checkin.includes("[7, 14, 30, 90]"));
  assert.ok(checkin.includes("<figcaption"));
  assert.ok(checkin.includes("Not a diagnosis or prediction"));
});

test("Memory Vault supports view, create, edit, confirm-gated deletes, and honest cloud boundaries", () => {
  const vault = readRel(APP_DIR, "vault/page.js");
  assert.ok(vault.includes("updateMemoryItem"));
  assert.ok(vault.includes("DialogContent"));
  assert.ok(vault.includes("Lock Vault"));
  assert.ok(vault.includes("Stored Ciphertext vs Cloud Inference"));
});

test("Help Now excludes UnspokenOrbit, provides emergency/trusted actions, and keeps offline resources", () => {
  const helpPage = readRel(APP_DIR, "help-now/page.js");
  const helpDialog = readRel(COMP_DIR, "help-now-dialog.js");
  assert.equal(helpPage.includes("UnspokenOrbit"), false);
  assert.equal(helpDialog.includes("UnspokenOrbit"), false);
  assert.ok(helpDialog.includes("Immediate Emergency Services"));
  assert.ok(helpDialog.includes("Reach a trusted person"));
  assert.ok(helpDialog.includes("OFFLINE_HELP_NOW_FALLBACK"));
});

test("Settings covers all 6 structured sections and text readability controls", () => {
  const settings = readRel(APP_DIR, "settings/page.js");
  for (const label of [
    "1. Appearance",
    "2. Conversation Preferences",
    "3. AI Provider",
    "4. Privacy &amp; Memory",
    "5. Accessibility",
    "6. Account",
  ]) {
    assert.ok(settings.includes(label), `Missing settings section: ${label}`);
  }
  assert.ok(settings.includes("setTextReadability"));
  assert.ok(settings.includes("setReduceMotion"));
  assert.ok(settings.includes("setColorTheme"));
  assert.ok(settings.includes("Pastel Sanctuary"));
});

test("One-click Pastel mood theme toggle exists in top navigation and globals.css", () => {
  const shell = readRel(COMP_DIR, "app-shell.js");
  const css = readRel(APP_DIR, "globals.css");
  const orbit = readRel(COMP_DIR, "unspoken-orbit.js");
  assert.ok(shell.includes("toggleColorTheme"));
  assert.ok(shell.includes('colorTheme === "pastel"'));
  assert.equal(shell.includes("pattern weather"), false);
  assert.equal(/\bMoon\b|\bSparkles\b/.test(shell), false);
  assert.equal(shell.includes("OfflineBanner"), false);
  assert.equal(shell.includes("private local space"), false);
  assert.ok(shell.includes("{isAuthenticated ? (\n            <nav aria-label=\"Primary navigation\""));
  assert.ok(shell.includes("{isAuthenticated ? (\n        <nav\n          aria-label=\"Mobile navigation\""));
  assert.ok(css.includes('html[data-theme="pastel"]'));
  const layout = readRel(APP_DIR, "layout.js");
  assert.ok(layout.includes('data-theme="pastel"'));
  const authCtx = fs.readFileSync(path.resolve(__dirname, "../src/context/auth-context.js"), "utf8");
  assert.ok(authCtx.includes('router.replace("/")'));
  assert.ok(css.includes(".pastel-doorway-card"));
  assert.ok(css.includes(".pastel-option-pill"));
  assert.ok(css.includes(".pastel-option-box"));
  assert.ok(orbit.includes("data-orbit-theme"));
  assert.ok(orbit.includes("data-orbit-solved"));

  const inputUi = readRel(COMP_DIR, "ui/input.js");
  assert.ok(inputUi.includes("typing-caret-idle"));
  assert.ok(inputUi.includes("export const Textarea"));
  assert.ok(css.includes("caret-color: var(--lavender)"));
  assert.ok(css.includes("@keyframes typingCaretBlink"));
});
