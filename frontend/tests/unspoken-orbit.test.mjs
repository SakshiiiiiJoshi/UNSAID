import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  ORBIT_ATMOSPHERE_PALETTES,
  ORBIT_RINGS,
  ORBIT_STATES,
  computeOrbitVisualConfig,
} from "../src/lib/orbit-config.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ORBIT_SOURCE = fs.readFileSync(
  path.resolve(__dirname, "../src/components/unspoken-orbit.js"),
  "utf8"
);

test("UnspokenOrbit defines 5-7 asymmetrical elliptical rings with front & back depth layers", () => {
  assert.ok(ORBIT_RINGS.length >= 5 && ORBIT_RINGS.length <= 7);

  const back = ORBIT_RINGS.filter((r) => r.depth === "back");
  const front = ORBIT_RINGS.filter((r) => r.depth === "front");
  assert.ok(back.length >= 2);
  assert.ok(front.length >= 2);

  // Confirm varied orientations and eccentricities (not uniform atom symmetry)
  const uniqueRotations = new Set(ORBIT_RINGS.map((r) => r.rotate));
  const uniqueRadii = new Set(ORBIT_RINGS.map((r) => `${r.rx}x${r.ry}`));
  assert.equal(uniqueRotations.size, ORBIT_RINGS.length);
  assert.equal(uniqueRadii.size, ORBIT_RINGS.length);

  // Confirm every 3D filament strand defines matched tangledPath & solvedPath for hover untangling
  for (const strand of ORBIT_RINGS) {
    assert.ok(strand.tangledPath.startsWith("M 0 185") && strand.tangledPath.endsWith("540 185"));
    assert.ok(strand.solvedPath.startsWith("M 0 185") && strand.solvedPath.endsWith("540 185"));
  }
});

test("UnspokenOrbit supports all selected atmosphere modes and interactive states", () => {
  const modes = ["auto", "care", "empathy", "calm", "sarcastic", "rage", "angry"];
  for (const mode of modes) {
    assert.ok(ORBIT_ATMOSPHERE_PALETTES[mode]);
    const cfg = computeOrbitVisualConfig(mode, "idle");
    assert.equal(cfg.mode, mode);
  }

  const states = ["idle", "typing", "processing", "ready"];
  for (const state of states) {
    assert.ok(ORBIT_STATES[state]);
    const cfg = computeOrbitVisualConfig("auto", state);
    assert.equal(cfg.state, state);
    // Slow calm breath cycles (>= 5s, never rapid spinner loops)
    assert.ok(cfg.stateProfile.breathDuration >= 5);
  }

  // Fallback on unrecognized values
  const fallback = computeOrbitVisualConfig("unknown", "bogus");
  assert.equal(fallback.mode, "auto");
  assert.equal(fallback.state, "idle");
});

test("UnspokenOrbit enforces responsive desktop (420-500px) & mobile (270-320px) sizing and reduced-motion", () => {
  assert.ok(ORBIT_SOURCE.includes("clamp(270px,84vw,320px)"));
  assert.ok(ORBIT_SOURCE.includes("clamp(420px,36vw,500px)"));
  assert.ok(ORBIT_SOURCE.includes("overflow-x-clip"));
  assert.ok(ORBIT_SOURCE.includes("(prefers-reduced-motion: reduce)"));
  assert.ok(ORBIT_SOURCE.includes("data-reduced-motion"));
  assert.ok(ORBIT_SOURCE.includes('data-orbit-core="brain"'));
});
