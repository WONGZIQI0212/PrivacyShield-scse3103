import type { Box, Mask } from "./types";
/** vw/vh = oriented original frame size; cw/ch = displayed container (CSS px). Video uses object-fit:contain. */
export interface Stage {
  vw: number;
  vh: number;
  cw: number;
  ch: number;
}
export const fit = (s: Stage) => {
  const scale = Math.min(s.cw / s.vw, s.ch / s.vh);
  return {
    scale,
    ox: (s.cw - s.vw * scale) / 2,
    oy: (s.ch - s.vh * scale) / 2,
  };
};
export const toDisplay = (b: Box, s: Stage): Box => {
  const f = fit(s);
  return {
    x: b.x * f.scale + f.ox,
    y: b.y * f.scale + f.oy,
    width: b.width * f.scale,
    height: b.height * f.scale,
  };
};
export const clipBox = (b: Box, vw: number, vh: number): Box => {
  const width = Math.min(Math.max(1, Math.round(b.width)), vw),
    height = Math.min(Math.max(1, Math.round(b.height)), vh);
  return {
    width,
    height,
    x: Math.min(Math.max(0, Math.round(b.x)), vw - width),
    y: Math.min(Math.max(0, Math.round(b.y)), vh - height),
  };
};
/** display rect (letterbox offset removed, divided by scale) -> integer original pixels, clipped */
export const toOriginal = (b: Box, s: Stage): Box => {
  const f = fit(s);
  return clipBox(
    {
      x: (b.x - f.ox) / f.scale,
      y: (b.y - f.oy) / f.scale,
      width: b.width / f.scale,
      height: b.height / f.scale,
    },
    s.vw,
    s.vh,
  );
};
/** linear interpolation between keyframes; one keyframe = stationary; null outside [start,end) */
export function boxAt(m: Mask, t: number): Box | null {
  if (t < m.start_ms || t >= m.end_ms || !m.keyframes.length) return null;
  const k = m.keyframes;
  if (k.length === 1 || t <= k[0].time_ms) return k[0].box;
  const l = k[k.length - 1];
  if (t >= l.time_ms) return l.box;
  const i = k.findIndex((q) => q.time_ms > t),
    a = k[i - 1],
    b = k[i],
    f = (t - a.time_ms) / (b.time_ms - a.time_ms);
  const L = (p: number, q: number) => Math.round(p + (q - p) * f);
  return {
    x: L(a.box.x, b.box.x),
    y: L(a.box.y, b.box.y),
    width: L(a.box.width, b.box.width),
    height: L(a.box.height, b.box.height),
  };
}
/** edit the box at time t: stationary masks change their only keyframe, moving masks get/replace a keyframe at t */
export function setBoxAt(m: Mask, t: number, box: Box): Mask {
  if (m.keyframes.length <= 1)
    return {
      ...m,
      keyframes: [
        { time_ms: m.keyframes[0]?.time_ms ?? m.start_ms, box, source: "user" },
      ],
      review_status: "edited",
    };
  const T = Math.min(Math.max(t, m.start_ms), m.end_ms - 1);
  return {
    ...m,
    review_status: "edited",
    keyframes: [
      ...m.keyframes.filter((k) => k.time_ms !== T),
      { time_ms: T, box, source: "user" as const },
    ].sort((a, b) => a.time_ms - b.time_ms),
  };
}
