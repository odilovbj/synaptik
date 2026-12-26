import * as THREE from 'three';
import { inflateSync } from 'fflate';

/** Readers and materials for the small world: traced neurons and molecular surfaces. */
const bytes = (s: string) => { const t = atob(s), z = new Uint8Array(t.length); for (let i = 0; i < t.length; i++) z[i] = t.charCodeAt(i); return inflateSync(z).slice().buffer as ArrayBuffer; };
const kept = new Map<string, Promise<any>>();
export const data = (file: string): Promise<any> => { let p = kept.get(file); if (!p) { p = fetch(new URL(`data/${file}.json`, document.baseURI)).then(r => { if (!r.ok) throw new Error('The 3D file did not load. Check your connection and reload the page.'); return r.json(); }); p.catch(() => kept.delete(file)); kept.set(file, p); } return p; };

export interface Branch { kind: number; parent: number; from: number; n: number; start: number }
export interface Cell { id: string; branches: Branch[]; p: Float32Array; r: Float32Array; d: Float32Array; soma: { p: Float32Array; n: Float32Array; i: Uint16Array; r: number }; length: Record<string, number>; span: number[] }
/** Positions in micrometres from the centre of the cell body. `d` is the distance along the branch. */
export async function loadCell(id: string): Promise<Cell> {
  const j = await data('cell-' + id), N: number = j.points, B: number = j.branches, x = new Int16Array(bytes(j.xyz)), q = new Uint16Array(bytes(j.r)), h = new Int32Array(bytes(j.heads));
  const p = new Float32Array(N * 3), r = new Float32Array(N), d = new Float32Array(N), branches: Branch[] = [];
  for (let i = 0; i < N; i++) { p[i * 3] = x[i] / 10; p[i * 3 + 1] = x[N + i] / 10; p[i * 3 + 2] = x[2 * N + i] / 10; r[i] = q[i] / 100; }
  let o = 0; for (let b = 0; b < B; b++) { const n = h[2 * B + b], s = h[3 * B + b] / 10; branches.push({ kind: h[b], parent: h[B + b], from: o, n, start: s }); d[o] = s; for (let i = o + 1; i < o + n; i++) d[i] = d[i - 1] + Math.hypot(p[i * 3] - p[i * 3 - 3], p[i * 3 + 1] - p[i * 3 - 2], p[i * 3 + 2] - p[i * 3 - 1]); o += n; }
  const V: number = j.somaVerts, sv = new Int16Array(bytes(j.sv)), sn = new Int8Array(bytes(j.sn)), sp = new Float32Array(V * 3), nn = new Float32Array(V * 3);
  for (let i = 0; i < V; i++) for (let c = 0; c < 3; c++) { sp[i * 3 + c] = sv[c * V + i] / 100; nn[i * 3 + c] = sn[c * V + i] / 127; }
  return { id, branches, p, r, d, soma: { p: sp, n: nn, i: new Uint16Array(bytes(j.st)), r: j.somaRadius }, length: j.length, span: j.span };
}
/** Branch points, endings, reach and a Sholl count of one kind of branch. */
export function measureCell(c: Cell, axon = false, step = 20) {
  const mine = (k: number) => axon ? k === 2 : k !== 2, kids = new Map<number, number>(); let far = 0, tips = 0, forks = 0; const D = (i: number) => Math.hypot(c.p[i * 3], c.p[i * 3 + 1], c.p[i * 3 + 2]);
  c.branches.forEach(b => { if (b.parent >= 0 && mine(b.kind)) kids.set(b.parent, (kids.get(b.parent) ?? 0) + 1); });
  c.branches.forEach((b, i) => { if (!mine(b.kind)) return; const n = kids.get(i) ?? 0; if (!n) tips++; else if (n > 1) forks++; for (let k = b.from; k < b.from + b.n; k++) far = Math.max(far, D(k)); });
  const R = Array.from({ length: Math.ceil(far / step) + 1 }, (_, i) => i * step), cross = R.map(() => 0);
  c.branches.forEach(b => { if (!mine(b.kind)) return; for (let k = b.from + 1; k < b.from + b.n; k++) { const a = D(k - 1), z = D(k), lo = Math.min(a, z), hi = Math.max(a, z); for (let s = Math.ceil(lo / step); s * step < hi; s++) if (s * step > lo) cross[s]++; } });
  return { tips, forks, far, R, cross, step };
}
/** Round tubes along every branch. The shader adds the radius, so that thin branches never fall below one pixel. */
export function cellGeometry(c: Cell, light = false) {
  let nv = 0, ni = 0; const S = (k: number) => k === 2 ? (light ? 4 : 5) : (light ? 5 : 8);
  for (const b of c.branches) { const s = S(b.kind); nv += b.n * s + 1; ni += (b.n - 1) * s * 6 + s * 3; } const V0 = c.soma.p.length / 3; nv += V0; ni += c.soma.i.length;
  const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), R = new Float32Array(nv), D = new Float32Array(nv), K = new Float32Array(nv), I = new Uint32Array(ni);
  P.set(c.soma.p); N.set(c.soma.n); I.set(c.soma.i); K.fill(1, 0, V0); for (let i = 0; i < V0; i++) D[i] = Math.hypot(c.soma.p[i * 3], c.soma.p[i * 3 + 1], c.soma.p[i * 3 + 2]) - c.soma.r;
  let v = V0, t = c.soma.i.length; const T = new THREE.Vector3(), U = new THREE.Vector3(), W = new THREE.Vector3(), Q = new THREE.Vector3(), last = new THREE.Vector3();
  const at = (i: number, o: THREE.Vector3) => o.set(c.p[i * 3], c.p[i * 3 + 1], c.p[i * 3 + 2]), a = new THREE.Vector3(), b2 = new THREE.Vector3();
  for (const b of c.branches) { const s = S(b.kind), v0 = v; let first = true;
    for (let k = b.from; k < b.from + b.n; k++) { at(Math.max(b.from, k - 1), a); at(Math.min(b.from + b.n - 1, k + 1), b2); T.subVectors(b2, a); if (T.lengthSq() < 1e-9) T.copy(last.lengthSq() ? last : Q.set(0, 1, 0)); T.normalize();
      if (first) { U.set(Math.abs(T.y) < 0.8 ? 0 : 1, Math.abs(T.y) < 0.8 ? 1 : 0, 0).cross(T).normalize(); first = false; } else { U.addScaledVector(T, -U.dot(T)); if (U.lengthSq() < 1e-6) U.set(1, 0, 0).cross(T); U.normalize(); } W.crossVectors(T, U); last.copy(T);
      for (let q = 0; q < s; q++, v++) { const g = q / s * Math.PI * 2, x = Math.cos(g), y = Math.sin(g); P[v * 3] = c.p[k * 3]; P[v * 3 + 1] = c.p[k * 3 + 1]; P[v * 3 + 2] = c.p[k * 3 + 2]; N[v * 3] = U.x * x + W.x * y; N[v * 3 + 1] = U.y * x + W.y * y; N[v * 3 + 2] = U.z * x + W.z * y; R[v] = c.r[k]; D[v] = c.d[k]; K[v] = b.kind; } }
    for (let k = 0; k < b.n - 1; k++) for (let q = 0; q < s; q++) { const A = v0 + k * s + q, B = v0 + k * s + (q + 1) % s; I[t++] = A; I[t++] = B; I[t++] = A + s; I[t++] = B; I[t++] = B + s; I[t++] = A + s; }
    const e = b.from + b.n - 1; P[v * 3] = c.p[e * 3] + T.x * c.r[e]; P[v * 3 + 1] = c.p[e * 3 + 1] + T.y * c.r[e]; P[v * 3 + 2] = c.p[e * 3 + 2] + T.z * c.r[e]; N[v * 3] = T.x; N[v * 3 + 1] = T.y; N[v * 3 + 2] = T.z; D[v] = c.d[e]; K[v] = b.kind; for (let q = 0; q < s; q++) { I[t++] = v - s + q; I[t++] = v - s + (q + 1) % s; I[t++] = v; } v++; }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setAttribute('rad', new THREE.BufferAttribute(R, 1)); g.setAttribute('dist', new THREE.BufferAttribute(D, 1)); g.setAttribute('kind', new THREE.BufferAttribute(K, 1)); g.setIndex(new THREE.BufferAttribute(I, 1)); g.computeBoundingBox(); g.computeBoundingSphere(); return g;
}
/** Studio light for tissue: a warm key, a cool light from behind, soft light through the edges. The signal is a moving band. */
export const tissue = (colours: { soma: string; axon: string; basal: string; apical: string }) => new THREE.ShaderMaterial({ uniforms: { px: { value: 0.001 }, head: { value: -1e5 }, wide: { value: 60 }, quiet: { value: 0 }, near: { value: 0 }, deep: { value: 1 }, only: { value: 0 }, cs: { value: new THREE.Color(colours.soma) }, ca: { value: new THREE.Color(colours.axon) }, cb: { value: new THREE.Color(colours.basal) }, cp: { value: new THREE.Color(colours.apical) } },
  vertexShader: `attribute float rad,dist,kind;uniform float px;varying vec3 n,v;varying float d,k,thin;void main(){vec4 c=modelViewMatrix*vec4(position,1.);float unit=length(modelMatrix[0].xyz),r=rad*unit,least=rad>0.?-c.z*px*.85:0.;thin=rad>0.?clamp(r/max(least,1e-6),.42,1.):1.;n=normalize(normalMatrix*normal);c.xyz+=n*max(r,least);v=-c.xyz;d=dist;k=kind;gl_Position=projectionMatrix*c;}`,
  fragmentShader: `uniform vec3 cs,ca,cb,cp;uniform float head,wide,quiet,near,deep,only;varying vec3 n,v;varying float d,k,thin;void main(){vec3 N=normalize(n),V=normalize(v);vec3 base=k<1.5?cs:k<2.5?ca:k<3.5?cb:cp;float key=clamp(dot(N,normalize(vec3(-.55,.75,.5)))*.6+.4,0.,1.),f=pow(1.-max(dot(N,V),0.),2.4),rim=clamp(dot(N,normalize(vec3(.8,.25,-.6)))+.45,0.,1.);vec3 H=normalize(V+normalize(vec3(-.55,.75,.5)));vec3 c=base*(.10+1.05*key*key)+base*f*.55+vec3(.36,.55,1.)*f*rim*.62+pow(max(dot(N,H),0.),42.)*.22;float x=(head-d)/wide;float w=x<0.?exp(-x*x*22.):exp(-x*2.3);w*=k<2.5&&k>1.5?1.:.72;c+=mix(vec3(1.,.62,.36),vec3(1.,.93,.80),w)*w*1.35;float fog=smoothstep(near-deep,near+deep,length(v));c*=mix(1.12,.34,fog);c*=mix(.72,1.12,thin);if(only>.5&&abs(k-only)>.5&&k>1.5)c*=.16;c*=1.-quiet*.5;c=c/(1.+c*.22);gl_FragColor=vec4(c,1.);
#include <colorspace_fragment>
}` });

export interface Molecule { id: string; chains?: string[]; height: [number, number]; width: number; ions?: [number, number, number, string][]; atoms?: number; g: THREE.BufferGeometry; ch: Uint8Array }
/** A molecular surface in angstroms. The membrane lies at y = 0 and the outside of the cell is up. */
export async function loadMolecule(id: string, lod: 'hi' | 'lo' = 'hi'): Promise<Molecule> {
  const j = await data(`channel-${id}${lod === 'lo' ? '-lo' : ''}`), m = lod === 'lo' ? j : j.hi, V: number = m.v, x = new Int16Array(bytes(m.pos)), y = new Int8Array(bytes(m.nor)), b = bytes(m.idx), P = new Float32Array(V * 3), N = new Float32Array(V * 3), ch = new Uint8Array(bytes(m.ch));
  for (let i = 0; i < V; i++) for (let c = 0; c < 3; c++) { P[i * 3 + c] = x[c * V + i] / 100; N[i * 3 + c] = y[c * V + i] / 127; }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(V * 3).fill(1), 3)); const idx = m.wide ? new Uint32Array(b) : new Uint16Array(b); for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; } g.setIndex(new THREE.BufferAttribute(idx, 1)); g.computeBoundingBox(); g.computeBoundingSphere();
  return { id, chains: j.chains, height: j.height, width: j.width, ions: j.ions, atoms: j.atoms, g, ch };
}
export const paint = (m: Molecule, colours: string[]) => { const c = m.g.getAttribute('color') as THREE.BufferAttribute, k = colours.map(x => new THREE.Color(x)); for (let i = 0; i < m.ch.length; i++) { const q = k[m.ch[i] % k.length]; c.setXYZ(i, q.r, q.g, q.b); } c.needsUpdate = true; return m; };
/** Matte protein, lit like a studio object. A cut through it shows a flat face. */
export const protein = (o: { flat?: string } = {}) => { const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.58, metalness: 0, side: THREE.DoubleSide }); m.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', `float edge=pow(1.-abs(dot(normalize(normal),normalize(vViewPosition))),2.6);outgoingLight+=diffuseColor.rgb*edge*.5+vec3(.32,.5,.95)*edge*.28;if(!gl_FrontFacing)outgoingLight=diffuseColor.rgb*.30;\n#include <opaque_fragment>`); }; void o; return m; };
