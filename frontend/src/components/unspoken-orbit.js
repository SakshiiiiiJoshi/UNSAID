"use client";

import { useEffect, useRef, useState } from "react";
import { computeOrbitVisualConfig } from "@/lib/orbit-config";
import { useOptionalAuth } from "@/context/auth-context";

const ORBIT_SIZE_CLASSES = {
  hero: "w-[clamp(270px,84vw,320px)] sm:w-[clamp(420px,36vw,500px)] aspect-[16/11]",
  compact: "w-[clamp(220px,54vw,290px)] aspect-[16/11]",
  mini: "w-20 sm:w-24 aspect-[16/11]",
};

function clamp(val, min, max) {
  return Math.max(min, Math.min(max, val));
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function smoothstep(edge0, edge1, x) {
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

/**
 * Generates deterministic 3D cortical hemisphere surface points, sculpted fold curves,
 * and continuous 3D light-thread strands around the brain core.
 */
function buildSculptureGeometry() {
  // 1. 3D Sculpted Brain Lobes (points with normals & hemisphere side)
  const brainPoints = [];
  const foldPaths = [];

  for (const side of [-1, 1]) {
    // Parametric surface shell for volumetric shading & depth sort
    const rings = 10;
    const segs = 14;
    for (let i = 0; i <= rings; i++) {
      const u = (i / rings) * Math.PI; // 0..pi top-to-bottom / front-to-back
      for (let j = 0; j < segs; j++) {
        const v = (j / segs) * Math.PI * 2;
        // Hemisphere offset: medial wall stays flattened near x = side * 0.025
        let lx = Math.sin(u) * Math.cos(v);
        if (side < 0 && lx > 0) lx *= 0.14;
        if (side > 0 && lx < 0) lx *= 0.14;

        let ly = Math.cos(u);
        let lz = Math.sin(u) * Math.sin(v);

        // Organic cortical silhouette shaping (frontal taper, temporal fullness, base tuck)
        const lobeScaleX = 0.24;
        const lobeScaleY = 0.22 * (1 - 0.14 * Math.max(0, -ly));
        const lobeScaleZ = 0.30 * (1 + 0.08 * Math.sin(u));
        const ridgeBump =
          1 +
          0.065 * Math.sin(v * 5 + side * 0.7) * Math.sin(u * 4) +
          0.035 * Math.cos(u * 7);

        const px = side * 0.026 + lx * lobeScaleX * ridgeBump;
        const py = ly * lobeScaleY * ridgeBump - 0.02;
        const pz = lz * lobeScaleZ * ridgeBump;

        // Approximate outward normal
        const nLen = Math.hypot(lx, ly, lz) || 1;
        brainPoints.push({
          x: px,
          y: py,
          z: pz,
          nx: lx / nLen,
          ny: ly / nLen,
          nz: lz / nLen,
          side,
          isSynapse: (i + j) % 19 === 0,
        });
      }
    }

    // 2. Sculpted 3D Sulci/Gyri Cortical Fold Ribbons hugging each hemisphere
    const foldConfigs = [
      { uStart: 0.32, uEnd: 2.35, vBase: side > 0 ? 0.45 : 2.68, wobble: 0.38 },
      { uStart: 0.45, uEnd: 2.55, vBase: side > 0 ? 1.15 : 2.0, wobble: 0.42 },
      { uStart: 0.55, uEnd: 2.45, vBase: side > 0 ? -0.45 : 3.58, wobble: 0.34 },
      { uStart: 0.7, uEnd: 2.3, vBase: side > 0 ? 1.95 : 1.2, wobble: 0.36 },
      { uStart: 0.42, uEnd: 2.15, vBase: side > 0 ? -1.15 : 4.25, wobble: 0.3 },
    ];

    for (const fc of foldConfigs) {
      const pts = [];
      const steps = 24;
      for (let s = 0; s <= steps; s++) {
        const t = s / steps;
        const u = lerp(fc.uStart, fc.uEnd, t);
        const v = fc.vBase + Math.sin(t * Math.PI * 2.6) * fc.wobble;
        let lx = Math.sin(u) * Math.cos(v);
        if (side < 0 && lx > 0) lx *= 0.16;
        if (side > 0 && lx < 0) lx *= 0.16;
        const ly = Math.cos(u);
        const lz = Math.sin(u) * Math.sin(v);
        const px = side * 0.026 + lx * 0.252;
        const py = ly * 0.228 * (1 - 0.14 * Math.max(0, -ly)) - 0.02;
        const pz = lz * 0.312 * (1 + 0.08 * Math.sin(u));
        pts.push({ x: px, y: py, z: pz });
      }
      foldPaths.push(pts);
    }
  }

  // 3. 5 Continuous 3D Tangled Light Threads weaving around the 3D Brain
  const strands = [
    { id: "core-ribbon", rx: 0.54, ry: 0.42, rz: 0.54, fx: 2.0, fy: 3.0, fz: 2.0, phase: 0.2, width: 2.1, primary: true, solvedY: 0 },
    { id: "crown-loop", rx: 0.62, ry: 0.48, rz: 0.48, fx: 3.0, fy: 2.0, fz: 3.0, phase: 1.5, width: 1.65, primary: false, solvedY: -0.07 },
    { id: "lower-arc", rx: 0.48, ry: 0.44, rz: 0.60, fx: 2.0, fy: 4.0, fz: 3.0, phase: 2.8, width: 1.7, primary: true, solvedY: 0.07 },
    { id: "helix-veil", rx: 0.58, ry: 0.36, rz: 0.52, fx: 4.0, fy: 3.0, fz: 2.0, phase: 4.1, width: 1.35, primary: false, solvedY: -0.13 },
    { id: "outer-orbit", rx: 0.66, ry: 0.50, rz: 0.58, fx: 3.0, fy: 3.0, fz: 4.0, phase: 5.2, width: 1.4, primary: true, solvedY: 0.13 },
  ];

  return { brainPoints, foldPaths, strands };
}

const SCULPTURE_GEO = buildSculptureGeometry();

/**
 * UnspokenOrbit — Real-time 3D perspective sculpture of a translucent cortical brain
 * wrapped in luminous 3D light threads that smoothly untangle ("solve") on hover.
 */
export function UnspokenOrbit({
  mode = "auto",
  state = "idle",
  size = "hero",
  reduceMotion = false,
  theme,
  className = "",
}) {
  const auth = useOptionalAuth();
  const activeTheme = theme || auth?.colorTheme || "pastel";
  const canvasRef = useRef(null);
  const wrapRef = useRef(null);
  const [osReduced, setOsReduced] = useState(false);
  const [isHovered, setIsHovered] = useState(false);

  const animStateRef = useRef({
    solveProgress: 0,
    targetSolve: 0,
    pointerX: 0,
    pointerY: 0,
    targetPointerX: 0,
    targetPointerY: 0,
    time: 0,
  });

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
  const isInteractive = size !== "mini";
  const { palette, stateProfile } = computeOrbitVisualConfig(mode, state);
  const sizeClass = ORBIT_SIZE_CLASSES[size] || ORBIT_SIZE_CLASSES.hero;

  useEffect(() => {
    animStateRef.current.targetSolve = isHovered ? 1 : 0;
  }, [isHovered]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const wrap = wrapRef.current;
    if (!canvas || !wrap) return undefined;

    let rafId = null;
    let lastTs = typeof performance !== "undefined" ? performance.now() : 0;

    const resizeCanvas = () => {
      const rect = wrap.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(80, Math.round(rect.width));
      const h = Math.max(60, Math.round(rect.height));
      if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
        canvas.width = w * dpr;
        canvas.height = h * dpr;
      }
      return { w, h, dpr };
    };

    const drawFrame = (now) => {
      const dt = Math.min(0.05, Math.max(0.001, (now - lastTs) / 1000));
      lastTs = now;

      const anim = animStateRef.current;
      if (allowMotion) {
        const speedMul = state === "processing" ? 1.65 : state === "typing" ? 1.25 : 1;
        anim.time += dt * speedMul;
        anim.solveProgress = lerp(anim.solveProgress, anim.targetSolve, 1 - Math.exp(-dt * 4.5));
        anim.pointerX = lerp(anim.pointerX, anim.targetPointerX, 1 - Math.exp(-dt * 6));
        anim.pointerY = lerp(anim.pointerY, anim.targetPointerY, 1 - Math.exp(-dt * 6));
      } else {
        anim.solveProgress = anim.targetSolve;
        anim.pointerX = 0;
        anim.pointerY = 0;
      }

      const { w, h, dpr } = resizeCanvas();
      const ctx = canvas.getContext("2d");
      if (!ctx) return;

      ctx.save();
      ctx.scale(dpr, dpr);
      ctx.clearRect(0, 0, w, h);

      const cx = w * 0.5;
      const cy = h * 0.5;
      const unit = Math.min(w * 0.42, h * 0.58);
      const focal = 3.6;

      const rotY = Math.sin(anim.time * 0.28) * 0.36 + anim.pointerX * 0.45;
      const rotX = 0.2 + Math.cos(anim.time * 0.22) * 0.08 + anim.pointerY * 0.3;
      const cosY = Math.cos(rotY);
      const sinY = Math.sin(rotY);
      const cosX = Math.cos(rotX);
      const sinX = Math.sin(rotX);

      const project = (x, y, z) => {
        const x1 = x * cosY - z * sinY;
        const z1 = x * sinY + z * cosY;
        const y2 = y * cosX - z1 * sinX;
        const z2 = y * sinX + z1 * cosX;
        const scale = focal / (focal + z2);
        return {
          sx: cx + x1 * unit * scale,
          sy: cy + y2 * unit * scale,
          z: z2,
          scale,
        };
      };

      const sProg = anim.solveProgress;
      const activePrimary = sProg > 0.35 ? palette.solvedTint : palette.primary;

      // Soft completely unclipped central glow (radius capped safely inside canvas bounds)
      const glowR = Math.min(w, h) * 0.46;
      const aura = ctx.createRadialGradient(cx, cy, glowR * 0.05, cx, cy, glowR);
      aura.addColorStop(0, sProg > 0.35 ? "rgba(191, 234, 212, 0.24)" : palette.bloom);
      aura.addColorStop(0.55, palette.champagneBloom);
      aura.addColorStop(1, "rgba(18, 18, 22, 0)");
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, w, h);

      // Build depth-sorted renderables (brain back shell + folds + 3D thread segments)
      const drawQueue = [];

      // A) 3D Thread Segments across 5 continuous left-to-right curves
      const segCount = size === "mini" ? 48 : 96;
      for (const strand of SCULPTURE_GEO.strands) {
        const pts = [];
        for (let i = 0; i <= segCount; i++) {
          const u = i / segCount;
          // Lead-in/out span safely across [-1.55 .. 1.55] and fade cleanly at edges
          const xBase = lerp(-1.55, 1.55, u);
          const env = Math.pow(Math.sin(smoothstep(0.08, 0.92, u) * Math.PI), 1.65);
          const tangleAmp = (1 - sProg * 0.88) * env;

          const angle = u * Math.PI * 2;
          const drift = anim.time * 0.32;
          const knotX =
            xBase +
            Math.sin(angle * strand.fx + strand.phase + drift * 0.5) * strand.rx * 0.42 * tangleAmp;
          const knotY =
            Math.sin(angle * strand.fy + strand.phase + drift * 0.4) * strand.ry * tangleAmp +
            sProg * strand.solvedY * env * 0.8 +
            sProg * Math.sin(u * Math.PI * 3 + drift) * 0.025 * env;
          const knotZ =
            Math.cos(angle * strand.fz + strand.phase + drift * 0.6) * strand.rz * tangleAmp;

          // Keep lead-in/lead-out points unrotated along X edges so thread enters straight horizontally
          const edgeBlend = smoothstep(0.05, 0.28, u) * (1 - smoothstep(0.72, 0.95, u));
          const pRot = project(knotX, knotY, knotZ);
          const flatX = cx + xBase * (w * 0.31);
          const flatY = cy + knotY * unit;

          const sx = lerp(flatX, pRot.sx, edgeBlend);
          const sy = lerp(flatY, pRot.sy, edgeBlend);
          const z = lerp(0, pRot.z, edgeBlend);
          const edgeAlpha = smoothstep(0.01, 0.14, u) * (1 - smoothstep(0.86, 0.99, u));

          pts.push({ sx, sy, z, edgeAlpha });
        }

        const strandColor = strand.primary ? activePrimary : palette.champagne;
        for (let i = 0; i < pts.length - 1; i++) {
          const p0 = pts[i];
          const p1 = pts[i + 1];
          const avgZ = (p0.z + p1.z) * 0.5;
          const alpha = Math.min(p0.edgeAlpha, p1.edgeAlpha);
          if (alpha <= 0.01) continue;
          drawQueue.push({
            z: avgZ,
            kind: "thread",
            p0,
            p1,
            alpha,
            width: strand.width * (size === "mini" ? 0.65 : 1),
            color: strandColor,
          });
        }
      }

      // B) 3D Sculpted Brain Core Volumetric Particles + Fresnel Rim
      const brainCoreZ = project(0, 0, 0).z;
      const brainCenter = project(0, -0.01, 0);
      const brainRadiusPx = unit * 0.295;

      // Soft translucent 3D core vessel sits at brainCoreZ so back strands draw behind it and front strands cross in front!
      drawQueue.push({
        z: brainCoreZ + 0.02,
        kind: "brainVessel",
        cx: brainCenter.sx,
        cy: brainCenter.sy,
        r: brainRadiusPx,
      });

      for (const bp of SCULPTURE_GEO.brainPoints) {
        const p = project(bp.x, bp.y, bp.z);
        // Rotate normal for directional 3D Fresnel lighting
        const nx1 = bp.nx * cosY - bp.nz * sinY;
        const nz1 = bp.nx * sinY + bp.nz * cosY;
        const ny2 = bp.ny * cosX - nz1 * sinX;
        const nz2 = bp.ny * sinX + nz1 * cosX;

        const viewDot = Math.max(0, -nz2); // facing camera
        const lightDot = clamp((-nx1 * 0.55 - ny2 * 0.65 - nz2 * 0.52), 0, 1);
        const fresnel = Math.pow(1 - viewDot, 1.8);

        drawQueue.push({
          z: p.z,
          kind: "brainNode",
          sx: p.sx,
          sy: p.sy,
          scale: p.scale,
          light: lightDot,
          fresnel,
          isSynapse: bp.isSynapse,
          facingCamera: nz2 < 0.22,
        });
      }

      // C) 3D Cortical Fold Ribbons hugging the Brain Surface
      for (const fold of SCULPTURE_GEO.foldPaths) {
        for (let i = 0; i < fold.length - 1; i++) {
          const p0 = project(fold[i].x, fold[i].y, fold[i].z);
          const p1 = project(fold[i + 1].x, fold[i + 1].y, fold[i + 1].z);
          const avgZ = (p0.z + p1.z) * 0.5;
          if (avgZ > brainCoreZ + 0.14) continue; // cull hidden rear folds cleanly
          drawQueue.push({
            z: avgZ,
            kind: "brainFold",
            p0,
            p1,
            depthFade: clamp(1 - (avgZ - brainCoreZ + 0.28) * 1.4, 0.22, 0.95),
          });
        }
      }

      // Sort back-to-front (largest positive z = farthest away drawn first!)
      drawQueue.sort((a, b) => b.z - a.z);

      for (const item of drawQueue) {
        if (item.kind === "brainVessel") {
          // Subtle 3D glass shadow sphere anchoring left/right hemispheres together
          const vg = ctx.createRadialGradient(
            item.cx - item.r * 0.28,
            item.cy - item.r * 0.3,
            item.r * 0.08,
            item.cx,
            item.cy,
            item.r * 1.05
          );
          vg.addColorStop(0, "rgba(235, 224, 255, 0.13)");
          vg.addColorStop(0.55, "rgba(38, 30, 56, 0.56)");
          vg.addColorStop(1, "rgba(15, 13, 24, 0.0)");
          ctx.fillStyle = vg;
          ctx.beginPath();
          ctx.arc(item.cx, item.cy, item.r * 1.05, 0, Math.PI * 2);
          ctx.fill();
        } else if (item.kind === "brainNode") {
          if (!item.facingCamera) continue;
          const nodeR = (item.isSynapse ? 2.4 : 1.75) * item.scale * (size === "mini" ? 0.55 : 1);
          const alpha = item.isSynapse
            ? 0.55 + sProg * 0.35
            : clamp(0.14 + item.fresnel * 0.42 + item.light * 0.24, 0.08, 0.72);
          ctx.fillStyle = item.isSynapse ? "#FFFFFF" : activePrimary;
          ctx.globalAlpha = alpha * stateProfile.rimOpacity;
          ctx.beginPath();
          ctx.arc(item.sx, item.sy, nodeR, 0, Math.PI * 2);
          ctx.fill();
          ctx.globalAlpha = 1;
        } else if (item.kind === "brainFold") {
          ctx.strokeStyle = activePrimary;
          ctx.globalAlpha = item.depthFade * (0.48 + sProg * 0.28);
          ctx.lineWidth = (size === "mini" ? 0.85 : 1.45) * item.p0.scale;
          ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(item.p0.sx, item.p0.sy);
          ctx.lineTo(item.p1.sx, item.p1.sy);
          ctx.stroke();
          ctx.globalAlpha = 1;
        } else if (item.kind === "thread") {
          const depthFactor = clamp(1 - item.p0.z * 0.42, 0.36, 1.15);
          // Volumetric outer glow stroke
          ctx.strokeStyle = item.color;
          ctx.globalAlpha = item.alpha * depthFactor * 0.24 * stateProfile.ringIntensity;
          ctx.lineWidth = item.width * 3.4;
          ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(item.p0.sx, item.p0.sy);
          ctx.lineTo(item.p1.sx, item.p1.sy);
          ctx.stroke();

          // Crisp hot inner 3D filament
          ctx.strokeStyle = item.p0.z < 0.05 ? "#FAF6FF" : item.color;
          ctx.globalAlpha = item.alpha * depthFactor * 0.88 * stateProfile.ringIntensity;
          ctx.lineWidth = item.width * clamp(depthFactor, 0.7, 1.15);
          ctx.beginPath();
          ctx.moveTo(item.p0.sx, item.p0.sy);
          ctx.lineTo(item.p1.sx, item.p1.sy);
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
      }

      ctx.restore();
    };

    const tick = (now) => {
      drawFrame(now);
      if (allowMotion) {
        rafId = window.requestAnimationFrame(tick);
      }
    };

    drawFrame(typeof performance !== "undefined" ? performance.now() : 0);
    if (allowMotion) {
      rafId = window.requestAnimationFrame(tick);
    }

    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => drawFrame(performance.now())) : null;
    if (ro) ro.observe(wrap);

    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      if (ro) ro.disconnect();
    };
  }, [allowMotion, palette, size, state, stateProfile, isHovered]);

  const handlePointerMove = (e) => {
    if (!allowMotion || !isInteractive) return;
    const rect = e.currentTarget.getBoundingClientRect();
    animStateRef.current.targetPointerX = ((e.clientX - rect.left) / Math.max(rect.width, 1) - 0.5) * 2;
    animStateRef.current.targetPointerY = ((e.clientY - rect.top) / Math.max(rect.height, 1) - 0.5) * 2;
  };

  const handlePointerLeave = () => {
    setIsHovered(false);
    animStateRef.current.targetPointerX = 0;
    animStateRef.current.targetPointerY = 0;
  };

  return (
    <div
      ref={wrapRef}
      data-testid="unspoken-orbit"
      data-orbit-mode={mode}
      data-orbit-state={state}
      data-orbit-size={size}
      data-orbit-theme={activeTheme}
      data-orbit-core="brain"
      data-orbit-solved={isHovered ? "true" : "false"}
      data-reduced-motion={allowMotion ? "false" : "true"}
      aria-hidden="true"
      onMouseEnter={isInteractive ? () => setIsHovered(true) : undefined}
      onMouseMove={handlePointerMove}
      onMouseLeave={isInteractive ? handlePointerLeave : undefined}
      className={`relative mx-auto flex max-w-full items-center justify-center overflow-x-clip select-none ${
        isInteractive ? "cursor-pointer" : ""
      } ${sizeClass} ${className}`}
    >
      <canvas
        ref={canvasRef}
        className="pointer-events-none block h-full w-full"
      />
    </div>
  );
}
