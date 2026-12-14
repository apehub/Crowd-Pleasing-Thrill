// 立體模型大作戰 (wars) -- the effects of wars.ovl: locater particles (EBOOT fcn.0888de64 / 0888eb5c / 0888d0e0 / 0888d708), the muzzle-flash
// sheet (fcn.0897a600 / 0897aa28 / 0897aa80), the blast model (record 0x890b844 -> fcn.08978cd0) and the ground marks (fcn.089782a0 / 08978770).
import * as THREE from 'three';
import { G, FPS, clamp, ease, model, illustrated } from './common.js';
import { PaintBatch, printMark, scoreCard } from './sparks.js';
import { loadGLB, loadTex, PNG, lightHere, scene, Actor, cloneRigged } from './render.js';

const DEG2 = Math.PI / 180;
// colour modes 0..4 (byte 2 of a record), asm-confirmed; t = 1 - age / life, always eased linearly by the data. [r, g, b] 0..255, alpha 0..1
const COLOUR = [
  t => [255, 255, 255, 1 - t],
  t => [255, 255, 255, (t <= 0.5 ? 256 * t : 128 * (2 - 2 * t)) / 128],
  t => [255 * (1 - t), 255 * (1 - t), 255 * (1 - t), 1 - t],
  t => [255 * t, 255 * t, 255 * t, 1 - t],
  t => (t <= 0.5 ? [255 * (1 - 2 * t), 0, 0, 1] : [255 * (2 - 2 * t), 255 * (2 - 2 * t), 255 * (2 - 2 * t), 2 - 2 * t]),
];
const PARTS = 21, CAP = 220, GAREKI = 2 * 1.1926;      // the gareki models span +-1.1926
const M4 = new THREE.Matrix4(), ROT = new THREE.Matrix4(), S = new THREE.Vector3(), P = new THREE.Vector3(), VIEW = new THREE.Vector3(), RIGHT = new THREE.Vector3(),
      UP = new THREE.Vector3(), UPY = new THREE.Vector3(0, 1, 0), UPZ = new THREE.Vector3(0, 0, 1);
// Locator texture channels -> [atlas cell (-1 = cloud), art scale, peak opacity].
// Keep the larger, frequently overlapping smoke and dust layers airy.
const PAINT = [
  [-1,.65,.27], [-1,.47,.21], [-1,.47,.17], [4,.62,.85], [3,.56,.83], [1,.81,.82], [2,.69,1],
  [-1,.91,.57], [-1,.47,.29], [2,.86,1], [-1,.66,.49], [0,.54,1], [6,.79,.68], [7,.73,.85],
  [5,.82,.65], [3,.52,.95], [1,.58,.77], [0,1,1], [2,.8,1], [-1,.73,.45], [6,.73,.9],
];
const POP_COLOUR = ['#ffffff', '#ffe680', '#ff9a3c', '#8cf0a0', '#8cc8ff'];     // スコア色 0.. -> mine (the table 0x089049e0 is built at run time)

// EBOOT fcn.0888de64: the 18 int16 a record is built from, read off the text after 'effect_' in a locater node's name
function parse(name) {
  const r = new Array(18).fill(0); r[13] = r[14] = 100;
  let dst = -1, fin = -1, neg = false, afterP = false, square = false;
  for (let i = 0; i < name.length; i++) {
    const ch = name[i];
    if (dst < 0) {
      if (afterP) {
        if (ch === 'D' || ch === 'd') dst = 17; else if (ch === 'C' || ch === 'c') dst = 15; else if (ch === 'T' || ch === 't') dst = 7;
        else if (ch === 'V' || ch === 'v') { r[13] = r[14] = 0; dst = 12; }
        else if (ch === 'S' || ch === 's') { r[10] = r[11] = 0; dst = 9; square = true; }
        else if (ch === 'U' || ch === 'u') { r[10] = r[11] = 0; dst = 9; }
        else if (ch === 'R' || ch === 'r') dst = 5; else if (ch === 'L' || ch === 'l') dst = 4;
      } else {
        if (ch === 'I' || ch === 'i') dst = 3; else if (ch === 'B' || ch === 'b') dst = 2; else if (ch === 'T' || ch === 't') dst = 1; else if (ch === 'P' || ch === 'p') afterP = true;
      }
    } else {
      fin = -1;
      if (ch === '_') { fin = dst; dst = -1; afterP = false; }
      else if (ch >= '0' && ch <= '9') r[dst] = r[dst] * 10 + +ch;
      else if (ch === 'x') { fin = dst; dst++; }
      else if (ch === 'm') { fin = dst; neg = true; }
      else { dst = -1; i--; }
    }
    if (fin >= 0 && neg) { neg = false; r[fin] = -r[fin]; }
  }
  if (square) { r[12] = r[9]; r[13] = r[10]; }
  return r;
}

export class Fx {
  constructor() {
    this.parts = [];        // live particles
    this.flashes = [];      // live muzzle flashes
    this.blasts = [];       // blast model actors (pool of 4)
    this.decals = [];       // ground marks, at most 50 (0x89ae7d0)
    this.inst = [];         // live locater effects
    this.pops = [];         // score pop-ups
    this.loc = [];          // the 18 locater models
    this.rand = Math.random;   // the engine's own seed (0x8961b10): only the roll phase of a particle depends on it
  }
  async loadClassic(texs) {
    const geo = new THREE.PlaneGeometry(1, 1);
    geo.setAttribute('iAlpha', new THREE.InstancedBufferAttribute(new Float32Array(CAP), 1));
    this.pools = [];
    const alphaMat = m => {                                  // per-instance alpha: one draw call per particle texture
      m.onBeforeCompile = sh => {
        sh.vertexShader = 'attribute float iAlpha; varying float vAlpha;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n\tvAlpha = iAlpha;');
        sh.fragmentShader = 'varying float vAlpha;\n' + sh.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n\tdiffuseColor.a *= vAlpha;');
      };
      m.customProgramCacheKey = () => 'fx-alpha';
      return m;
    };
    for (let i = 0; i < PARTS; i++) {
      const mat = alphaMat(new THREE.MeshBasicMaterial({ name: 'part_' + String(i).padStart(3, '0'), transparent: true, depthWrite: false, side: THREE.DoubleSide }));
      const mesh = new THREE.InstancedMesh(geo, mat, CAP);
      mesh.count = 0; mesh.frustumCulled = false; mesh.renderOrder = 20;
      mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(CAP * 3).fill(1), 3);
      scene.add(mesh);
      this.pools.push({ mesh, used: 0 });
      texs.push(loadTex(PNG + 'effect/particle/part_' + String(i).padStart(3, '0') + '.png').then(t => { mat.map = t; mat.needsUpdate = true; }));
    }
    this.sheet = await loadTex(PNG + 'effect/tex_anim/PC_obj_efc01__w2h2f2-0.png');       // sheet 1 of table 0x089b1e00: 2 x 2 cells, 2 frames each
    this.sheetLoop = await loadTex(PNG + 'effect/tex_anim/PC_obj_efc00__w4h4f2-0.png').catch(() => null);
    this.marks = [];
    for (const n of ['gareki00', 'gareki01', 'gareki02']) this.marks.push(await loadTex(PNG + 'effect/gareki/' + n + '.png'));
  }
  async load(progress) {
    const jobs = [];
    if (illustrated) {
      const clouds = PAINT.filter(([cell]) => cell < 0).length;
      this.smoke = new PaintBatch(scene, clouds * CAP, 18, true);
      this.ink = new PaintBatch(scene, (PARTS - clouds) * CAP + 48 + 8, 20);
      this.pools = PAINT.map(() => ({ used: 0 }));
      this.marks = [0,1,2].map(printMark);
      this.markPlane = new THREE.PlaneGeometry().rotateX(-Math.PI / 2);
    } else await this.loadClassic(jobs);
    const folder = 'data/wars/effect/locater';
    for (let i = 0; i < 18; i++) {
      const m = model(folder, 'effect_locater_' + String(i).padStart(2, '0'));
      const L = { id: i, records: [], loop: false, frames: m.clips[0] ? m.clips[0].frames : 0, ready: false };
      this.loc.push(L);
      jobs.push(loadGLB(m.file).then(g => {
        L.gltf = g;
        g.scene.traverse(o => {                            // node order of the file = record order (ROOTNODE, front, persp ... carry no record)
          const n = o.name || '';
          if (!n.startsWith('effect_')) return;
          if (n.includes('loop')) { L.loop = true; return; }
          const r = parse(n.slice(7));
          r[0] = o; r[3] = Math.max(r[3], 1); r[4] = Math.max(r[4], 1);
          L.records.push(r);
        });
        L.ready = true;
      }));
    }
    const bm = illustrated ? null : model('data/wars/effect/bakufuu', 'bakufuu00');
    const bg = illustrated ? null : await loadGLB(bm.file);
    this.blastFrames = bm?.clips[0]?.frames ?? 10;
    for (let i = 0; i < 4; i++) {
      const a = illustrated ? { obj: new THREE.Object3D() } : new Actor(bg);
      a.obj.visible = false;
      if (!illustrated) scene.add(a.obj);
      this.blasts.push({ a, t: 0 });
    }
    await Promise.all(jobs);
    if (progress) progress('特效');
  }

  // fcn.0888eb5c: one locater effect at a matrix (web frame); scale is the record's +0x14. Returns the instance, so a moving owner can update inst.M.
  effect(id, M, scale = 1) {
    const L = this.loc[id];
    if (!L || !L.ready || !L.records.length) return null;
    const obj = cloneRigged(L.gltf), mixer = new THREE.AnimationMixer(obj);
    const act = mixer.clipAction(L.gltf.animations[0], obj);
    act.play(); act.time = 0; mixer.update(0);
    obj.traverse(o => { o.frustumCulled = false; });
    const it = { L, obj, mixer, act, frame: 0, M: M.clone(), scale, w: obj };
    scene.add(obj);
    this.inst.push(it);
    this.emit(it);
    return it;
  }
  emit(it) {                                               // every record whose interval divides (frame + k)
    it.obj.updateMatrixWorld(true);
    for (let k = 0; k < it.L.records.length; k++) {
      const r = it.L.records[k], iv = Math.max(r[3], 1);
      if ((Math.floor(it.frame) + (k % iv)) % iv !== 0) continue;
      const e = r[0].matrixWorld.elements, f = it.M.elements;
      const ax = f[0] * e[8] + f[4] * e[9] + f[8] * e[10], ay = f[1] * e[8] + f[5] * e[9] + f[9] * e[10], az = f[2] * e[8] + f[6] * e[9] + f[10] * e[10];   // node Z
      const ux = f[0] * e[4] + f[4] * e[5] + f[8] * e[6], uy = f[1] * e[4] + f[5] * e[5] + f[9] * e[6], uz = f[2] * e[4] + f[6] * e[5] + f[10] * e[6];   // node Y
      const px = f[0] * e[12] + f[4] * e[13] + f[8] * e[14] + f[12], py = f[1] * e[12] + f[5] * e[13] + f[9] * e[14] + f[13], pz = f[2] * e[12] + f[6] * e[13] + f[10] * e[14] + f[14];
      const zl = Math.hypot(ax, ay, az);
      if (zl * zl < 1e-8) continue;
      const s = it.scale, rot = r[6] * DEG2;
      this.parts.push({
        t: 0, life: r[4], tex: clamp(r[1], 0, PARTS - 1), blend: clamp(r[2], 0, 4),
        base: new THREE.Vector3(px, py, pz), axis: new THREE.Vector3(ax / zl, ay / zl, az / zl), up: new THREE.Vector3(-ux, -uy, -uz),
        rot: rot === 0 ? 0 : rot + this.rand() * Math.PI, eRot: r[5], move: r[8] * 0.01, eMove: r[7],
        w0: r[10] * 0.01 * s, w1: r[11] * 0.01 * s, h0: r[13] * 0.01 * s, h1: r[14] * 0.01 * s, eX: r[9], eY: r[12],
      });
    }
  }
  // one particle by hand (the rocket trail, the debris smoke): it rises `rise` metres over its life. The engine's own emitter calls were not read
  puff(pos, tex, blend, life, w0, w1, h0, h1, rise = 0) {
    this.parts.push({ t: 0, life, tex, blend, base: pos.clone(), axis: UPY, up: UPY, rot: 0, eRot: 0, move: rise, eMove: 0, w0, w1, h0, h1, eX: 0, eY: 0 });
  }
  // fcn.0897a600: a muzzle flash on the 2 x 2 sheet, w * h * (f + extra) = 8 frames, facing the camera, rolled about the view axis
  flash(M, sx = 0.6, sy = 0.6, roll = 0, life = 8) {
    let f = this.flashes.find(o => o.t >= o.life);
    if (!f) {
      if (this.flashes.length >= 48) return;
      f = { pos: new THREE.Vector3(), t: 0, life: 0 }; this.flashes.push(f);
      if (!illustrated) {
        const mat = new THREE.MeshBasicMaterial({ map: this.sheet, transparent: true, depthWrite: false, side: THREE.DoubleSide, opacity: 1 });
        const mesh = f.mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
        mesh.frustumCulled = false; mesh.renderOrder = 21; scene.add(mesh);
      }
    }
    f.t = 0; f.life = life; f.sx = sx; f.sy = sy; f.roll = roll; f.pos.setFromMatrixPosition(M); f.cell = -1;
  }
  // fcn.08978cd0: the blast model (effect/bakufuu/bakufuu00) with its motion at a matrix, once, for 10 frames
  blast(M, scale) {
    const b = this.blasts.find(o => o.t >= 10) || this.blasts[0];
    b.t = 0; b.a.obj.visible = true;
    b.a.obj.position.setFromMatrixPosition(M); b.a.obj.rotation.set(0, 0, 0); b.a.obj.scale.setScalar(scale);
    if (illustrated) return;
    b.a.act && b.a.act.stop();
    b.a.play(b.a.current || Object.keys(b.a.actions)[0], 0);
  }
  // fcn.089782a0 / fcn.08978770: a ground mark of the gareki set, type 0..2, at the terrain height under pos (lying on the ground is mine;
  // the game draws it flat in the matrix it was handed)
  scorch(pos, type, scale) {
    const g = G.terrain.ground(pos.x, pos.z);
    let d = this.decals.find(o => o.t >= o.life);
    if (!d && this.decals.length >= 50) {
      d = this.decals.shift(); this.decals.push(d); // recycle the oldest mesh as well as its slot
    }
    if (!d) {
      const mat = new THREE.MeshBasicMaterial({ map: this.marks[type], transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
      const mesh = new THREE.Mesh(this.markPlane || new THREE.PlaneGeometry(1, 1), illustrated ? mat : lightHere(mat));
      mesh.rotation.x = -Math.PI / 2; mesh.renderOrder = 2; mesh.frustumCulled = false; scene.add(mesh);
      d = { mesh, t: 0, life: 0 }; this.decals.push(d);
    }
    d.mesh.material.map = this.marks[type];
    if (illustrated) d.mesh.material.opacity = .77;
    d.t = 0; d.life = 900;                                            // how long a mark stays was not found: 30 s
    d.mesh.position.set(pos.x, (g ? g.y : pos.y) + 0.02, pos.z);
    d.mesh.quaternion.setFromUnitVectors(UPY, g ? new THREE.Vector3(g.nx, g.ny, g.nz).normalize() : UPY);
    if (illustrated) d.mesh.rotateY(pos.x * 1.37 - pos.z * .65);
    d.mesh.scale.setScalar(GAREKI * scale); d.mesh.visible = true;       // the mark is the gareki model (2.3852 across, its bounds) times the scale
  }
  // fcn.08976308's pop-up: 30 frames, 15 fully visible, then it fades (text and font are mine)
  pop(text, pos, colour = 0) {
    let p = this.pops.find(o => o.t >= 30);
    if (!p) {
      if (this.pops.length >= 24) return;
      const canvas = document.createElement('canvas'); canvas.width = illustrated ? 384 : 256; canvas.height = canvas.width / 4;
      const map = new THREE.CanvasTexture(canvas);
      if (illustrated) map.colorSpace = THREE.SRGBColorSpace;
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map, transparent: true, depthWrite: false, depthTest: false }));
      sp.scale.set(1.6, 0.4, 1); sp.renderOrder = 30; scene.add(sp);
      p = { sp, canvas, t: 0 }; this.pops.push(p);
    }
    const c = p.canvas.getContext('2d');
    if (illustrated) {
      scoreCard(c, text, typeof colour === 'string' ? colour : POP_COLOUR[colour] || POP_COLOUR[0]);
      p.sp.scale.set(1.55, .39, 1); p.sp.material.rotation = -.1;
    } else {
      c.clearRect(0, 0, 256, 64); c.font = 'bold 44px "Microsoft YaHei", system-ui, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.lineWidth = 8; c.strokeStyle = 'rgba(0,0,0,.85)'; c.strokeText(text, 128, 32); c.fillStyle = POP_COLOUR[colour] || POP_COLOUR[0]; c.fillText(text, 128, 32);
    }
    p.sp.material.map.needsUpdate = true;
    p.t = 0; p.sp.position.copy(pos); p.sp.material.opacity = 1; p.sp.visible = true;
  }
  step() {                                                 // once per game frame, after the objects
    for (const p of this.parts) p.t += 1 / p.life;
    this.parts = this.parts.filter(p => p.t < 1);
    for (const f of this.flashes) if (f.t < f.life) f.t++;
    for (const b of this.blasts) { if (b.t < 10) { b.t++; if (!illustrated) b.a.update(); } if (b.t >= 10) b.a.obj.visible = false; }
    for (const d of this.decals) {
      if (d.t < d.life) d.t++;
      if (illustrated && d.t > d.life - 90) d.mesh.material.opacity = .77 * (d.life - d.t) / 90;
      if (d.t >= d.life) d.mesh.visible = false;
    }
    for (let i = this.inst.length - 1; i >= 0; i--) {
      const it = this.inst[i], end = it.L.frames;
      it.frame++;
      if (it.frame >= end) {
        if (!it.L.loop) { scene.remove(it.obj); this.inst.splice(i, 1); continue; }
        it.frame = 0;
      }
      it.act.time = it.frame / FPS; it.mixer.update(0);
      this.emit(it);
    }
    for (const p of this.pops) {
      if (p.t >= 30) continue;
      p.t++; p.sp.position.y += 0.03;
      if (illustrated) {
        const kick = Math.sin(p.t * .48) * Math.exp(-p.t * .19);
        const h = .54 + kick * .24;
        p.sp.scale.set(4 * h, h, 1); p.sp.material.rotation = .05 + .13 * kick;
      }
      p.sp.material.opacity = p.t < 15 ? 1 : clamp((30 - p.t) / 15, 0, 1);
      if (p.t >= 30) p.sp.visible = false;
    }
  }
  kill(inst) { const i = this.inst.indexOf(inst); if (i >= 0) { scene.remove(inst.obj); this.inst.splice(i, 1); } }
  clear() {                                                   // a new game
    this.parts.length = 0;
    if (illustrated) this.ink.mesh.count = this.smoke.mesh.count = 0;
    for (const f of this.flashes) f.t = f.life;
    for (const b of this.blasts) { b.t = 10; b.a.obj.visible = false; }
    for (const d of this.decals) { d.t = d.life; d.mesh.visible = false; }
    for (const it of this.inst) scene.remove(it.obj);
    this.inst.length = 0;
    for (const p of this.pops) { p.t = 30; p.sp.visible = false; }
  }
  // the picture: every live particle and flash is turned toward the camera (fcn.0888d708 / 0897aa80 billboards)
  build(eye) {
    if (illustrated) this.ink.mesh.count = this.smoke.mesh.count = 0;
    for (const pool of this.pools) pool.used = 0;
    for (const p of this.parts) {
      const t = clamp(p.t, 0, 1), pool = this.pools[p.tex];
      if (pool.used >= CAP) continue;
      P.copy(p.base); if (p.move) P.addScaledVector(p.axis, ease(p.eMove, 0, p.move, t));
      VIEW.subVectors(eye, P).normalize();
      UP.copy(p.up);
      if (Math.abs(VIEW.dot(UP)) >= 0.99) UP.copy(Math.abs(VIEW.dot(UPY)) >= 0.99 ? UPZ : UPY);
      RIGHT.crossVectors(UP, VIEW).normalize(); UP.crossVectors(VIEW, RIGHT);
      const roll = ease(p.eRot, 0, p.rot, t);
      if (roll) { RIGHT.applyAxisAngle(VIEW, roll); UP.applyAxisAngle(VIEW, roll); }
      M4.makeBasis(RIGHT, UP, VIEW);
      S.set(ease(p.eX, p.w0, p.w1, t), ease(p.eY, p.h0, p.h1, t), 1);
      if (illustrated) {
        pool.used++;
        const [cell, size, alpha] = PAINT[p.tex];
        const fade = p.blend === 1 ? 2 * Math.min(t, 1 - t) : 1 - t;
        S.x *= size; S.y *= size;
        if (cell < 0) S.z = Math.min(S.x, S.y);
        (cell < 0 ? this.smoke : this.ink).put(M4.scale(S).setPosition(P), cell, alpha * fade);
        continue;
      }
      M4.scale(S); M4.setPosition(P);
      const i = pool.used++;
      pool.mesh.setMatrixAt(i, M4);
      const [r, g, b, a] = COLOUR[p.blend](t);
      pool.mesh.setColorAt(i, P.copy(RIGHT).set(r / 255, g / 255, b / 255));     // any scratch vector
      pool.mesh.geometry.attributes.iAlpha.setX(i, Math.floor(a * 128) * 1.9921875 / 255);
    }
    if (illustrated) return this.buildPaint(eye);
    for (const pool of this.pools) {
      pool.mesh.count = pool.used;
      if (pool.used) { pool.mesh.instanceMatrix.needsUpdate = true; pool.mesh.instanceColor.needsUpdate = true; pool.mesh.geometry.attributes.iAlpha.needsUpdate = true; }
    }
    for (const f of this.flashes) {
      const on = f.t < f.life && !!f.pos;
      f.mesh.visible = on;
      if (!on) continue;
      const k = 2 * f.t, cell = Math.floor(k / 2) % 4;          // two tex-anim steps a frame, 2 frames per cell
      if (cell !== f.cell) {
        f.cell = cell;
        const u = (cell % 2) * 0.5, v = cell < 2 ? 0 : 0.5;
        f.mesh.geometry.attributes.uv.setXY(0, u, v); f.mesh.geometry.attributes.uv.setXY(1, u, v + 0.5); f.mesh.geometry.attributes.uv.setXY(2, u + 0.5, v); f.mesh.geometry.attributes.uv.setXY(3, u + 0.5, v + 0.5);
        f.mesh.geometry.attributes.uv.needsUpdate = true;
      }
      P.copy(f.pos).addScaledVector(VIEW.copy(eye).sub(f.pos).normalize(), 1.0);      // a unit toward the camera
      VIEW.subVectors(eye, P).normalize();
      UP.copy(UPY); if (Math.abs(VIEW.dot(UP)) >= 0.99) UP.copy(UPZ);
      RIGHT.crossVectors(UP, VIEW).normalize(); UP.crossVectors(VIEW, RIGHT);
      RIGHT.applyAxisAngle(VIEW, f.roll); UP.applyAxisAngle(VIEW, f.roll);
      f.mesh.matrixAutoUpdate = false;
      f.mesh.matrix.makeBasis(RIGHT, UP, VIEW).scale(S.set(f.sx, f.sy, 1)).setPosition(P);
      f.mesh.matrixWorld.copy(f.mesh.matrix);
      f.mesh.material.opacity = (1 - f.t / f.life) * 128 * 1.9921875 / 255;
    }
  }
  buildPaint(eye) {
    for (const b of this.blasts) {
      if (!b.a.obj.visible) continue;
      const t = b.t / 10, s = b.a.obj.scale.x, wave = (.6 + 3.4 * Math.sqrt(t)) * s;
      P.copy(b.a.obj.position); P.y += .05;
      M4.makeRotationX(-Math.PI / 2).scale(S.set(wave, wave, 1)).setPosition(P);
      this.ink.put(M4, 15, 1 - t*t);
      // Snap open, then leave the outer wave readable through the fading centre.
      P.y += s * (.36 + .65 * t);
      const w = s * (1 + 1.4 * Math.min(1, t * 4) + t * .36);
      M4.lookAt(eye, P, UPY).scale(S.set(w, w, 1)).setPosition(P);
      this.ink.put(M4, 14, Math.min(1, (1 - t) ** 2 * 2));
    }
    for (const f of this.flashes) {
      if (f.t >= f.life) continue;
      const t = f.t / f.life, w = .84 + t * .48;
      P.copy(f.pos).addScaledVector(VIEW.subVectors(eye, f.pos).normalize(), 1);
      M4.lookAt(eye, P, UPY).multiply(ROT.makeRotationZ(f.roll)).scale(S.set(f.sx*w, f.sy*w, 1)).setPosition(P);
      this.ink.put(M4, 8 + Math.floor(4 * t), 1 - t*t);
    }
    this.smoke.finish(); this.ink.finish();
  }
}
