/**
 * Soundscapes catalog with locally hosted painterly/photographic artwork
 * and Web Audio ambient synthesis parameters.
 */

export const SOUNDSCAPES = [
  {
    id: "midnight-rain",
    title: "Midnight Rain",
    subtitle: "Rainfall",
    imageSrc: "/images/soundscapes/midnight-rain.jpg",
    imageAlt: "Dark rainy bedroom window at night with raindrops and soft twilight bokeh",
    accentColor: "#B7A2E8",
    accentVar: "var(--lavender)",
    pastelClass: "pastel-card-lilac",
    frequency: 174,
    noiseMix: 0.038,
    filterHz: 460,
  },
  {
    id: "tranquil-pines",
    title: "Tranquil Pines",
    subtitle: "Forest ambience",
    imageSrc: "/images/soundscapes/tranquil-pines.jpg",
    imageAlt: "Mist-covered evergreen pine forest fading into pale sage atmospheric fog",
    accentColor: "#B5C9A7",
    accentVar: "var(--sage)",
    pastelClass: "pastel-card-mint",
    frequency: 220,
    noiseMix: 0.02,
    filterHz: 380,
  },
  {
    id: "warm-clay-dusk",
    title: "Warm Clay Dusk",
    subtitle: "Soft harmonies",
    imageSrc: "/images/soundscapes/warm-clay-dusk.jpg",
    imageAlt: "Distant mountain silhouettes layered through warm terracotta and dusty rose dusk",
    accentColor: "#D6A99B",
    accentVar: "var(--warm-clay)",
    pastelClass: "pastel-card-blush",
    frequency: 196,
    noiseMix: 0.012,
    filterHz: 340,
  },
];

export function getSoundscapeById(id) {
  return SOUNDSCAPES.find((item) => item.id === id) || null;
}
