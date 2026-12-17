import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { SOUNDSCAPES, getSoundscapeById } from "../src/lib/soundscapes-config.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND_DIR = path.resolve(__dirname, "..");
const HOME_SRC = fs.readFileSync(path.join(FRONTEND_DIR, "src/app/page.js"), "utf8");
const SOUNDSCAPES_SRC = fs.readFileSync(path.join(FRONTEND_DIR, "src/components/soundscapes.js"), "utf8");

test("Soundscapes preserves Midnight Rain, Tranquil Pines, and Warm Clay Dusk with verified local assets", () => {
  assert.equal(SOUNDSCAPES.length, 3);
  assert.deepEqual(
    SOUNDSCAPES.map((s) => s.title),
    ["Midnight Rain", "Tranquil Pines", "Warm Clay Dusk"]
  );

  for (const item of SOUNDSCAPES) {
    assert.ok(item.imageSrc.startsWith("/images/soundscapes/"));
    assert.equal(item.imageSrc.includes("http"), false);
    const absImg = path.join(FRONTEND_DIR, "public", item.imageSrc);
    assert.equal(fs.existsSync(absImg), true, `Missing local artwork: ${absImg}`);
  }

  assert.equal(getSoundscapeById("tranquil-pines")?.subtitle, "Forest ambience");
});

test("Home page removes obsolete journal cartoon/quote clutter and renders Soundscapes", () => {
  assert.equal(HOME_SRC.includes("Quiet Journal Entry"), false);
  assert.equal(HOME_SRC.includes("Even heavy days are allowed to move slowly"), false);
  assert.equal(HOME_SRC.includes("Musical Landscapes"), false);
  assert.equal(HOME_SRC.includes("Offline ambient synthesizer"), false);
  assert.equal(HOME_SRC.includes("GhibliSanctuaryCard"), false);
  assert.equal(HOME_SRC.includes("MusicalLandscapes"), false);
  assert.ok(HOME_SRC.includes("Soundscapes"));
});

const AUDIO_ENGINE_SRC = fs.readFileSync(path.join(FRONTEND_DIR, "src/lib/ambient-audio.js"), "utf8");

test("Soundscapes audio player forbids autoplay, avoids fake durations, and uses warm pure-sine/pink/brown audio", () => {
  assert.ok(SOUNDSCAPES_SRC.includes("A little space from the noise."));
  assert.ok(SOUNDSCAPES_SRC.includes("useState(false)")); // isPlaying starts false
  assert.ok(SOUNDSCAPES_SRC.includes("stopAudioEngine"));
  assert.ok(SOUNDSCAPES_SRC.includes("prefers-reduced-motion"));
  assert.equal(SOUNDSCAPES_SRC.includes("Player preview"), false);
  assert.equal(/17:00|7:31/.test(SOUNDSCAPES_SRC), false);

  // Confirm soothing warm synthesis & expand/collapse view support
  assert.equal(AUDIO_ENGINE_SRC.includes('"triangle"'), false);
  assert.equal(AUDIO_ENGINE_SRC.includes('"sawtooth"'), false);
  assert.ok(AUDIO_ENGINE_SRC.includes("createPinkNoiseBuffer"));
  assert.ok(AUDIO_ENGINE_SRC.includes("createBrownNoiseBuffer"));
  assert.ok(AUDIO_ENGINE_SRC.includes("linearRampToValueAtTime"));
  assert.ok(AUDIO_ENGINE_SRC.includes("clearInterval"));
  assert.ok(SOUNDSCAPES_SRC.includes("soundscape-expanded-view"));
  assert.ok(SOUNDSCAPES_SRC.includes("handleOpenExpanded"));
  assert.ok(SOUNDSCAPES_SRC.includes("handleCollapseExpanded"));
});
