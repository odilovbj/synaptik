/** One object describes the whole picture. Scroll changes these numbers; the 3D world and the page only read them. */
export const show = {
  // camera: orbit around a target, then a free flight along z
  yaw: 0.86, pitch: 0.16, dist: 4.3, tx: 0, ty: -0.02, tz: 0, shiftX: 0, shiftY: 0, fly: 0,
  light: 0,      // the key light coming up on the brain
  solid: 1,      // 1 living surface, 0 dissolved
  glass: 0,      // the clear shell that stays
  fibres: 0,     // how many connections are lit
  core: 0,       // memory structures inside
  neurons: 0,    // the field of cells
  words: 0,      // progress of the second scene, drives signals
  parts: 0, burst: 0, // the atlas parts, and how far apart they float
  globe: 0, lon: -30, lat: 18, near: 0, uz: 0,
  dust: 1, dim: 1,
  push: 0,       // how far the camera still has to come forward after the opening
  px: 0, py: 0,  // pointer, eased
};
export type Show = typeof show;
export const quality = { dpr: 1.5, light: false, ahead: false /* fetch and unpack later scenes while the first one rests */, slower: (_ms: number) => {} };
/** How much further back the camera stands on narrow screens. */
export const fitFor = (a: number) => a < 1 ? Math.max(1.3, 0.72 / Math.max(a, 0.44)) : Math.max(1, 1.4 / a);
