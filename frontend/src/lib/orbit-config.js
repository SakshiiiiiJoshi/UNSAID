/**
 * UnspokenOrbit — 3D Luminous Tangled-Thread Sculpture & Untangling Configuration
 * Visual atmosphere reflects ONLY user-selected mode (never claims emotional detection).
 */

export const ORBIT_ATMOSPHERE_PALETTES = {
  auto: {
    primary: "#C2AEF5",
    champagne: "#EDE0FF",
    bloom: "rgba(183, 162, 232, 0.30)",
    champagneBloom: "rgba(218, 202, 255, 0.20)",
    coreTint: "#E5DAFB",
    solvedTint: "#BFEAD4",
  },
  care: {
    primary: "#D1BEF8",
    champagne: "#F8C1CF",
    bloom: "rgba(209, 190, 248, 0.30)",
    champagneBloom: "rgba(248, 193, 207, 0.22)",
    coreTint: "#F0DCE5",
    solvedTint: "#F8C1CF",
  },
  empathy: {
    primary: "#E6B4C2",
    champagne: "#F5DFD6",
    bloom: "rgba(230, 180, 194, 0.30)",
    champagneBloom: "rgba(194, 174, 245, 0.20)",
    coreTint: "#F2D7D2",
    solvedTint: "#F6DFC6",
  },
  calm: {
    primary: "#B5D8C4",
    champagne: "#DFF2E7",
    bloom: "rgba(181, 216, 196, 0.28)",
    champagneBloom: "rgba(194, 174, 245, 0.16)",
    coreTint: "#DCEFE4",
    solvedTint: "#BFEAD4",
  },
  sarcastic: {
    primary: "#AFA4D2",
    champagne: "#E2DCEB",
    bloom: "rgba(175, 164, 210, 0.26)",
    champagneBloom: "rgba(226, 220, 235, 0.18)",
    coreTint: "#DCD6E8",
    solvedTint: "#C8D9FA",
  },
  rage: {
    primary: "#E4998A",
    champagne: "#F5CBBF",
    bloom: "rgba(228, 153, 138, 0.30)",
    champagneBloom: "rgba(194, 174, 245, 0.16)",
    coreTint: "#F2C6BC",
    solvedTint: "#F6DFC6",
  },
  angry: {
    primary: "#DDB68C",
    champagne: "#F2D9BD",
    bloom: "rgba(221, 182, 140, 0.28)",
    champagneBloom: "rgba(230, 180, 194, 0.18)",
    coreTint: "#EFE0CB",
    solvedTint: "#F6DFC6",
  },
};

/**
 * Six continuous luminous filament threads (3 back depth plane, 3 front foreground plane)
 * calibrated for viewBox="0 0 540 370" centered at (270, 185).
 * Every strand uses matching M + 4xC command geometry between tangledPath & solvedPath
 * so hovering smoothly unravels the tangled knot into calm horizontal clarity.
 */
export const ORBIT_RINGS = [
  {
    id: "deep-figure-eight",
    depth: "back",
    cx: 270,
    cy: 185,
    rx: 238,
    ry: 86,
    rotate: -14,
    width: 1.5,
    tone: "primary",
    opacity: 0.46,
    driftDeg: 1.2,
    duration: 16,
    tangledPath:
      "M 0 185 C 102 184 150 144 196 112 C 244 78 364 152 318 226 C 272 300 184 226 246 156 C 308 86 382 185 540 185",
    solvedPath:
      "M 0 185 C 95 185 145 170 195 170 C 245 170 270 177 295 182 C 335 189 365 189 410 187 C 455 185 498 185 540 185",
  },
  {
    id: "back-halo-coil",
    depth: "back",
    cx: 270,
    cy: 185,
    rx: 212,
    ry: 78,
    rotate: 22,
    width: 1.35,
    tone: "champagne",
    opacity: 0.42,
    driftDeg: -1.4,
    duration: 18,
    tangledPath:
      "M 0 185 C 122 185 188 180 232 138 C 284 88 336 210 270 250 C 204 290 196 130 278 144 C 352 156 386 185 540 185",
    solvedPath:
      "M 0 185 C 95 185 145 200 195 200 C 245 200 270 193 295 188 C 335 181 365 181 410 183 C 455 185 498 185 540 185",
  },
  {
    id: "outer-ribbon",
    depth: "back",
    cx: 270,
    cy: 185,
    rx: 224,
    ry: 64,
    rotate: -28,
    width: 1.25,
    tone: "primary",
    opacity: 0.48,
    driftDeg: 1.1,
    duration: 15,
    tangledPath:
      "M 0 185 C 108 185 162 248 214 270 C 286 300 388 220 356 146 C 324 72 174 96 202 192 C 228 276 378 186 540 185",
    solvedPath:
      "M 0 185 C 100 185 160 181 210 181 C 250 181 270 185 300 188 C 340 191 380 188 425 186 C 465 185 505 185 540 185",
  },
  {
    id: "primary-loop",
    depth: "front",
    cx: 270,
    cy: 185,
    rx: 244,
    ry: 72,
    rotate: 8,
    width: 2.1,
    tone: "primary",
    opacity: 0.96,
    driftDeg: 0.9,
    duration: 14,
    tangledPath:
      "M 0 185 C 96 185 152 184 186 168 C 228 148 192 68 266 84 C 344 102 222 296 312 276 C 378 260 398 186 540 185",
    solvedPath:
      "M 0 185 C 90 185 150 185 190 185 C 230 185 250 185 270 185 C 310 185 350 185 400 185 C 450 185 495 185 540 185",
  },
  {
    id: "upper-crown",
    depth: "front",
    cx: 270,
    cy: 185,
    rx: 230,
    ry: 60,
    rotate: 18,
    width: 1.75,
    tone: "champagne",
    opacity: 0.88,
    driftDeg: -1.2,
    duration: 13,
    tangledPath:
      "M 0 185 C 110 186 168 196 206 140 C 248 76 312 52 328 84 C 348 124 224 272 288 264 C 354 256 410 186 540 185",
    solvedPath:
      "M 0 185 C 90 185 140 176 190 175 C 240 174 260 175 280 175 C 325 175 360 178 405 181 C 450 184 495 185 540 185",
  },
  {
    id: "lower-bowl",
    depth: "front",
    cx: 270,
    cy: 185,
    rx: 196,
    ry: 52,
    rotate: -19,
    width: 1.8,
    tone: "primary",
    opacity: 0.86,
    driftDeg: 1.3,
    duration: 17,
    tangledPath:
      "M 0 185 C 94 185 144 214 198 258 C 258 306 154 134 234 114 C 316 94 388 228 332 252 C 282 272 396 186 540 185",
    solvedPath:
      "M 0 185 C 90 185 140 194 190 195 C 240 196 260 195 280 195 C 325 195 360 192 405 189 C 450 186 495 185 540 185",
  },
];

export const ORBIT_STATES = {
  idle: {
    coreScale: 1,
    coreGlowOpacity: 0.56,
    rimOpacity: 0.78,
    ringIntensity: 0.92,
    breathScale: [1, 1.014, 1],
    breathDuration: 9,
  },
  typing: {
    coreScale: 1.07,
    coreGlowOpacity: 0.72,
    rimOpacity: 0.88,
    ringIntensity: 0.98,
    breathScale: [1.01, 1.022, 1.01],
    breathDuration: 7,
  },
  processing: {
    coreScale: 1.12,
    coreGlowOpacity: 0.84,
    rimOpacity: 0.96,
    ringIntensity: 1,
    breathScale: [1, 1.028, 1],
    breathDuration: 5.5,
  },
  ready: {
    coreScale: 1.04,
    coreGlowOpacity: 0.68,
    rimOpacity: 0.86,
    ringIntensity: 0.96,
    breathScale: [1, 1.016, 1],
    breathDuration: 8.5,
  },
};

export function computeOrbitVisualConfig(mode = "auto", state = "idle") {
  const palette = ORBIT_ATMOSPHERE_PALETTES[mode] || ORBIT_ATMOSPHERE_PALETTES.auto;
  const stateProfile = ORBIT_STATES[state] || ORBIT_STATES.idle;
  return {
    mode: ORBIT_ATMOSPHERE_PALETTES[mode] ? mode : "auto",
    state: ORBIT_STATES[state] ? state : "idle",
    palette,
    stateProfile,
    ringCount: ORBIT_RINGS.length,
  };
}
