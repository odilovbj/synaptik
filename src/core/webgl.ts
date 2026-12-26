let known: boolean | null = null;
/** Whether this browser can draw 3D. Asked once. */
export const canWebGL = () => { if (known !== null) return known; try { const g = document.createElement('canvas').getContext('webgl2'); g?.getExtension('WEBGL_lose_context')?.loseContext(); return known = !!g; } catch { return known = false; } };
