"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import { motion } from "motion/react";
import { Headphones, Minimize2, Pause, Play, Volume2, VolumeX, X } from "lucide-react";
import { createAmbientEngine } from "@/lib/ambient-audio";
import { SOUNDSCAPES, getSoundscapeById } from "@/lib/soundscapes-config";

export function Soundscapes({ reduceMotion = false }) {
  const [selectedId, setSelectedId] = useState(null);
  const [expandedId, setExpandedId] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [volume, setVolume] = useState(0.55);
  const [muted, setMuted] = useState(false);
  const [osReduced, setOsReduced] = useState(false);
  const engineRef = useRef(null);

  const selectedItem = getSoundscapeById(selectedId);
  const expandedItem = getSoundscapeById(expandedId);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return undefined;
    }
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setOsReduced(mq.matches);
    const handler = (event) => setOsReduced(event.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  const allowMotion = !reduceMotion && !osReduced;

  const stopAudioEngine = () => {
    if (engineRef.current) {
      engineRef.current.stop();
      engineRef.current = null;
    }
  };

  useEffect(() => {
    return () => {
      stopAudioEngine();
    };
  }, []);

  useEffect(() => {
    if (engineRef.current) {
      engineRef.current.setVolume(volume);
      engineRef.current.setMuted(muted);
    }
  }, [muted, volume]);

  const startSoundscape = async (item) => {
    stopAudioEngine();
    setSelectedId(item.id);
    try {
      const engine = await createAmbientEngine(item.id, { volume, muted });
      engineRef.current = engine;
      setIsPlaying(Boolean(engine));
    } catch {
      setIsPlaying(false);
    }
  };

  const handleTogglePlay = async (item) => {
    if (selectedId === item.id && engineRef.current) {
      if (isPlaying) {
        await engineRef.current.pause();
        setIsPlaying(false);
      } else {
        await engineRef.current.resume();
        setIsPlaying(true);
      }
      return;
    }
    await startSoundscape(item);
  };

  const handleOpenExpanded = async (item) => {
    setExpandedId(item.id);
    if (selectedId !== item.id || !engineRef.current) {
      await startSoundscape(item);
    } else if (!isPlaying) {
      await engineRef.current.resume();
      setIsPlaying(true);
    }
  };

  const handleCollapseExpanded = () => {
    setExpandedId(null);
  };

  const handleStopAndClose = () => {
    stopAudioEngine();
    setIsPlaying(false);
    setSelectedId(null);
    setExpandedId(null);
  };

  return (
    <section aria-labelledby="soundscapes-heading" className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2
            id="soundscapes-heading"
            className="text-xl font-medium tracking-[-0.01em] text-[var(--foreground)] sm:text-[22px]"
          >
            Soundscapes
          </h2>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            A little space from the noise.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {expandedItem ? (
            <button
              type="button"
              onClick={handleCollapseExpanded}
              className="inline-flex items-center gap-1.5 text-sm text-[var(--text-secondary)] hover:text-[var(--foreground)]"
            >
              <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
              All soundscapes
            </button>
          ) : (
            <Headphones className="mt-1 h-4 w-4 shrink-0 text-[var(--text-muted)]" aria-hidden="true" />
          )}
        </div>
      </div>

      {/* EXPANDED CINEMATIC LISTENING VIEW */}
      {expandedItem ? (
        <motion.div
          key={expandedItem.id}
          initial={allowMotion ? { opacity: 0.7, scale: 0.985 } : false}
          animate={{ opacity: 1, scale: 1 }}
          transition={allowMotion ? { duration: 0.4, ease: [0.22, 1, 0.36, 1] } : { duration: 0 }}
          data-testid="soundscape-expanded-view"
          className="grid gap-8 sm:grid-cols-[minmax(0,360px)_1fr] sm:items-center"
        >
          <div className="relative aspect-[3/4] w-full overflow-hidden rounded-[var(--radius-lg)] bg-[#17161E] shadow-[var(--shadow-ambient)]">
            <Image
              src={expandedItem.imageSrc}
              alt={expandedItem.imageAlt}
              fill
              sizes="(max-width: 640px) 100vw, 360px"
              unoptimized
              className="object-cover"
            />
            <span
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#121216]/50 via-transparent to-transparent"
            />
          </div>

          <div className="space-y-6">
            <div>
              <p
                className="editorial-eyebrow"
                style={{ color: expandedItem.accentVar || expandedItem.accentColor }}
              >
                {selectedId === expandedItem.id && isPlaying ? "Now playing" : "Paused"}
              </p>
              <h3 className="mt-1.5 font-editorial text-4xl font-normal text-[var(--foreground)] sm:text-5xl">
                {expandedItem.title}
              </h3>
              <p className="mt-1.5 text-sm text-[var(--text-secondary)]">
                {expandedItem.subtitle}
              </p>
            </div>

            {/* Playback & Volume Controls */}
            <div className="flex flex-wrap items-center gap-4 border-t border-b border-[var(--border-hairline)] py-4">
              <button
                type="button"
                onClick={() => handleTogglePlay(expandedItem)}
                aria-pressed={selectedId === expandedItem.id && isPlaying}
                aria-label={
                  selectedId === expandedItem.id && isPlaying
                    ? `Pause ${expandedItem.title}`
                    : `Play ${expandedItem.title}`
                }
                style={{
                  borderColor: expandedItem.accentVar || expandedItem.accentColor,
                  color: expandedItem.accentVar || expandedItem.accentColor,
                }}
                className="inline-flex h-11 w-11 items-center justify-center rounded-full border transition-colors hover:bg-[var(--surface-hover)]"
              >
                {selectedId === expandedItem.id && isPlaying ? (
                  <Pause className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Play className="h-4 w-4 translate-x-[0.5px]" aria-hidden="true" />
                )}
              </button>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setMuted((prev) => !prev)}
                  aria-label={muted ? "Unmute soundscape" : "Mute soundscape"}
                  className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-sm)] text-[var(--text-secondary)] hover:text-[var(--foreground)]"
                >
                  {muted || volume === 0 ? (
                    <VolumeX className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Volume2 className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
                <label htmlFor="expanded-soundscape-volume" className="sr-only">
                  Soundscape volume
                </label>
                <input
                  id="expanded-soundscape-volume"
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={muted ? 0 : volume}
                  onChange={(e) => {
                    const next = Number(e.target.value);
                    setVolume(next);
                    if (next > 0 && muted) setMuted(false);
                  }}
                  className="h-1.5 w-28 cursor-pointer accent-[var(--lavender)]"
                />
              </div>

              <button
                type="button"
                onClick={handleStopAndClose}
                aria-label="Stop soundscape and close"
                className="ml-auto inline-flex items-center gap-1 text-sm text-[var(--text-secondary)] hover:text-[var(--foreground)]"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Stop
              </button>
            </div>

            {/* Seamless Switch Between Landscapes */}
            <div className="space-y-2">
              <p className="text-xs font-medium uppercase tracking-[0.1em] text-[var(--text-secondary)]">
                Switch atmosphere
              </p>
              <div className="flex flex-wrap gap-2.5">
                {SOUNDSCAPES.map((item) => {
                  const active = item.id === expandedItem.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleOpenExpanded(item)}
                      aria-current={active ? "true" : undefined}
                      aria-pressed={active}
                      className="pastel-option-pill cursor-pointer text-sm"
                    >
                      {item.title}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </motion.div>
      ) : (
        /* THREE-COLUMN IMAGE GALLERY */
        <div className="grid grid-cols-1 gap-7 sm:grid-cols-3 sm:gap-5">
          {SOUNDSCAPES.map((item) => {
            const isSelected = selectedId === item.id;
            const activePlaying = isSelected && isPlaying;

            return (
              <div key={item.id} className="group space-y-3">
                <button
                  type="button"
                  onClick={() => handleOpenExpanded(item)}
                  aria-label={`Open and play ${item.title} — ${item.subtitle}`}
                  className="relative block aspect-[3/4] w-full overflow-hidden rounded-[var(--radius-md)] bg-[#17161E] text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--focus-ring)]"
                >
                  <Image
                    src={item.imageSrc}
                    alt={item.imageAlt}
                    fill
                    sizes="(max-width: 640px) 100vw, 33vw"
                    unoptimized
                    className={`object-cover ${
                      allowMotion ? "transition-transform duration-700 ease-out group-hover:scale-[1.02]" : ""
                    }`}
                  />
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-[#121216]/55 to-transparent"
                  />
                </button>

                <div
                  className={`pastel-soundscape-strip ${item.pastelClass || ""} flex items-center justify-between gap-3`}
                >
                  <div>
                    <p className="pastel-card-title text-[15px] font-medium leading-snug text-[var(--foreground)]">
                      {item.title}
                    </p>
                    <p className="pastel-card-sub text-[13px] text-[var(--text-secondary)]">
                      {item.subtitle}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleTogglePlay(item)}
                    aria-pressed={activePlaying}
                    aria-label={`${activePlaying ? "Pause" : "Play"} ${item.title}`}
                    style={{
                      borderColor: item.accentVar || item.accentColor,
                      color: item.accentVar || item.accentColor,
                    }}
                    className="pastel-card-play inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border bg-transparent transition-colors hover:bg-[var(--surface-hover)]"
                  >
                    {activePlaying ? (
                      <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <Play className="h-3.5 w-3.5 translate-x-[0.5px]" aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Compact Ambient Player shown below grid when minimized while still active */}
      {selectedItem && !expandedItem ? (
        <div
          role="region"
          aria-label="Soundscape player controls"
          className="flex flex-wrap items-center justify-between gap-4 border-t border-[var(--border-hairline)] pt-4"
        >
          <button
            type="button"
            onClick={() => setExpandedId(selectedItem.id)}
            className="flex items-center gap-3.5 text-left hover:opacity-85"
          >
            <span
              className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-[var(--surface-hover)]"
              style={{ color: selectedItem.accentVar || selectedItem.accentColor }}
              aria-hidden="true"
            >
              <Headphones className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-medium text-[var(--foreground)]">
                {selectedItem.title}
              </p>
              <p className="text-sm text-[var(--text-secondary)]" aria-live="polite">
                {isPlaying ? "Playing" : "Paused"} · Tap to expand
              </p>
            </div>
          </button>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setMuted((prev) => !prev)}
                aria-label={muted ? "Unmute soundscape" : "Mute soundscape"}
                className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-sm)] text-[var(--text-secondary)] hover:text-[var(--foreground)]"
              >
                {muted || volume === 0 ? (
                  <VolumeX className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Volume2 className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
              <label htmlFor="soundscape-volume" className="sr-only">
                Soundscape volume
              </label>
              <input
                id="soundscape-volume"
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={muted ? 0 : volume}
                onChange={(e) => {
                  const next = Number(e.target.value);
                  setVolume(next);
                  if (next > 0 && muted) setMuted(false);
                }}
                className="h-1.5 w-20 cursor-pointer accent-[var(--lavender)] sm:w-24"
              />
            </div>

            <button
              type="button"
              onClick={() => handleTogglePlay(selectedItem)}
              aria-pressed={isPlaying}
              aria-label={isPlaying ? `Pause ${selectedItem.title}` : `Play ${selectedItem.title}`}
              style={{
                borderColor: selectedItem.accentVar || selectedItem.accentColor,
                color: selectedItem.accentVar || selectedItem.accentColor,
              }}
              className="inline-flex h-9 w-9 items-center justify-center rounded-full border transition-colors hover:bg-[var(--surface-hover)]"
            >
              {isPlaying ? (
                <Pause className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <Play className="h-3.5 w-3.5 translate-x-[0.5px]" aria-hidden="true" />
              )}
            </button>

            <button
              type="button"
              onClick={handleStopAndClose}
              aria-label="Stop and close soundscape player"
              className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-sm)] text-[var(--text-muted)] hover:text-[var(--foreground)]"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
