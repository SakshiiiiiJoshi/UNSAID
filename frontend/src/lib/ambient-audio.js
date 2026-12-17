/**
 * Offline Warm Generative Web Audio Soundscape Engine
 *
 * Designed specifically to sound soothing, natural, and fatigue-free:
 * - Uses smooth Paul Kellet pink noise & Brownian noise instead of harsh white noise
 * - Uses pure sine waves + soft lowpass filtering + velvet envelopes (no harsh buzz oscillators)
 * - Uses gentle clickless fade-in/out on play, pause, switch, and unmount
 */

function createPinkNoiseBuffer(ctx, seconds = 4) {
  const length = Math.floor(ctx.sampleRate * seconds);
  const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
  const data = buffer.getChannelData(0);

  let b0 = 0;
  let b1 = 0;
  let b2 = 0;
  let b3 = 0;
  let b4 = 0;
  let b5 = 0;
  let b6 = 0;

  for (let i = 0; i < length; i += 1) {
    const white = Math.random() * 2 - 1;
    b0 = 0.99886 * b0 + white * 0.0555179;
    b1 = 0.99332 * b1 + white * 0.0750759;
    b2 = 0.96900 * b2 + white * 0.1538520;
    b3 = 0.86650 * b3 + white * 0.3104856;
    b4 = 0.55000 * b4 + white * 0.5329522;
    b5 = -0.7616 * b5 - white * 0.0168980;
    data[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.045;
    b6 = white * 0.115926;
  }

  return buffer;
}

function createBrownNoiseBuffer(ctx, seconds = 4) {
  const length = Math.floor(ctx.sampleRate * seconds);
  const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
  const data = buffer.getChannelData(0);

  let lastOut = 0;
  for (let i = 0; i < length; i += 1) {
    const white = Math.random() * 2 - 1;
    lastOut = (lastOut + 0.02 * white) / 1.02;
    data[i] = lastOut * 2.2;
  }
  return buffer;
}

function scheduleSoftNote(ctx, destination, freq, { attack = 0.08, decay = 2.6, gainPeak = 0.035, detune = 0 } = {}) {
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  osc.type = "sine";
  osc.frequency.setValueAtTime(freq, now);
  if (detune) {
    osc.detune.setValueAtTime(detune, now);
  }

  const env = ctx.createGain();
  env.gain.setValueAtTime(0.0001, now);
  env.gain.linearRampToValueAtTime(gainPeak, now + attack);
  env.gain.exponentialRampToValueAtTime(0.0001, now + attack + decay);

  osc.connect(env);
  env.connect(destination);

  osc.start(now);
  osc.stop(now + attack + decay + 0.08);
}

/**
 * Start a soothing generative ambient engine for the requested soundscape id.
 * Caller is responsible for calling `stop()` on switch or unmount.
 */
export async function createAmbientEngine(soundscapeId, { volume = 0.55, muted = false } = {}) {
  if (typeof window === "undefined") return null;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;

  const ctx = new AudioCtx();
  if (ctx.state === "suspended") {
    await ctx.resume();
  }

  const master = ctx.createGain();
  const lowpassBus = ctx.createBiquadFilter();
  lowpassBus.type = "lowpass";
  lowpassBus.frequency.value = 1150;
  lowpassBus.Q.value = 0.5;

  lowpassBus.connect(master);
  master.connect(ctx.destination);

  const computeTargetGain = (v, isMuted) => (isMuted ? 0 : Math.max(0, Math.min(1, v)) * 0.36);

  master.gain.setValueAtTime(0.0001, ctx.currentTime);
  master.gain.linearRampToValueAtTime(computeTargetGain(volume, muted), ctx.currentTime + 1.1);

  const stopCallbacks = [];
  const timers = [];

  if (soundscapeId === "midnight-rain") {
    // 1. Warm muffled rainfall body (filtered pink noise + slow swell LFO)
    const pink = ctx.createBufferSource();
    pink.buffer = createPinkNoiseBuffer(ctx, 5);
    pink.loop = true;

    const rainFilter = ctx.createBiquadFilter();
    rainFilter.type = "lowpass";
    rainFilter.frequency.value = 680;
    rainFilter.Q.value = 0.6;

    const rainGain = ctx.createGain();
    rainGain.gain.value = 0.42;

    const lfo = ctx.createOscillator();
    lfo.type = "sine";
    lfo.frequency.value = 0.08;
    const lfoGain = ctx.createGain();
    lfoGain.gain.value = 140;
    lfo.connect(lfoGain);
    lfoGain.connect(rainFilter.frequency);

    pink.connect(rainFilter);
    rainFilter.connect(rainGain);
    rainGain.connect(lowpassBus);
    pink.start();
    lfo.start();
    stopCallbacks.push(() => {
      pink.stop();
      lfo.stop();
    });

    // 2. Soft low sub-hearth pad (F3 + C4 pure sine warmth)
    for (const freq of [174.61, 261.63]) {
      const pad = ctx.createOscillator();
      pad.type = "sine";
      pad.frequency.value = freq;
      const g = ctx.createGain();
      g.gain.value = 0.032;
      pad.connect(g);
      g.connect(lowpassBus);
      pad.start();
      stopCallbacks.push(() => pad.stop());
    }

    // 3. Delicate sparse raindrop/felt-piano chimes (pentatonic)
    const drops = [349.23, 392.0, 440.0, 523.25, 587.33];
    const dropTimer = setInterval(() => {
      if (ctx.state !== "running") return;
      if (Math.random() < 0.7) {
        const note = drops[Math.floor(Math.random() * drops.length)];
        scheduleSoftNote(ctx, lowpassBus, note, {
          attack: 0.04,
          decay: 2.2,
          gainPeak: 0.022,
        });
      }
    }, 1800);
    timers.push(dropTimer);
  } else if (soundscapeId === "tranquil-pines") {
    // 1. Breathing pine-canopy wind (Brownian noise swept softly via bandpass LFO)
    const brown = ctx.createBufferSource();
    brown.buffer = createBrownNoiseBuffer(ctx, 5);
    brown.loop = true;

    const windFilter = ctx.createBiquadFilter();
    windFilter.type = "bandpass";
    windFilter.frequency.value = 340;
    windFilter.Q.value = 0.85;

    const windGain = ctx.createGain();
    windGain.gain.value = 0.34;

    const lfo = ctx.createOscillator();
    lfo.type = "sine";
    lfo.frequency.value = 0.055;
    const lfoAmt = ctx.createGain();
    lfoAmt.gain.value = 150;
    lfo.connect(lfoAmt);
    lfoAmt.connect(windFilter.frequency);

    brown.connect(windFilter);
    windFilter.connect(windGain);
    windGain.connect(lowpassBus);
    brown.start();
    lfo.start();
    stopCallbacks.push(() => {
      brown.stop();
      lfo.stop();
    });

    // 2. Grounding open-fifth sine drone (G2 + D3 + G3)
    for (const [freq, amp] of [
      [98.0, 0.04],
      [146.83, 0.035],
      [196.0, 0.025],
    ]) {
      const osc = ctx.createOscillator();
      osc.type = "sine";
      osc.frequency.value = freq;
      const g = ctx.createGain();
      g.gain.value = amp;
      osc.connect(g);
      g.connect(lowpassBus);
      osc.start();
      stopCallbacks.push(() => osc.stop());
    }

    // 3. Soft wooden wind-chime / harmonic notes (G major pentatonic)
    const chimes = [293.66, 329.63, 392.0, 440.0, 493.88, 587.33];
    const chimeTimer = setInterval(() => {
      if (ctx.state !== "running") return;
      const note = chimes[Math.floor(Math.random() * chimes.length)];
      scheduleSoftNote(ctx, lowpassBus, note, {
        attack: 0.14,
        decay: 3.4,
        gainPeak: 0.026,
      });
    }, 3100);
    timers.push(chimeTimer);
  } else {
    // Warm Clay Dusk: Slow breathing velvet ambient chord progression (Ebmaj9 -> Cm9 -> Abmaj7 -> Bb6)
    const air = ctx.createBufferSource();
    air.buffer = createPinkNoiseBuffer(ctx, 4);
    air.loop = true;

    const airFilter = ctx.createBiquadFilter();
    airFilter.type = "lowpass";
    airFilter.frequency.value = 320;
    const airGain = ctx.createGain();
    airGain.gain.value = 0.08;
    air.connect(airFilter);
    airFilter.connect(airGain);
    airGain.connect(lowpassBus);
    air.start();
    stopCallbacks.push(() => air.stop());

    const progression = [
      [155.56, 233.08, 293.66, 392.0], // Eb maj9
      [130.81, 196.0, 293.66, 311.13], // C min9
      [103.83, 155.56, 196.0, 261.63], // Ab maj7
      [116.54, 174.61, 196.0, 293.66], // Bb 6
    ];

    let stepIdx = 0;
    const playWarmChord = () => {
      if (ctx.state !== "running") return;
      const chord = progression[stepIdx % progression.length];
      stepIdx += 1;
      for (const freq of chord) {
        // Gentle detuned pair creates soothing lush chorus warmth
        scheduleSoftNote(ctx, lowpassBus, freq, {
          attack: 2.6,
          decay: 6.4,
          gainPeak: 0.032,
          detune: -3,
        });
        scheduleSoftNote(ctx, lowpassBus, freq, {
          attack: 2.8,
          decay: 6.2,
          gainPeak: 0.026,
          detune: 3,
        });
      }
    };

    playWarmChord();
    const chordTimer = setInterval(playWarmChord, 7400);
    timers.push(chordTimer);
  }

  let currentVol = volume;
  let currentMuted = muted;

  return {
    setVolume(nextVolume) {
      currentVol = nextVolume;
      master.gain.setTargetAtTime(computeTargetGain(currentVol, currentMuted), ctx.currentTime, 0.08);
    },
    setMuted(nextMuted) {
      currentMuted = nextMuted;
      master.gain.setTargetAtTime(computeTargetGain(currentVol, currentMuted), ctx.currentTime, 0.08);
    },
    async pause() {
      master.gain.setTargetAtTime(0.0001, ctx.currentTime, 0.1);
      await new Promise((r) => setTimeout(r, 180));
      if (ctx.state === "running") {
        await ctx.suspend().catch(() => {});
      }
    },
    async resume() {
      if (ctx.state === "suspended") {
        await ctx.resume().catch(() => {});
      }
      master.gain.setTargetAtTime(computeTargetGain(currentVol, currentMuted), ctx.currentTime, 0.25);
    },
    stop() {
      for (const t of timers) {
        clearInterval(t);
      }
      for (const fn of stopCallbacks) {
        try {
          fn();
        } catch {
          // Ignore already stopped oscillators/buffers.
        }
      }
      try {
        ctx.close();
      } catch {
        // Ignore already closed AudioContext.
      }
    },
  };
}
