// 立體模型大作戰 (wars) -- what every module shares: constants, the data handle, the height map, the pad.
import * as THREE from 'three';

export const illustrated = new URLSearchParams(location.search).get('look') !== 'classic';
export const fieldNames = ['松风谷', '赤陶驿', '星霜岭'];
export const FPS = 30, DT = 1 / FPS, LIMIT = 30, DEG = Math.PI / 180, TAU = Math.PI * 2;
export const G = {};                                   // data, terrain, objects, player, fx, snd, stats, rng, frame ... filled in by main.js
export const $ = s => document.querySelector(s);
export const url = p => '/' + p.split('/').map(encodeURIComponent).join('/');
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const wrap = a => { a = (a + Math.PI) % TAU; if (a < 0) a += TAU; return a - Math.PI; };   // an angle about Y into [-pi, pi)
export const row = (table, label) => G.data.tables[table].find(r => r[0] === label)[1];           // the values of a table row, by its label
export const model = (folder, name, archive) => G.data.models.find(m => m.folder === folder && m.name === name && (!archive || m.archive === archive));
export const easeShape = [t => t, t => (t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t)), t => t * t];   // table 0x089049d0
export const ease = (k, a, b, t) => a + (b - a) * easeShape[k || 0](clamp(t, 0, 1));

// fcn.08984970: seed = seed * 0x343fd + 0x269ec3; the game's own random numbers, so a run can be replayed with ?seed=
export class Rng {
  constructor(seed) { this.seed = seed >>> 0; }
  step() { this.seed = (this.seed * 0x343fd + 0x269ec3) >>> 0; return ((this.seed & 0x7fffffff) >> 16) * 3.0517578e-05; }   // 0 .. 0.99997
  unit() { return this.step(); }
  int(n) { return Math.floor(this.step() * n); }
  percent() { return Math.floor(this.step() * 99.9999); }                  // 0 .. 99
  range(a, b) { return a + this.step() * (b - a); }
  sign() { return this.step() < 0.5 ? -1 : 1; }
}

// fcn.0898c050: the height map query in the game's axes (y grows downward). x and z are held to +-30, the cell is found by cutting the map's
// origin off the position, height and normal are read bilinearly from its four corners, the attribute comes from the nearest corner.
export class Terrain {
  constructor(f) {
    this.ox = f.origin[0]; this.oz = f.origin[1]; this.nx = f.size[0]; this.nz = f.size[1]; this.cell = f.cell; this.hs = f.hs;
    this.c0 = f.cols[0]; this.r0 = f.rows[0]; this.nr = f.rows[1] - f.rows[0];
    this.c1 = f.cols[1]; this.r1 = f.rows[1];          // the map is stored cropped to [cols 0, cols 1) x [rows 0, rows 1)
    this.h = new Int16Array(this.words(f.h)); this.attr = new Uint8Array(this.words(f.attr)); this.n = new Int8Array(this.words(f.normal));
    this.spawns = f.spawns;
    // The query limit includes the plinth. Find the actual horizontal support of the play surface.
    let left = Infinity, right = -Infinity, near = Infinity, far = -Infinity;
    for (let i = 0; i < this.attr.length; i++) {
      const a = this.attr[i];
      if (a === 0 || a === 23 || a === 24) continue;
      const x = -this.ox - (this.c0 + Math.floor(i / this.nr)) * this.cell;
      const z = this.oz + (this.r0 + i % this.nr) * this.cell;
      left = Math.min(left, x); right = Math.max(right, x);
      near = Math.min(near, z); far = Math.max(far, z);
    }
    this.surface = { left, right, near, far };
  }
  words(s) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; }
  query(x, z) {                                              // -> { ok, y, attr, nx, ny, nz } in the game's axes
    x = clamp(x, -LIMIT, LIMIT); z = clamp(z, -LIMIT, LIMIT);
    if (Math.trunc((x - LIMIT) / (-2 * LIMIT)) !== 0 || Math.trunc((z + LIMIT) / (2 * LIMIT)) !== 0) return { ok: false };
    const col = Math.trunc((x - this.ox) / this.cell), row = Math.trunc((z - this.oz) / this.cell);
    if (col < this.c0 || row < this.r0 || col >= this.c1 - 1 || row >= this.r1 - 1) return { ok: false };
    const fx = (x - this.ox) / this.cell - col, fz = (z - this.oz) / this.cell - row;
    const i = (col - this.c0) * this.nr + row - this.r0, j = i + this.nr, N = this.n;
    const y = (this.h[i] * (1 - fx) + this.h[j] * fx) * (1 - fz) + (this.h[i + 1] * (1 - fx) + this.h[j + 1] * fx) * fz;
    const attr = this.attr[i + (fx >= 0.5 ? this.nr : 0) + (fz >= 0.5 ? 1 : 0)];
    let nx = 0, ny = 0, nz = 0;
    for (const [k, w] of [[3 * i, (1 - fx) * (1 - fz)], [3 * j, fx * (1 - fz)], [3 * (i + 1), (1 - fx) * fz], [3 * (j + 1), fx * fz]]) { nx += N[k] * w; ny += N[k + 1] * w; nz += N[k + 2] * w; }
    const len = Math.hypot(nx, ny, nz);
    if (len < 0.128) { nx = 0; ny = -1; nz = 0; } else { nx /= len; ny /= len; nz /= len; }   // fcn.0898cce8: degenerate -> (0, -1, 0) up
    return { ok: true, y: y / this.hs, attr, nx, ny, nz };
  }
  // 0897f5c8 probes only attributes at the corners, with the same nearest-sample rule as query().
  enemyCell(x, z) {
    const i = Math.round((-x - this.ox) / this.cell) - this.c0;
    const j = Math.round((z - this.oz) / this.cell) - this.r0;
    if (j < 0 || j >= this.nr) return false;
    const a = this.attr[i * this.nr + j];
    return !!a && a !== 23 && a !== 24;
  }
  enemyGround(x, z) {
    if (!this.enemyCell(x-.5,z-.5) || !this.enemyCell(x+.5,z-.5) ||
        !this.enemyCell(x-.5,z+.5) || !this.enemyCell(x+.5,z+.5)) return null;
    const g = this.ground(x,z);
    return solid(g) ? g : null;
  }
  ground(X, Z) {                                            // the same query in the page's frame (+Y up, X mirrored): the ground under a point, or null
    const q = this.query(-X, Z);
    return q.ok ? { y: -q.y, attr: q.attr, nx: -q.nx, ny: -q.ny, nz: q.nz } : null;
  }
  height(X, Z) { const g = this.ground(X, Z); return g ? g.y : 0; }      // a miss reads as height 0 (the item / bullet code passes no attribute on)
}
export const footing = g => !!g && g.attr !== 0 && g.attr !== 23 && g.attr !== 24 && g.ny > 0.90;   // fcn.0898dfe0, field.csv 有効角度
export const passable = g => !!g && g.attr !== 0 && g.attr !== 23;                                  // fcn.08998ff8: player foot / robot cell check
export const solid = g => !!g && g.attr !== 0 && g.attr !== 23 && g.attr !== 24;                    // a cell an enemy may stand on

// ---------- pad ----------
// the bits of SceCtrlData.buttons as wars.ovl reads them; which keyboard key stands in for which is mine
export const BIT = { select: 1, l3: 2, r3: 4, start: 8, up: 0x10, right: 0x20, down: 0x40, left: 0x80, l: 0x100, r: 0x200, tri: 0x1000, cir: 0x2000, cross: 0x4000, sq: 0x8000 };
export const KEY = { Enter: BIT.start, ArrowUp: BIT.up, KeyW: BIT.up, ArrowRight: BIT.right, KeyD: BIT.right, ArrowDown: BIT.down, KeyS: BIT.down, ArrowLeft: BIT.left, KeyA: BIT.left,
                    ShiftLeft: BIT.l, ShiftRight: BIT.l, KeyJ: BIT.cir, KeyZ: BIT.cir, KeyK: BIT.sq, KeyX: BIT.sq, KeyU: BIT.tri, KeyI: BIT.cross, KeyV: BIT.cross };
const held = new Set();
export const pad = { now: 0, last: 0, sx: 0, sy: 0, manual: false, // manual: tests set now / sx / sy themselves, the keyboard does not overwrite them
                     hit: b => (pad.now & b) && !(pad.last & b), freed: b => !(pad.now & b) && (pad.last & b) };
export function readPad() {
  pad.last = pad.now;
  if (pad.manual) return;
  let bits = 0;
  for (const code of held) bits |= KEY[code] || 0;
  pad.now = bits;
  pad.sx = (bits & BIT.right ? 1 : 0) - (bits & BIT.left ? 1 : 0);
  pad.sy = (bits & BIT.down ? 1 : 0) - (bits & BIT.up ? 1 : 0);     // the PSP stick: up is negative
}
export const onKey = [];                                   // (code) handlers, run on keydown (main.js adds its own)
addEventListener('keydown', e => {
  if (e.code in KEY || e.code === 'Space') e.preventDefault();
  if (e.repeat) return;
  held.add(e.code);
  const el = document.activeElement;       // the keys belong to the game: whatever control has the focus lets go of it
  if (el && el !== document.body) el.blur();
  for (const f of onKey) f(e.code);
});
addEventListener('keyup', e => held.delete(e.code));
addEventListener('blur', () => held.clear());

export const V = () => new THREE.Vector3();               // scratch vectors for the per-frame code
export const tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3(), tmpC = new THREE.Vector3();
