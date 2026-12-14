// 立體模型大作戰 (wars) -- the things that fly and burst: the object base (fcn.089760b0), the bullet step (fcn.0896d178 / 0896e718),
// tracer, grenade, bazooka rocket, missile and landmine, the blast (fcn.0896fd90) and the picture of a tracer.
import * as THREE from 'three';
import { G, clamp, row, model, tmpA, tmpB, tmpC, illustrated } from './common.js';
import { PaintBatch } from './sparks.js';
import { borrowToy } from './toys.js';
import { scene, se, loadGLB, loadTex, PNG, Actor } from './render.js';

export const B = {};                                   // bullet.csv, in per-frame units (speeds / 30, seconds x 30, gravity x 0.0108889)
export function initBullets() {
  const r = l => row('bullet', l)[0];
  B.g = r('基本の重力乗算値') * 0.010888889;
  B.mgLife = Math.round(r('マシンガンの基本寿命') * 30); B.mgDmg = row('bullet', 'マシンガンの威力'); B.mgSpeed = r('マシンガンの初速') / 30;
  B.grLife = r('手榴弾の基本寿命') * 30; B.grNoHit = Math.round(r('手榴弾の発射直後ヒット無し時間') * 30);
  B.grDmg = row('bullet', '手榴弾の威力'); B.grR = r('手榴弾の巻き込み半径'); B.grRings = r('手榴弾の巻き込み分割数');
  B.grSpeed = r('手榴弾の初速') / 30; B.grBounce = r('手榴弾のバウンド時減衰率'); B.grScale = r('手榴弾の見た目のスケール');
  B.grScorch = r('手榴弾の焦げ後のスケール'); B.grSpin = r('手榴弾の回転角速度') * Math.PI / 180 / 30;
  B.bzLife = r('バズーカの基本寿命') * 30; B.bzDmg = row('bullet', 'バズーカの威力'); B.bzR = row('bullet', 'バズーカの巻き込み半径'); B.bzRings = r('バズーカの巻き込み分割数');
  B.bzSpeed = r('バズーカの初速') / 30; B.bzScale = r('バズーカの見た目のスケール'); B.bzScorch = r('バズーカの焦げ跡のスケール');
  B.mnLife = r('地雷の基本寿命') * 30; B.mnDmg = row('bullet', '地雷の威力'); B.mnArm = Math.round(r('地雷の初期待ち時間') * 30);
  B.mnChain = r('地雷の誘爆のスケール'); B.mnScorch = r('地雷の焦げ跡のスケール');
  B.msLife = r('ミサイルの基本寿命') * 30; B.msDmg = row('bullet', 'ミサイルの威力'); B.msR = r('ミサイルの巻き込み半径'); B.msRings = r('ミサイルの巻き込み分割数');
  B.msSpeed = r('ミサイルの初速') / 30; B.msScale = r('ミサイルの見た目のスケール'); B.msScorch = r('ミサイルの焦げ跡のスケール');
  B.msAcc0 = r('ミサイルのロックオン以前の加速度(m/sec2)') / 900; B.msAcc1 = r('ミサイルのロックオン以降の加速度(m/sec2)') / 900;
  B.msCap = r('ミサイルの速度上限(m/sec)') / 30; B.msAngAcc = r('ミサイルの角加速度(度/sec2)') * Math.PI / 180 / 900;
  B.msAngCap = r('ミサイルの角速度上限(度/sec)') * Math.PI / 180 / 30; B.msG = r('ミサイル用の重力乗算値'); B.msLock = r('ミサイルのロック補正係数');
}

// ---------- shapes and the list ----------
export const sphere = (c, r) => ({ a: c, b: null, r });
export const capsule = (a, b, r) => ({ a, b, r });
function segDist(p1, q1, p2, q2) {                     // the closest distance between two segments (Ericson, Real-Time Collision Detection)
  const d1 = tmpA.subVectors(q1, p1), d2 = tmpB.subVectors(q2, p2), r = tmpC.subVectors(p1, p2);
  const a = d1.dot(d1), e = d2.dot(d2), f = d2.dot(r);
  let s, t;
  if (a <= 1e-9 && e <= 1e-9) return r.length();
  if (a <= 1e-9) { s = 0; t = clamp(f / e, 0, 1); }
  else {
    const c = d1.dot(r);
    if (e <= 1e-9) { t = 0; s = clamp(-c / a, 0, 1); }
    else {
      const b = d1.dot(d2), den = a * e - b * b;
      s = den > 1e-9 ? clamp((b * f - c * e) / den, 0, 1) : 0;
      t = (b * s + f) / e;
      if (t < 0) { t = 0; s = clamp(-c / a, 0, 1); } else if (t > 1) { t = 1; s = clamp((b - c) / a, 0, 1); }
    }
  }
  return r.addScaledVector(d1, s).addScaledVector(d2, -t).length();
}
export function overlap(s, t) {                         // two spheres / capsules against each other
  const d = s.b || t.b ? segDist(s.a, s.b || s.a, t.a, t.b || t.a) : s.a.distanceTo(t.a);
  return d < s.r + t.r;
}

export class World {
  constructor() { this.list = []; }
  add(o) { o.world = this; this.list.push(o); return o; }
  counted(camp) { let n = 0; for (const o of this.list) if (o.counted && !o.gone && o.camp === camp) n++; return n; }
  near(p, R) {
    return this.list.filter(o => !o.gone && o.pos.distanceToSquared(p) < R * R).sort((a, b) => a.pos.distanceToSquared(p) - b.pos.distanceToSquared(p));
  }
  step() { for (const o of this.list.slice()) if (!o.dead) o.step(); }
  sweep() { this.list = this.list.filter(o => { if (o.dead) o.dispose(); return !o.dead; }); }
}

export class Obj {
  constructor() {
    this.kind = 0; this.camp = 0; this.shape = 1; this.dead = false; this.remove = false;
    this.hittable = true; this.counted = false; this.hidden = false; this.hp = 1;
    this.hitSize = 0; this.targetable = 0; this.radius = 0.5;
    this.pos = new THREE.Vector3(); this.prev = new THREE.Vector3(); this.vel = new THREE.Vector3();
    this.level = 0; this.age = 0; this.life = 0;
  }
  get gone() { return this.dead || this.hp <= 0; }
  centre() { return this.pos; }                        // slot 19: where shots and scores aim
  shapeOf() { return this.shape === 1 ? sphere(this.centre(), this.radius) : capsule(this.prev, this.pos, this.radius); }
  hitTest(s) { return this.hittable && overlap(s, this.shapeOf()); }       // slot 10
  takeHit() {}                                         // slot 13
  step() {}
  dispose() {}
}

const M4 = new THREE.Matrix4(), P = new THREE.Vector3();
export const matrixAt = (pos, fwd = null) => {         // a locater-effect frame: identity rotation, or the basis a shot leaves with
  if (!fwd) return M4.identity().setPosition(pos).clone();
  const r = new THREE.Vector3(0, 1, 0).cross(fwd); if (r.lengthSq() < 1e-6) r.set(1, 0, 0); r.normalize();
  return new THREE.Matrix4().makeBasis(r, new THREE.Vector3().crossVectors(fwd, r), fwd).setPosition(pos);
};
export function addScore(n) { G.stats.score = clamp(G.stats.score + n, 0, 9999999); G.hud.score = true; }
const hits = o => !o.gone && o.targetable > 0;

// fcn.0896fd90: the object blows up where M sits; every damageable object within reach loses half the damage per ring it is outside
export function blast(self, M, skip) {
  P.setFromMatrixPosition(M); self.pos.copy(P);
  self.explodeFx();
  self.dead = true;
  const R = self.blastR, n = self.blastRings, reach0 = R + self.radius;
  for (const o of G.world.list) {
    if (o === self || !hits(o) || o === skip) continue;
    let reach = reach0 + o.radius;
    if (o.camp === 0) reach *= 0.5;
    const dx = o.pos.x - P.x, dz = o.pos.z - P.z, d2 = dx * dx + dz * dz;
    if (d2 < reach * reach && Math.abs(o.pos.y - P.y) < reach * 0.5) {
      let dmg = self.damage;
      for (let i = 0; i < n; i++) {
        dmg >>= 1;
        const ring = R * (i + 1) / n;
        if (d2 < ring * ring) { o.takeHit({ level: 0, damage: dmg, at: o.pos, attacker: self }, self); break; }
      }
    }
  }
}

// ---------- bullets ----------
const NEXT = new THREE.Vector3(), SC = new THREE.Vector3();
export class Bullet extends Obj {
  constructor(rec) {
    super();
    this.camp = rec.camp; this.level = rec.level; this.scale = rec.scale; this.speedF = rec.speedF; this.gravF = rec.gravF;
    this.hitsOwn = false; this.skipSame = false; this.actor = null;
  }
  get gone() { return this.dead || this.hp <= 0; }
  fly() {                                               // fcn.0896e718 + fcn.0896d178: gravity, then timeout / swept hit / move, then ground
    if (this.remove) { this.dead = true; return; }
    this.gravitate();
    if (this.life < this.age) { this.onTimeout(); this.dead = true; return; }
    this.prev.copy(this.pos);
    const shape = capsule(this.pos, NEXT.copy(this.pos).add(this.vel), this.radius);
    if (this.camp === 1) {                              // an enemy shot only ever tests the player
      const p = G.player;
      if (p && !p.gone && p.hitTest(shape)) this.onHit(p);
    } else if (this.collides()) {
      let list = G.world.list.filter(hits);
      if (list.length >= 2) {                           // broad phase around the middle of this frame's step
        // fcn.08974670 / 08974408: within R + the object's own radius of the step's midpoint, the nearest surface first
        const mid = tmpA.copy(this.pos).addScaledVector(this.vel, 0.5), R = 3 * this.radius + this.vel.length();
        const far = o => o.centre().distanceTo(mid) - o.radius;
        list = list.filter(o => far(o) < R).sort((a, b) => far(a) - far(b));
      }
      for (const o of list) {
        if (o === this || (o.camp === this.camp && !this.hitsOwn) || (o.kind === this.kind && this.skipSame)) continue;
        if (o.hitTest(shape)) { this.onHit(o); break; }
      }
    }
    this.pos.add(this.vel); this.age++;
    if (this.dead) return;
    const g = G.terrain.ground(this.pos.x, this.pos.z), r = this.rest ?? this.radius;
    if (g && this.pos.y - r < g.y) { this.pos.y = g.y + r; this.onGround(g); }
  }
  collides() { return true; }                           // +0x78
  gravitate() {                                         // +0x94: gravity
    this.vel.y -= B.g * this.gravF;
  }
  basis(out, scale = 1) {
    const f = tmpA.copy(this.vel); if (f.lengthSq() < 1e-9) f.set(0, 0, 1); else f.normalize();
    const r = tmpB.set(0, 1, 0).cross(f); if (r.lengthSq() < 1e-6) r.set(1, 0, 0); r.normalize();
    out.makeBasis(r, tmpC.crossVectors(f, r), f);
    if (scale !== 1) out.scale(SC.setScalar(scale));
    return out.setPosition(this.pos);
  }
  onGround() {} onTimeout() {} onHit() {}
  step() { this.fly(); }
  dispose() {
    if (this.actor) {
      scene.remove(this.actor.obj);
      if (illustrated) { this.actor.release(); this.actor = null; }
    }
    if (this.trail) G.fx.kill(this.trail);
  }
}

let groundFx = 0;
function impact(ground) {                               // fcn.0896ecf8 / 0896ef90: where a tracer ends
  if (ground && ++groundFx % 2) return;
  G.fx.effect(ground ? 3 : 4, matrixAt(P), 1.0);
  se(ground ? 6 : 5, 0.6);
}
export class Tracer extends Bullet {
  constructor(rec) {
    super(rec);
    Object.assign(this, { kind: 0xf, hitSize: rec.hitSize ?? 10, targetable: 0, radius: rec.scale * 0.04, colour: rec.colour | 0,
                          damage: B.mgDmg[clamp(rec.level, 0, 4)] });
    this.life = rec.life > 0 ? rec.life : B.mgLife;
    this.vel.copy(rec.fwd).multiplyScalar(B.mgSpeed * rec.speedF);
    this.pos.copy(rec.pos); this.prev.copy(rec.pos);
    G.tracers.push(this);
  }
  gravitate() {}                                        // +0x94 = 0896e858: tracers fly straight, no gravity
  onGround() {                                          // +0x80 = fcn.0896eb30: step back in 4 sub-steps to the surface, spark, remove next frame
    P.copy(this.pos);
    for (let i = 0; i < 4; i++) {
      P.addScaledVector(this.vel, -0.25);
      const g = G.terrain.ground(P.x, P.z);
      if (g && P.y >= g.y) { P.addScaledVector(this.vel, 0.125); break; }
    }
    impact(true); this.remove = true;
  }
  onTimeout() {}                                        // +0x84 = 0896eaa0: silent vanish
  onHit(t) {                                            // +0x7c = fcn.0896d788: the target takes the damage, then the shot is gone
    t.takeHit({ level: this.level, damage: this.damage, at: this.pos, attacker: this }, this);
    this.dead = true;
    P.copy(this.pos); impact(false);
  }
  dispose() { super.dispose(); const i = G.tracers.indexOf(this); if (i >= 0) G.tracers.splice(i, 1); }
}

const gltfs = {};
export async function loadObjects() {
  if (illustrated) return tracers.init();
  for (const [dir, n] of [['grenade', 'grenade'], ['bazooka_bullet', 'bazooka_bullet'], ['ufo_bullet', 'ufo_bullet'],
                          ['kaminari_bullet', 'kaminari_bullet'], ['robot_missile', 'robot_missile'], ['robot_missile', 'robot_missile_ninjin'],
                          ['landmine', 'landmine01']]) {
    const m = model('data/wars/bullet/' + dir, n); gltfs[n] = await loadGLB(m.file);
  }
  await tracers.init();
}
export const ROCKET_MODEL = ['bazooka_bullet', 'robot_missile_ninjin', 'ufo_bullet', 'kaminari_bullet'];   // table 0x89b1cc0
function spawnModel(name, scale, camp) {
  const a = illustrated ? borrowToy(name, scale, camp) : new Actor(gltfs[name]);
  a.obj.scale.setScalar(scale); scene.add(a.obj); return a;
}
// fcn.08856780: a model's collision box is the cloud of its node origins, each cell +-1 cm; this is its half-size in metres
export function nodeHalf(root) {
  root.updateMatrixWorld(true);
  const box = new THREE.Box3();
  root.traverse(o => box.expandByPoint(tmpA.setFromMatrixPosition(o.matrixWorld)));
  return box.getSize(new THREE.Vector3()).multiplyScalar(0.5).addScalar(0.01);
}
const scorch = (bullet, scale) => G.fx.scorch(bullet.pos, 2, scale);   // slot 34 (fcn.0896d8e0): always gareki02

export class Grenade extends Bullet {
  constructor(rec) {
    super(rec);
    const dmg = B.grDmg[clamp(rec.level, 0, B.grDmg.length - 1)];
    Object.assign(this, { kind: 3, hitSize: 30, targetable: 10, scale: B.grScale, radius: 0, rest: B.grScale * 0.05,
                          // radius: the grenade's code never fills slot +0x48, so it stays 0; rest (how high it lies on the ground) is mine
                          damage: dmg << 1, blastR: B.grR, blastRings: B.grRings, hitsOwn: true, spin: 0 });
    this.life = rec.life > 0 ? rec.life : B.grLife;
    this.vel.copy(rec.fwd).multiplyScalar(B.grSpeed * rec.speedF);
    this.actor = spawnModel('grenade', B.grScale, this.camp); this.actor.obj.position.copy(rec.pos); this.pos.copy(rec.pos);
  }
  collides() { return this.age >= B.grNoHit; }          // slot 28 and slot 10: no contact in the first three frames
  hitTest(s) { return this.hp > 0 && this.collides() && overlap(s, this.shapeOf()); }
  onHit() {}                                            // fcn.08970d70: a sphere does nothing when it touches something
  onGround() {                                          // fcn.08970e90: half the speed, and always upward
    this.vel.multiplyScalar(B.grBounce); this.vel.y = -this.vel.y; if (this.vel.y < 0) this.vel.y = -this.vel.y;
  }
  takeHit(d) { this.hp -= d.damage; if (this.hp <= 0) this.explode(); }
  onTimeout() { this.explode(); }                       // the fuse (fcn.08970f18)
  explode() { blast(this, matrixAt(this.pos)); }
  explodeFx() {                                         // fcn.08971040
    const M = matrixAt(this.pos);
    G.fx.effect(2, M, 1.0); G.fx.blast(M, 2 / 3); scorch(this, B.grScorch); se(10);
  }
  step() { this.fly(); this.spin += B.grSpin; if (this.actor) { this.actor.obj.position.copy(this.pos); this.actor.obj.rotation.set(0, 0, this.spin); } }
}

export class Rocket extends Bullet {
  constructor(rec) {
    super(rec);
    const name = ROCKET_MODEL[rec.model | 0];
    Object.assign(this, { kind: 2, hitSize: 20, targetable: 0, scale: B.bzScale, radius: B.bzScale * Math.SQRT2 * 0.01,      // slot +0x48 = scale x hypot(h.x, h.y) of a model whose nodes all sit at the origin
                          damage: B.bzDmg[clamp(rec.level, 0, B.bzDmg.length - 1)], blastR: B.bzR[rec.radiusIdx | 0], blastRings: B.bzRings,
                          skipSame: true, mark: !!rec.scorch, big: (rec.model | 0) === 3 });
    this.life = rec.life > 0 ? rec.life : B.bzLife;
    this.vel.copy(rec.fwd).multiplyScalar(B.bzSpeed * rec.speedF);
    this.actor = spawnModel(name, B.bzScale, this.camp); this.pos.copy(rec.pos); this.prev.copy(rec.pos);
    this.actor.obj.matrixAutoUpdate = false; this.basis(this.actor.obj.matrix, this.scale); this.actor.obj.matrixWorldNeedsUpdate = true;
  }
  onGround() { blast(this, matrixAt(this.pos)); }       // +0x80 = fcn.0896fd90
  onTimeout() {}                                        // +0x84 = 0896eaa0: silent vanish after 10 s
  onHit(t) {                                            // +0x7c = fcn.0896fc58: the target takes the full damage, then the blast skips it
    t.takeHit({ level: this.level, damage: this.damage, at: this.pos, attacker: this }, this);
    G.fx.effect(1, matrixAt(this.pos), 1.0);
    blast(this, matrixAt(this.pos), t);
  }
  explodeFx() {                                         // +0x88 = fcn.08970198
    const M = matrixAt(this.pos);
    G.fx.effect(2, M, 1.0); G.fx.blast(M, 1.0); if (this.mark) scorch(this, B.bzScorch);
    se(this.big ? 0x16 : 3);
  }
  step() {
    this.fly();
    if (this.dead) return;
    const a = this.actor.obj; this.basis(a.matrix, this.scale); a.matrixWorldNeedsUpdate = true;
    if (G.frame % 2) return;                            // the trail: the engine emitter of the game was not read, this puff is mine
    tmpA.copy(this.pos).addScaledVector(this.vel, -3); G.fx.puff(tmpA, 7, 0, 14, 0.1, 0.45, 0.1, 0.45);
  }
}

export class Missile extends Bullet {
  constructor(rec) {
    super(rec);
    Object.assign(this, { kind: 5, hitSize: 20, targetable: 0, scale: B.msScale, radius: Math.SQRT2 * 0.01,     // slot +0x48 = hypot(h.x, h.y): the nodes all sit at the origin, so no scale
                          damage: B.msDmg[clamp(rec.level, 0, B.msDmg.length - 1)], blastR: B.msR, blastRings: B.msRings, skipSame: true,
                          target: rec.target.clone(), turn: 0, locked: false, mark: !!rec.scorch });
    this.life = rec.life > 0 ? rec.life : B.msLife;
    this.pos.copy(rec.pos); this.prev.copy(rec.pos);
    this.vel.copy(rec.fwd).multiplyScalar(B.msSpeed * rec.speedF);
    this.actor = spawnModel(rec.model ? ROCKET_MODEL[rec.model | 0] : 'robot_missile', B.msScale, this.camp);   // the robot's carrot for kind 3
    this.actor.obj.matrixAutoUpdate = false; this.basis(this.actor.obj.matrix, this.scale); this.actor.obj.matrixWorldNeedsUpdate = true;
    this.trail = G.fx.effect(10, this.basis(new THREE.Matrix4()), 1.0);       // locator effect 10 rides along until the missile is gone
  }
  gravitate() {                                         // +0x94 = fcn.08972bc8: homing once falling, plus missile gravity
    const a = this.locked ? B.msAcc1 : B.msAcc0, v = this.vel, s = Math.min(v.length() + a, B.msCap);
    if (v.lengthSq() > 1e-9) v.normalize().multiplyScalar(s);
    if (v.y < 0) {                                      // falling: turn toward the point it was launched at
      const dir = tmpA.subVectors(this.target, this.pos);
      if (dir.lengthSq() > 1e-6) {
        dir.normalize();
        const f = tmpB.copy(v).normalize(), ang = Math.acos(clamp(f.dot(dir), -1, 1));
        if (ang < this.turn * B.msLock) { v.copy(dir).multiplyScalar(s); this.locked = true; }
        else {
          const axis = tmpC.crossVectors(f, dir);
          if (axis.lengthSq() > 1e-8) v.applyAxisAngle(axis.normalize(), this.turn);
          this.turn = Math.min(this.turn + B.msAngAcc, B.msAngCap);
        }
      }
    }
    v.y -= 0.010888889 * B.msG * this.gravF;
  }
  onGround() { blast(this, matrixAt(this.pos)); }       // +0x80 = fcn.0896fd90
  onHit(t) {                                            // +0x7c = fcn.0896fc58
    t.takeHit({ level: this.level, damage: this.damage, at: this.pos, attacker: this }, this);
    G.fx.effect(1, matrixAt(this.pos), 1.0);
    blast(this, matrixAt(this.pos), t);
  }
  onTimeout() {}                                        // +0x84 = 0896eaa0: silent vanish
  explodeFx() {                                         // +0x88 = fcn.08973020
    const M = matrixAt(this.pos);
    G.fx.effect(11, M, 1.0); G.fx.blast(M, 1.0); if (this.mark) scorch(this, B.msScorch);
    se(0x10);
  }
  step() {
    this.fly();
    if (this.dead) return;
    const a = this.actor.obj; this.basis(a.matrix, this.scale); a.matrixWorldNeedsUpdate = true;
    if (this.trail) this.basis(this.trail.M);
  }
}

export class Landmine extends Bullet {                  // fcn.08971a10 / 08971b10
  constructor(rec) {
    super(rec);
    Object.assign(this, { kind: 4, camp: 2, hitSize: 30, targetable: 10, radius: 0.1, scale: 1, hitsOwn: true,
                          damage: B.mnDmg[clamp(rec.level, 0, B.mnDmg.length - 1)], life: B.mnLife, arming: B.mnArm, fuse: 0 });
    this.pos.copy(rec.pos); this.prev.copy(rec.pos);
    this.actor = spawnModel('landmine01', 1, this.camp); this.actor.obj.position.copy(this.pos);
  }
  hitTest(s) { return this.hp > 0 && overlap(s, this.shapeOf()); }
  takeHit(d) { this.hp -= d.damage; if (this.hp <= 0) this.fuse = 3; }      // destroyed: it goes off three frames later
  tripped() {                                            // fcn.08971b10 with 1: the nearest live thing within 0.1 + 0.75 r (x 1.6 for an enemy) arms it
    for (const o of G.world.near(this.pos, MINE_R)) {
      if (o === this || o.gone || o.targetable <= 0) continue;
      const r = o.radius, dx = o.pos.x - this.pos.x, dz = o.pos.z - this.pos.z;
      const reach = 0.1 + r * 0.75 * (o.camp === 1 ? 1.6 : 1);
      if (dx * dx + dz * dz < reach * reach && Math.abs(o.pos.y - this.pos.y) < r + 0.1) return true;
    }
    return false;
  }
  explode() {                                           // slot 35 (fcn.08972260), then fcn.08971b10 with 0: the full damage inside 2 m
    const M = matrixAt(this.pos);
    G.fx.effect(7, M, 1.0); G.fx.blast(M, 1.0); scorch(this, B.mnScorch); se(8);
    for (const o of G.world.near(this.pos, MINE_R)) {
      if (o === this || o.gone || o.targetable <= 0) continue;
      let reach = MINE_R + o.radius;                                             // flyers (0x18, 0x1a, 0x1b) count 5 m up, the others half the reach
      const half = o.kind === 0x18 || o.kind === 0x1a || o.kind === 0x1b ? 5.0 : reach * 0.5;
      if (o.camp === 0) reach *= 0.5;
      const dx = o.pos.x - this.pos.x, dz = o.pos.z - this.pos.z;
      if (dx * dx + dz * dz < reach * reach && Math.abs(o.pos.y - this.pos.y) < half) o.takeHit({ level: 0, damage: this.damage, at: o.pos, attacker: this }, this);
    }
  }
  step() {                                              // fcn.08971a10
    if (this.hp <= 0) {                                 // destroyed by a hit: the fuse runs down, then the mine goes off
      if (--this.fuse < 1) { this.explode(); this.dead = true; }
    } else if (this.arming > 0) this.arming--;
    else if (this.life < this.age) { G.fx.effect(4, matrixAt(this.pos), 1.0); this.dead = true; }   // fizzle (fcn.08972110)
    else if (this.tripped()) { this.explode(); this.dead = true; }
    this.age++;
  }
}
const MINE_R = 2.0;                                      // 0x089ae6a0: a landmine's reach, one ring (0x089ae6a8), the player at half (0x089ae6b0)

// ---------- the picture of a tracer ----------
// fcn.0896e860 draws no model: a billboard on the part_016 texture, drawn out along the shot as seen from the camera, growing over
// its first three frames. The engine draw call behind it (func_0x0885b5e0) was not read: length, width and the additive blend are mine.
const LEN = 0.9, WID = 0.12, TINT = [new THREE.Color(0.75, 0.9, 1), new THREE.Color(1, 0.85, 0.45)];
const F = new THREE.Vector3(), VIEW = new THREE.Vector3(), D = new THREE.Vector3(), SIDE = new THREE.Vector3(), S = new THREE.Vector3();
export class TracerPicture {
  constructor() { this.cap = 256; }
  async init() {
    if (illustrated) {
      this.paint = new PaintBatch(scene, 2 * this.cap, 22);
      this.mesh = this.paint.mesh;
      return;
    }
    const tex = await loadTex(PNG + 'effect/particle/part_016.png');
    this.mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide }), this.cap);
    this.mesh.frustumCulled = false; this.mesh.count = 0; this.mesh.renderOrder = 22;
    scene.add(this.mesh);
  }
  build(eye) {
    if (illustrated) {
      this.mesh.count = 0;
      for (const t of G.tracers) {
        if (this.mesh.count >= this.cap) break;
        if (!t.dead) this.streak(eye, t, false);
      }
      // A short painted wake joins each flying toy to the existing puff trail.
      for (const t of G.world.list) {
        if (this.mesh.count >= 2 * this.cap) break;
        if (!t.dead && (t instanceof Rocket || t instanceof Missile)) this.streak(eye, t, true);
      }
      this.paint.finish();
      return;
    }
    let n = 0;
    for (const t of G.tracers) {
      if (t.dead || n >= this.cap) continue;
      P.copy(t.pos); F.copy(t.vel).normalize(); VIEW.subVectors(eye, P).normalize();
      D.copy(F).addScaledVector(VIEW, -F.dot(VIEW));
      if (D.lengthSq() < 1e-6) D.copy(VIEW).cross(F); else D.normalize();
      SIDE.crossVectors(VIEW, D);
      M4.makeBasis(D, SIDE, VIEW); S.set(LEN * t.scale * Math.min(t.age, 3) / 3, WID * t.scale, 1); M4.scale(S); M4.setPosition(P);
      this.mesh.setMatrixAt(n, M4); this.mesh.setColorAt(n, TINT[t.colour] || TINT[0]); n++;
    }
    this.mesh.count = n;
    if (n) { this.mesh.instanceMatrix.needsUpdate = true; this.mesh.instanceColor.needsUpdate = true; }
  }
  streak(eye, t, wake) {
    VIEW.subVectors(eye, t.pos).normalize();
    F.copy(t.vel).normalize(); D.copy(F).addScaledVector(VIEW, -F.dot(VIEW));
    const projection = D.length(), grow = Math.min(t.age, 3) / 3;
    // Looking directly down the path, retain a small readable lozenge.
    if (projection < .001) D.set(0, Math.abs(VIEW.y) > .99 ? 0 : 1, Math.abs(VIEW.y) > .99 ? 1 : 0).cross(VIEW);
    D.normalize(); SIDE.crossVectors(VIEW, D);
    const size = wake ? 1 : t.scale, width = (wake ? .34 : .275) * size;
    const length = Math.max(width * .62, (wake ? 1.16 : 1.02) * grow * projection * size);
    // Only the drawing is offset; the bright leading edge stays by the current position.
    P.copy(t.pos).addScaledVector(D, -.37 * length);
    if (wake) P.addScaledVector(F, -.25);
    M4.makeBasis(D, SIDE, VIEW).scale(S.set(length, width, 1)).setPosition(P);
    this.paint.put(M4, t.camp === 1 ? 13 : 12, wake ? .78 : 1);
  }
}
export const tracers = new TracerPicture();
