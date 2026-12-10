// 爽快痛快！蔬菜斬呀斬 (slash) -- what every module shares: constants, the data handle, the parameter rows, the random numbers, the pad.
import * as THREE from 'three';

export const FPS = 60, DT = 1 / FPS, DEG = Math.PI / 180, TAU = Math.PI * 2;   // the overlay runs its logic at 60 frames a second
export const G = {};                                   // data, rng, frame, player, enemies, game ... filled in by main.js
export const $ = s => document.querySelector(s);
export const url = p => '/' + p.split('/').map(encodeURIComponent).join('/');
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const wrap = a => { a = (a + Math.PI) % TAU; if (a < 0) a += TAU; return a - Math.PI; };   // an angle about Y into [-pi, pi)
export const model = name => G.data.models[name];

// param.csv, numbered the way the overlay addresses it (row 0 is the second line of the file): [group, label, normal, in a mass spawn]
// Column 3 is the value while a mass spawn (大量発生) is on -- the flag EM+0x40, set when a giant dies -- not a difficulty.
export const row = n => G.data.params[n];
export const val = (n, mass = false) => G.data.params[n][mass ? 3 : 2];

// fcn.08976308: seed = seed * 0x343fd + 0x269ec3; the game's own random numbers, so a run can be replayed with ?seed=
export class Rng {
  constructor(seed) { this.seed = seed >>> 0; }
  step() { this.seed = (this.seed * 0x343fd + 0x269ec3) >>> 0; return ((this.seed & 0x7fffffff) >> 16) * 3.0517578e-05; }   // 0 .. 0.99997
  unit() { return this.step(); }
  int(n) { return Math.floor(this.step() * n); }
  percent() { return Math.floor(this.step() * 99.9999); }                  // 0 .. 99
  range(a, b) { return a + this.step() * (b - a); }
  sign() { return this.step() < 0.5 ? -1 : 1; }
}

// ---------- pad ----------
// the bits of SceCtrlData.buttons as slash.ovl reads them; which keyboard key stands in for which is mine
export const BIT = { select: 1, l3: 2, r3: 4, start: 8, up: 0x10, right: 0x20, down: 0x40, left: 0x80, l: 0x100, r: 0x200, tri: 0x1000, cir: 0x2000, cross: 0x4000, sq: 0x8000 };
export const KEY = { Enter: BIT.start, ArrowUp: BIT.up, KeyW: BIT.up, ArrowRight: BIT.right, KeyD: BIT.right, ArrowDown: BIT.down, KeyS: BIT.down, ArrowLeft: BIT.left, KeyA: BIT.left,
                    ShiftLeft: BIT.l, ShiftRight: BIT.r, KeyQ: BIT.l, KeyE: BIT.r, KeyJ: BIT.cir, KeyZ: BIT.cir, KeyK: BIT.sq, KeyX: BIT.sq, KeyU: BIT.tri, KeyI: BIT.cross, KeyV: BIT.cross, Space: BIT.cross };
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
  if (e.code in KEY) e.preventDefault();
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
