/**
 * Centralized UNSAID Design System Tokens & Canonical Companion Modes
 * Cinematic Obsidian Sanctuary palette with muted botanical & twilight tones.
 */

export const THEME_TOKENS = {
  colors: {
    canvas: "#121216",
    surface: "#191820",
    surfaceElevated: "#22202B",
    deepPlum: "#2A2438",
    lavender: "#B7A2E8",
    sage: "#B5C9A7",
    roseClay: "#D6A99B",
    textPrimary: "#F0EBE7",
    textSecondary: "#AAA5B2",
    textMuted: "#787382",
    textDisabled: "#5A5663",
    borderHairline: "rgba(240, 235, 231, 0.08)",
    borderSubtle: "rgba(183, 162, 232, 0.14)",
    borderStrong: "rgba(183, 162, 232, 0.28)",
    focusRing: "#B7A2E8",
    error: "#E29587",
    success: "#B5C9A7",
    urgent: "#D6A99B",
    urgentBg: "#251D20",
    inkOnAccent: "#141219",
  },
  typography: {
    editorial: '"Cormorant Garamond", Georgia, serif',
    sans: '"Manrope", system-ui, -apple-system, sans-serif',
  },
  radii: {
    sm: "8px",
    md: "12px",
    lg: "18px",
  },
  motion: {
    easing: "cubic-bezier(0.22, 1, 0.36, 1)",
    breathSeconds: 9,
  },
};

export const PASTEL_THEME_TOKENS = {
  id: "pastel",
  label: "Pastel",
  colors: {
    canvas: "#111018",
    surface: "#1A1824",
    surfaceElevated: "#252136",
    deepPlum: "#2F2644",
    lavender: "#D5BAFC",
    sage: "#BFEAD4",
    roseClay: "#F8C1CF",
    textPrimary: "#F5F1FA",
    textSecondary: "#C5BED4",
    textMuted: "#938AA8",
    textDisabled: "#68607C",
    borderHairline: "rgba(245, 241, 250, 0.10)",
    borderSubtle: "rgba(213, 186, 252, 0.22)",
    borderStrong: "rgba(213, 186, 252, 0.42)",
    focusRing: "#D5BAFC",
    error: "#F5A39B",
    success: "#BFEAD4",
    urgent: "#F8C1CF",
    urgentBg: "#2B1E25",
    inkOnAccent: "#171222",
    pastelCards: {
      lilac: "#D5BAFC",
      blush: "#F8C1CF",
      mint: "#BFEAD4",
      sky: "#C8D9FA",
      butter: "#F6DFC6",
      ink: "#1A1424",
    },
  },
};

/** @type {Array<{id: string, label: string, subtitle: string, dotColor: string, requiresConfirm?: boolean}>} */
export const COMPANION_MODES = [
  {
    id: "auto",
    label: "Auto",
    subtitle: "Picks a gentle tone automatically.",
    dotColor: "#B7A2E8",
  },
  {
    id: "care",
    label: "Care",
    subtitle: "Warm comfort without trying to fix it.",
    dotColor: "#C8B8EC",
  },
  {
    id: "empathy",
    label: "Empathy",
    subtitle: "Listens closely so you feel understood.",
    dotColor: "#D6A99B",
  },
  {
    id: "calm",
    label: "Calm",
    subtitle: "Quiet, steady, and grounding.",
    dotColor: "#B5C9A7",
  },
  {
    id: "sarcastic",
    label: "Sarcastic",
    subtitle: "Light dry wit for everyday venting.",
    dotColor: "#9D94B4",
  },
  {
    id: "rage",
    label: "Rage",
    subtitle: "Strong push when you feel stuck.",
    dotColor: "#D48E7E",
    requiresConfirm: true,
  },
  {
    id: "angry",
    label: "Angry",
    subtitle: "Direct, honest mentor accountability.",
    dotColor: "#CFA982",
    requiresConfirm: true,
  },
];

export const OFFLINE_HELP_NOW_FALLBACK = {
  region: "IN",
  title: "You do not have to carry this alone.",
  requires_llm: false,
  grounding_steps: [
    "Slow down one breath: breathe in gently for 4 seconds, and exhale for 6 seconds.",
    "Feel both feet on the floor or your back supported by the chair.",
    "Name three steady objects you can see around you right now.",
    "Reach out to a trusted person nearby or contact one of the verified human helplines below.",
  ],
  resources: [
    {
      name: "Tele-MANAS (Govt. of India, 24/7)",
      contact: "14416 / 1-800-891-4416",
      availability: "24/7, free, multilingual",
    },
    {
      name: "Kiran Mental Health Helpline",
      contact: "1800-599-0019",
      availability: "24/7, free",
    },
    {
      name: "iCall (TISS Psychosocial Helpline)",
      contact: "9152987821",
      availability: "Mon-Sat, 10 AM - 8 PM",
    },
    {
      name: "Emergency Services (India)",
      contact: "112",
      availability: "24/7 immediate emergency",
    },
  ],
  disclaimer:
    "UNSAID is an emotional support companion, not a medical or emergency service. Please contact a human helpline or emergency responder if you feel unsafe.",
};
