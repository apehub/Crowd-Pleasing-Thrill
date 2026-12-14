// 立體模型大作戰 (wars) -- enemy tables, spawning (fcn.08988400 / 089890f8 / 08989d10), state machine (fcn.0897bdd0..0897d0e0),
// movement / patrol (fcn.0897d690 / 0897dce8 / 0897e378), attacks (MG, bazooka, missile), damage and 誘爆 chain death.
import * as THREE from 'three';
import { G, FPS, DEG, TAU, LIMIT, clamp, wrap, model, tmpA, tmpB, tmpC, illustrated } from './common.js';
import { dressEnemy } from './fleet.js';
import { scene, se, stopSe, loadGLB, Actor } from './render.js';
import { Obj, B, Tracer, Rocket, Missile, matrixAt, addScore, overlap } from './objects.js';

const gltfs = {};
const modelKey = (id, lv, col, dead = false) => {
  const n = String(id).padStart(2, '0'), l = String(lv).padStart(2, '0');
  return dead ? `enemy_${n}_lv${l}_dead` : `enemy_${n}_lv${l}_c${String(col).padStart(2, '0')}`;
};
const modelFolder = (id, lv) => `data/wars/enemy/enemy_${String(id).padStart(2, '0')}/lv${String(lv).padStart(2, '0')}`;

// Preload every live (c00..c02) and _dead enemy GLB referenced by enemy_info so mid-run tier upgrades never hitch.
export async function loadEnemies(progress) {
  const want = new Map();
  for (const r of G.data.tables.enemy_info.slice(1)) {
    const v = r[1], id = v[0], lv = v[17] >= 0 ? v[17] : v[1], col = v[2];
    const folder = modelFolder(id, lv);
    for (const key of [modelKey(id, lv, col), modelKey(id, lv, 0), modelKey(id, lv, 0, true)]) {
      if (want.has(key)) continue;
      const m = model(folder, key);
      if (m) want.set(key, m.file);
    }
  }
  const entries = [...want.entries()];
  let done = 0;
  for (let i = 0; i < entries.length; i += 8) {
    await Promise.all(entries.slice(i, i + 8).map(async ([k, f]) => {
      gltfs[k] = await loadGLB(f);
      if (progress) progress(++done, entries.length);
    }));
  }
}

// ---------- enemy_info, enemy_param, enemy_level ----------
let INFO = [], PARAM_N = [], PARAM_H = [], LEVELS = [];
export function initEnemies() {
  const parseInfo = r => {
    const v = r[1];
    return {
      name: r[0], id: v[0], lv: v[1], col: v[2], active: !!v[3], flying: !!v[4], turret: !!v[5], light: !!v[6],
      expType: v[7], moveType: v[8], moveSe: v[9],
      deadColor: [v[10], v[11], v[12], v[13]],
      shadowCode: v[14], shadowScale: v[15], hitScale: v[16], altLv: v[17],
    };
  };
  const parseParam = r => {
    const v = r[1];
    return {
      name: r[0], id: v[0], lv: v[1], col: v[2],
      score: v[3], scoreCol: v[4], life: v[5], attackBits: v[6],
      patType: v[7], patNo: v[8], patWait: Math.round(v[9] * FPS), patTime: Math.round(v[10] * FPS), chaseTime: Math.round(v[11] * FPS),
      viewU: v[12], angU: v[13] * DEG, viewD: v[14], angD: v[15] * DEG, viewA: v[16], angA: v[17] * DEG,
      walk: v[18] / FPS, run: v[19] / FPS, accel: v[20] / (FPS * FPS),
      rot: v[21] * DEG / FPS, turretRot: v[22] * DEG / FPS,
      mgIntS: Math.round(v[23] * FPS), mgIntL: Math.round(v[24] * FPS),
      mgFireS: Math.round(v[25] * FPS), mgFireL: Math.round(v[26] * FPS),
      mgLife: Math.round(v[27] * FPS),
      bzIntS: Math.round(v[28] * FPS), bzIntL: Math.round(v[29] * FPS),
      mgDev: v[30] * DEG, bzDev: v[31] * DEG,
      synDist: v[32], synDmg: v[33],
      drops: [[v[34], v[35]], [v[36], v[37]], [v[38], v[39]], [v[40], v[41]]],   // four slots of [item id, %]
    };
  };
  INFO = G.data.tables.enemy_info.slice(1).map(parseInfo);
  PARAM_N = G.data.tables.enemy_param.slice(1).map(parseParam);
  PARAM_H = G.data.tables.enemy_param_hard.slice(1).map(parseParam);
  LEVELS = G.data.tables.enemy_level.slice(1).map(r => ({ kills: Number(r[0]), cells: r[1] }));
}
export function enemyInfo(id, lv, col) {
  return INFO.find(r => r.id === id && r.lv === lv && r.col === col) || INFO.find(r => r.id === id) || INFO[0];
}
export function enemyParam(id, lv, col, hard = false) {
  const list = hard ? PARAM_H : PARAM_N;
  return list.find(r => r.id === id && r.lv === lv && r.col === col) || list.find(r => r.id === id) || list[0];
}
export function enemyTier(kills) {
  let tier = 0;
  for (let i = 1; i < LEVELS.length; i++) if (kills >= LEVELS[i].kills) tier = i;
  return tier;
}

// ---------- shared tables and helpers ----------
// PAT (fcn.0897dce8, 0x89b6900): converted from game axes to page axes (X negated)
const PAT = [
  [[0, 0], [-5, 0], [0, 0], [5, 0]],
  [[0, 0], [0, 5], [0, 0], [0, -5]],
  [[2, -2], [-2, -2], [-2, 2], [2, 2]],
  [[10, -10], [-8, -8], [-10, 10], [12, 12]],
];
const MG_SE = [36, 34, 34, 34, 34, 36, 36, 36, 36, 0];          // table 0x89aec60 (クモ: 0 = silent)
const SCORE_COLORS = ['#ffe88a', '#7cf0ff', '#ff926b'];         // scoreCol 0 / 1 / 2 -> pop-up tint (mine)
const PITCH_CAND = [5 * DEG, 20 * DEG, 35 * DEG, 50 * DEG];     // turret idle scan candidates (fcn.08981930)
const PITCH_PROB = [0.20, 0.45, 0.25, 0.10];
const WHITE = new THREE.Color(1, 1, 1), FLASH = new THREE.Color(2.4, 2.4, 2.4), TINT = new THREE.Color();

let shadCirc = null, shadRect = null, shadMat = null;
function makeShadow(code, scale) {
  if (code < 0) return null;
  if (!shadMat) {
    shadMat = new THREE.MeshBasicMaterial({ color: 0x05070a, transparent: true, opacity: 0.42, depthWrite: false });
    shadCirc = new THREE.CircleGeometry(0.75, 16); shadCirc.rotateX(-Math.PI / 2);
    shadRect = new THREE.PlaneGeometry(1.1, 1.8); shadRect.rotateX(-Math.PI / 2);
  }
  const m = new THREE.Mesh(code === 0 ? shadCirc : shadRect, shadMat);
  m.scale.setScalar(scale); m.renderOrder = 2; scene.add(m);
  return m;
}

const yawToFwd = (yaw, out) => out.set(Math.sin(yaw), 0, Math.cos(yaw));
const dirToYaw = (dx, dz) => Math.atan2(dx, dz);
const randRange = (a, b) => a + G.rng.unit() * (b - a);
const randIntRange = (a, b) => Math.floor(randRange(a, b + 0.999));

// A handful of authored reinforcement points straddle the apron or an internal island.
// Find support once, without skipping the spawn, rerolling it, or stranding it on an invalid cell.
function settleSpawn(pos) {
  const t = G.terrain;
  if (t.enemyGround(pos.x, pos.z)) return;
  const x = pos.x, z = pos.z;
  for (let r = t.cell; r < 3; r += t.cell) {
    for (let k = 0; k < 16; k++) {
      const a = k * TAU / 16, nx = x + r*Math.cos(a), nz = z + r*Math.sin(a);
      if (t.enemyGround(nx, nz)) { pos.set(nx, pos.y, nz); return; }
    }
  }
}

// The PSP's four probes are closer together than the wheels on the new miniatures.
// Keep the visual chassis on the tabletop without inflating the logical hit sphere.
const groundUp = new THREE.Vector3(), groundSide = new THREE.Vector3(), groundFwd = new THREE.Vector3();
const groundBasis = new THREE.Matrix4(), contacts = new Float32Array(10);
function seatVehicle(o) {
  const t = G.terrain, {left,right,near,far} = t.surface, {x:w,z:l} = o.chassis;
  const mesh = o.actor.obj, cache = o.chassis;
  // The board is static. Waiting vehicles and long-lived wrecks can reuse their support plane.
  if (cache.mesh === mesh && cache.x0 === o.pos.x && cache.z0 === o.pos.z && cache.yaw === o.yaw) return;
  cache.mesh = mesh; cache.x0 = o.pos.x; cache.z0 = o.pos.z; cache.yaw = o.yaw;
  const s = Math.sin(o.yaw), c = Math.cos(o.yaw);
  const dx = Math.abs(c)*w + Math.abs(s)*l + .08, dz = Math.abs(s)*w + Math.abs(c)*l + .08;
  const x = clamp(o.pos.x, left+dx, right-dx), z = clamp(o.pos.z, near+dz, far-dz);
  const g = t.ground(x,z);
  if (!g) return;
  // Blend the normal with a plane fitted to both tracks. Ignore drops off a ledge;
  // a single raised detail must not stand the whole model on end.
  const half = w*.9, step = l*.46;
  let across = 0, along = 0;
  for (let i=0; i<10; i++) {
    const a = i<5 ? -1 : 1, b = i%5-2, u = a*half, v = b*step;
    const h = t.height(x+c*u+s*v,z-s*u+c*v);
    const rise = contacts[i] = clamp(h-g.y, -.45, .55);
    across += a*rise; along += b*rise;
  }
  across /= 10*half; along /= 20*step;
  groundUp.set(.8*(-c*across-s*along)+.2*g.nx, 1, .8*(s*across-c*along)+.2*g.nz).normalize();
  groundFwd.set(s, 0, c);
  groundSide.crossVectors(groundUp,groundFwd).normalize();
  groundFwd.crossVectors(groundSide,groundUp);
  groundBasis.makeBasis(groundSide,groundUp,groundFwd);
  let lift = 0;
  for (let i=0; i<10; i++) {
    const u = i<5 ? -half : half, v = (i%5-2)*step;
    lift = Math.max(lift, contacts[i]-u*groundSide.y-v*groundFwd.y);
  }
  mesh.position.set(x, g.y+Math.min(lift,.4), z);
  mesh.quaternion.setFromRotationMatrix(groundBasis);
  if (o.shadow) {
    o.shadow.position.set(x,g.y+.04,z);
    o.shadow.quaternion.copy(mesh.quaternion);
  }
}

// ---------- Enemy ----------
export class Enemy extends Obj {
  constructor(modelId, lv, col, pos, yaw) {
    super();
    const info = enemyInfo(modelId, lv, col);
    const param = enemyParam(modelId, lv, col, !!G.hard);
    const showLv = info.altLv >= 0 ? info.altLv : lv;
    const folder = modelFolder(modelId, showLv);
    const liveKey = gltfs[modelKey(modelId, showLv, col)] ? modelKey(modelId, showLv, col) : modelKey(modelId, showLv, 0);
    const deadKey = modelKey(modelId, showLv, 0, true);
    const meta = model(folder, liveKey) || model(folder, modelKey(modelId, showLv, 0));
    const b = meta && meta.bounds ? meta.bounds : [[-0.5, 0, -0.5], [0.5, 1.0, 0.5]];
    // Hit radius (fcn.089810b8): 0.6 * sqrt(bboxX^2 + bboxZ^2) * hitScale; half-extent vs full-extent is unresolved (half-extent is mine).
    const hx = (b[1][0] - b[0][0]) * 0.5, hz = (b[1][2] - b[0][2]) * 0.5;
    const radius = Math.max(0.2, 0.6 * Math.hypot(hx, hz) * info.hitScale);
    const midY = (b[0][1] + b[1][1]) * 0.5;

    let hp = Math.max(param.life, 0);
    if (G.rng.percent() < 2) hp *= 2;                           // 2% double life (fcn.089810b8)

    Object.assign(this, {
      modelId, kind: modelId <= 10 ? 19 + modelId : 18, camp: 1, hitSize: 0, targetable: 10,
      counted: info.active, flying: info.flying, turret: info.turret, moveType: info.moveType,
      lv, col, showLv, info, param, deadKey,
      hp, maxHp: hp, radius, midY,
      yaw, turretYaw: yaw, turretPitch: 0,
      state: 0, reqState: 0, stateCd: 0, stateFrame: 0,
      mode: 0, timer: 0, duration: 1, tilt: 0,
      target: null, lastTarget: new THREE.Vector3(), prevTarget: new THREE.Vector3(),
      home: pos.clone(), centerPos: new THREE.Vector3(),
      patWp: 0, popDelay: 0, riseY: 0,
      hidden: info.moveType === 4,
      chainDepth: 0, deathKind: 0, dropDone: false, hitFlash: 0, wasLow: false,
      standTimer: 0, strafeTimer: 0, approachFlag: false,
      yawScanTimer: 30, yawScanSpeed: 0, pitchScanTimer: 30, pitchScanTarget: 0, pitchScanStep: 0, pitchScanIdx: -1,
      spiderSteps: 0, beeCount: 0, beeHover: 0, beeSlot: 0, beeDir: new THREE.Vector3(0, 0, 1),
      fxSlots: [], delayed: [], loopOn: false,
    });
    // Wheel/track footprint, not the upper assembly or its overhang. Display support only.
    this.chassis = modelId >= 1 && modelId <= 3 ? { x: hx, z: modelId === 2 ? -b[0][2] : hz } : null;
    this.pos.copy(pos);
    if (this.chassis) settleSpawn(this.pos);
    this.pos.y = G.terrain.height(this.pos.x, this.pos.z);
    this.prev.copy(this.pos);
    this.home.copy(this.pos);

    if (gltfs[liveKey]) {
      const once = modelId === 6 ? ['enemy_06_lv00_start'] : [];
      this.actor = new Actor(gltfs[liveKey], { once });
      scene.add(this.actor.obj);
      this.turretNode = this.findTurretNode(this.actor.obj);
      if (illustrated) dressEnemy(this.actor, modelId, lv, col, false, b);
      this.playClip('wait', 0);
    }
    this.shadow = makeShadow(info.shadowCode, info.shadowScale);
    if (this.hidden && this.actor) { this.riseY = -0.95; this.actor.obj.visible = false; }
    this.syncVisual();
  }

  findTurretNode(root) {
    if (!this.turret) return null;
    let found = null;
    root.traverse(o => { if (!found && /houdai|hodai|turret|head|cannon/i.test(o.name)) found = o; });
    return found;
  }

  playClip(suffix, fade = 4 / FPS) {
    if (!this.actor) return;
    const key = Object.keys(this.actor.actions).find(k => k.endsWith('_' + suffix));
    if (key) this.actor.play(key, fade);
  }

  centre() { return this.centerPos.set(this.pos.x, this.pos.y + this.midY, this.pos.z); }
  canMove() { return this.moveType !== 0 && this.moveType !== 4; }
  solidBody() {
    if (this.dead || this.flying || !this.counted || this.camp === 2) return false;
    return this.hp > 0 || (this.state === 7 && this.stateFrame <= 6);
  }
  hitTest(s) { return !this.hidden && !this.gone && overlap(s, this.shapeOf()); }
  forward(out) { return yawToFwd(this.turret ? this.turretYaw : this.yaw, out); }
  setState(s, cd = 1) { this.reqState = s; this.stateCd = cd; }

  // ---------- perception (fcn.08980ec0 / 089812e0 / 08980eb0 / 08980e78) ----------
  inView(T, range, half) {
    if (!T || T.gone || range <= 0) return false;
    if (G.player && G.player.stealth) { range *= 0.75; half *= 0.75; }
    const dx = T.pos.x - this.pos.x, dy = T.pos.y - this.pos.y, dz = T.pos.z - this.pos.z;
    if (dx * dx + dy * dy + dz * dz >= range * range) return false;
    const hlen = Math.hypot(dx, dz);
    if (hlen < 1e-4) return true;
    const f = this.forward(tmpA);
    const dot = clamp((f.x * dx + f.z * dz) / hlen, -1, 1);
    return Math.acos(dot) < half;
  }
  search() {
    if (!this.param.attackBits) return null;
    const p = G.player;
    return this.inView(p, this.param.viewA, this.param.angA) ? p : null;
  }
  keep(T) { return this.inView(T, this.param.viewD, this.param.angD); }
  canAttack(T) { return !!this.param.attackBits && this.inView(T, this.param.viewA, this.param.angA); }

  // ---------- damage and alert (fcn.0897f080 / 0897f280) ----------
  takeHit(info, attacker) {
    if (this.hidden || this.gone) return false;
    const wasLow = this.hp <= this.maxHp / 3;
    this.hp = Math.max(0, this.hp - Math.round(info.damage || 0));
    if (this.hp > 0) {
      this.hitFlash = 6 + (this.hitFlash & 1);
    } else {
      let dk = 0;
      if (attacker && attacker.camp === this.camp) dk = 0x12;
      else if (G.ridingRobot && G.ridingRobot() && attacker && (attacker.kind === 2 || attacker.kind === 5)) dk = 0x10;
      else if (attacker) dk = attacker.kind | 0;
      this.deathKind = dk;
      this.setState(7, 1);
    }
    if (this.hp <= this.maxHp / 3 && !wasLow && !this.wasLow) {
      this.wasLow = true;
      this.attachSmoke(this.flying ? 2 : 1);
    }
    if (info.alert && this.state !== 4 && attacker) {
      this.alertedByAlly(attacker.pos, attacker);
    }
    return true;
  }

  attachSmoke(count) {
    for (let i = 0; i < count; i++) {
      const fx = G.fx.effect(0, matrixAt(this.centre()), 0.55);
      if (fx) this.fxSlots.push(fx);
    }
  }

  alertedByAlly(pos, other) {
    if (!other || other.camp !== this.camp || !this.canMove() || this.hidden || this.gone || this.state === 4) return;
    this.setState(3, 1);
    this.lastTarget.copy(pos);
    if (this.counted && this.param.attackBits) {
      tmpA.subVectors(this.pos, pos); tmpA.y = 0;
      if (tmpA.lengthSq() > 1e-6) tmpA.normalize().multiplyScalar(this.param.run);
      this.prevTarget.copy(pos).add(tmpA);
    } else {
      this.prevTarget.copy(this.pos);
    }
  }

  shoutAlert(extraR) {
    for (const o of G.world.list) {
      if (o === this || o.camp !== this.camp || o.gone || !(o instanceof Enemy)) continue;
      const R = this.radius + o.radius + extraR;
      const dx = o.pos.x - this.pos.x, dz = o.pos.z - this.pos.z;
      if (dx * dx + dz * dz < R * R) o.alertedByAlly(this.lastTarget, this);
    }
  }

  // ---------- movement (fcn.0897e378 / 0897d690 / 0897dce8 / 08981448) ----------
  attackRange() {
    const dy = this.target ? Math.abs(this.target.pos.y - this.pos.y) : 0;
    return this.radius + 3 + (this.flying || this.turret ? 0.5 * dy : 0);
  }

  turnToward(dx, dz, maxTurn, refYaw) {
    const want = dirToYaw(dx, dz);
    const diff = wrap(want - refYaw);
    const next = Math.abs(diff) > maxTurn ? wrap(refYaw + Math.sign(diff) * maxTurn) : want;
    return next;
  }

  approach(strafeFlag) {
    if (!this.canMove()) return;
    const dest = tmpA;
    if (this.state === 4 && this.target && !this.target.gone) {
      dest.copy(this.target.pos);
    } else {
      dest.copy(this.lastTarget).addScaledVector(tmpB.subVectors(this.lastTarget, this.prevTarget), 1);
      this.prevTarget.copy(this.lastTarget); this.lastTarget.copy(dest);
    }
    let dx = dest.x - this.pos.x, dz = dest.z - this.pos.z;
    const d2 = dx * dx + dz * dz;
    const len = Math.sqrt(d2);
    if (len < 1e-4) { dx = Math.sin(this.yaw); dz = Math.cos(this.yaw); } else { dx /= len; dz /= len; }

    // Bee orbit (moveType 5 in state 4): 8 slots x 16 frames around target at 3.5 m
    if (this.moveType === 5 && this.state === 4 && this.target) {
      if (this.beeHover > 0) { this.beeHover--; this.vel.set(0, 0, 0); return; }
      if (++this.beeCount > 15) {
        this.beeCount = 0;
        this.beeSlot = (this.beeSlot + 1) & 7;
        if (this.beeSlot === 0 || this.beeSlot === 4) {
          this.beeHover = 1; this.beeCount = 15; this.beeDir.set(0, 0, 0); this.vel.set(0, 0, 0); return;
        }
        const a = [45, 90, 180, 315][G.rng.int(4)] * DEG + this.beeSlot * (Math.PI / 4);
        const ox = this.target.pos.x + Math.sin(a) * 3.5, oz = this.target.pos.z + Math.cos(a) * 3.5;
        const bx = ox - this.pos.x, bz = oz - this.pos.z, bl = Math.hypot(bx, bz) || 1;
        this.beeDir.set(bx / bl, 0, bz / bl);
      }
      let spd = this.param.run;
      if (((this.beeSlot === 1 || this.beeSlot === 5) && this.beeCount < 13) ||
          ((this.beeSlot === 3 || this.beeSlot === 7) && this.beeCount > 2)) spd *= 0.15;
      this.applyMove(this.beeDir.x * spd, this.beeDir.z * spd, false);
      return;
    }

    let spd = this.param.run;
    const closeR = this.attackRange() + this.radius;
    const close = d2 < closeR * closeR;
    let strafe = close && this.moveType === 3 && !(this.flying && this.standTimer > 0);
    if (strafe) {
      const rx = -dz, rz = dx; dx = rx; dz = rz;                 // orbit 90 deg around target
    } else if (close) {
      if (this.turret) spd *= 0.3;                               // 戦車 / クモ creep in range
    }
    if (this.moveType !== 3) {
      const nextYaw = this.turnToward(dx, dz, this.turret ? this.param.turretRot : this.param.rot, this.yaw);
      dx = Math.sin(nextYaw); dz = Math.cos(nextYaw);
    }
    this.applyMove(dx * spd, dz * spd, close && !strafe && !this.turret);
  }

  applyMove(vx, vz, stop) {
    const mag = Math.hypot(vx, vz);
    const dx = mag > 1e-6 ? vx / mag : Math.sin(this.yaw);
    const dz = mag > 1e-6 ? vz / mag : Math.cos(this.yaw);

    if (this.turret && (stop || this.state === 4)) {
      const want = dirToYaw(dx, dz), diff = wrap(want - this.turretYaw);
      if (Math.abs(diff) >= 0.1 * DEG) {
        this.turretYaw = Math.abs(diff) > this.param.turretRot
          ? wrap(this.turretYaw + Math.sign(diff) * this.param.turretRot) : want;
      }
      if (this.modelId !== 9 && stop) { this.vel.set(0, 0, 0); return; }
    }
    if (!stop && (this.flying || this.hp > this.maxHp / 3)) {   // ground units at <= 1/3 life cannot move
      const cur = Math.hypot(this.vel.x, this.vel.z);
      const spd = clamp(cur + this.param.accel, 0, mag);
      this.vel.set(dx * spd, 0, dz * spd);
      if (mag > 1e-5) {
        this.yaw = dirToYaw(dx, dz);
        if (!this.turret) this.turretYaw = this.yaw;
      }
    } else {
      this.vel.set(0, 0, 0);
    }
  }

  patrolStep() {
    if (!this.canMove()) return;
    if (this.param.patType === 3) {                             // flyers drift toward player at walk speed
      const p = G.player;
      if (!p) return;
      const dx = p.pos.x - this.pos.x, dz = p.pos.z - this.pos.z, l = Math.hypot(dx, dz) || 1;
      this.applyMove(dx / l * this.param.walk, dz / l * this.param.walk, false);
      return;
    }
    const pat = PAT[Math.min(this.param.patNo, PAT.length - 1)];
    let wx = this.home.x + pat[this.patWp][0], wz = this.home.z + pat[this.patWp][1];
    let dx = wx - this.pos.x, dz = wz - this.pos.z;
    if (dx * dx + dz * dz < 0.04) {
      this.patWp = (this.patWp + 1) & 3;
      wx = this.home.x + pat[this.patWp][0]; wz = this.home.z + pat[this.patWp][1];
      dx = wx - this.pos.x; dz = wz - this.pos.z;
    }
    const nextYaw = this.turnToward(dx, dz, this.param.rot, this.yaw);
    this.applyMove(Math.sin(nextYaw) * this.param.walk, Math.cos(nextYaw) * this.param.walk, false);
  }

  // ---------- attacks (fcn.089821a8 / 089829a0 / 089831e8) ----------
  muzzlePos(out) {
    const f = this.forward(tmpB);
    return out.set(this.pos.x + f.x * this.radius * 0.9, this.pos.y + this.midY, this.pos.z + f.z * this.radius * 0.9);
  }

  aimTurretBallistic() {                                        // fcn.08981a98
    const muz = this.muzzlePos(tmpA), tgt = this.lastTarget;
    const dx = tgt.x - muz.x, dz = tgt.z - muz.z, dy = tgt.y - muz.y;
    const dist = Math.hypot(dx, dz);
    this.turretYaw = dirToYaw(dx, dz) + randRange(-this.param.bzDev, this.param.bzDev);
    const v = 0.5 * B.bzSpeed, g = B.g;
    const h = dy > 0 ? clamp(0.9 * dist - dy, 0.1, 100) : dist;
    const arg = (h * 0.4 * g) / (v * v);
    this.turretPitch = arg <= 1 && arg >= -1 ? Math.acos(arg) * 0.5 : 20 * DEG;
  }

  fireMG() {                                                    // fcn.089821a8: 1 bullet/frame
    const muz = this.muzzlePos(tmpA);
    const dir = tmpB.subVectors(this.lastTarget, muz);
    const hdist = Math.hypot(dir.x, dir.z);
    if (hdist > 0.01) dir.y += 1 / hdist;                       // slight upward lift in game -> +Y in web
    if (dir.lengthSq() < 1e-6) this.forward(dir); else dir.normalize();

    if (this.stateFrame % 4 === 0) G.fx.flash(matrixAt(muz, dir), 0.35, 0.35, G.rng.unit() * TAU, 2);

    const yawOff = randRange(-this.param.mgDev, this.param.mgDev);
    let pitchOff = 0;
    if (this.kind !== 0x1a) {                                   // UFO: no sweep
      const t = clamp(Math.acos(clamp(dir.y, 0, 1)) / (Math.PI / 2), 0, 1);
      const T = 30 * DEG * t;
      pitchOff = -T + 2 * T * this.tilt;
    }
    const baseYaw = dirToYaw(dir.x, dir.z) + yawOff;
    const basePitch = Math.asin(clamp(dir.y, -1, 1)) + pitchOff;
    const cp = Math.cos(basePitch);
    const fwd = new THREE.Vector3(Math.sin(baseYaw) * cp, Math.sin(basePitch), Math.cos(baseYaw) * cp);

    const stage = G.attackStage ? G.attackStage() : 0;
    const isUFO = this.kind === 0x1a;
    G.world.add(new Tracer({
      camp: 1, level: clamp(this.lv + stage, 0, 4), hitSize: 10,
      pos: muz.clone(), fwd, scale: 1, speedF: isUFO ? 0.65 : 0.5, gravF: isUFO ? 1.0 : 0.2,
      life: this.param.mgLife, colour: 1,
    }));
    const snd = MG_SE[clamp(this.modelId, 0, 9)];
    if (snd && this.stateFrame % 2 === 0) se(snd, 0.45);        // throttle every 2 frames so WebAudio stays clean
  }

  fireBazooka() {                                               // fcn.089829a0
    const muz = this.muzzlePos(new THREE.Vector3());
    const stage = G.attackStage ? G.attackStage() : 0;
    const lvl = clamp(this.lv + stage, 0, 4);
    const toP = tmpA.subVectors(this.lastTarget, muz);
    const hYaw = toP.x * toP.x + toP.z * toP.z > 1e-4 ? dirToYaw(toP.x, toP.z) : this.turretYaw;

    const launch = (yaw, pitch, modelIdx, speedF, gravF, delay) => {
      const cp = Math.cos(pitch);
      const fwd = new THREE.Vector3(Math.sin(yaw) * cp, Math.sin(pitch), Math.cos(yaw) * cp);
      const rec = {
        camp: 1, level: lvl, pos: muz.clone(), fwd, scale: 1, speedF, gravF,
        life: 0, radiusIdx: 0, model: modelIdx, scorch: false,
      };
      if (delay > 0) this.delayed.push({ delay, run: () => G.world.add(new Rocket(rec)) });
      else G.world.add(new Rocket(rec));
    };

    G.fx.flash(matrixAt(muz, yawToFwd(hYaw, tmpB)), 0.7, 0.7, 0, 4);
    if (this.kind === 0x1a) {                                   // UFO: 2 rockets (0 deg, +-15 deg)
      const side = G.rng.unit() < 0.5 ? 15 * DEG : -15 * DEG;
      const pitch = Math.atan2(toP.y, Math.hypot(toP.x, toP.z) || 1);
      launch(hYaw, pitch, 2, 0.6, 0.05, 0);
      launch(hYaw + side, pitch, 2, 0.6, 0.05, 2);
    } else if (this.kind === 0x1b) {                            // カミナリ様: 3 rockets (0, +15, -15)
      const pitch = Math.atan2(toP.y, Math.hypot(toP.x, toP.z) || 1);
      launch(hYaw, pitch, 3, 0.6, 0.05, 0);
      launch(hYaw + 15 * DEG, pitch, 3, 0.6, 0.05, 2);
      launch(hYaw - 15 * DEG, pitch, 3, 0.6, 0.05, 2);
    } else {                                                    // 戦車 / 砲台: 1 rocket
      const yaw = (this.turret ? this.turretYaw : this.yaw) + randRange(-this.param.bzDev, this.param.bzDev);
      const pitch = this.turret ? this.turretPitch : 12 * DEG;
      launch(yaw, pitch, 0, 0.5, 0.4, 0);
    }
    se(this.flying ? 0x15 : 0x21, 0.7);
  }

  fireLightning() {                                             // fcn.089831e8: ヘリ L2 missile strike
    const muz = this.muzzlePos(new THREE.Vector3());
    const tgt = this.lastTarget.clone().addScaledVector(tmpA.subVectors(this.lastTarget, this.prevTarget), 10);
    const a = G.rng.unit() * TAU, rad = G.rng.unit();
    tgt.x += Math.cos(a) * rad; tgt.z += Math.sin(a) * rad;
    tgt.y = G.terrain.height(tgt.x, tgt.z);
    const fwd = new THREE.Vector3(Math.sin(this.yaw) * 0.4, 0.9, Math.cos(this.yaw) * 0.4).normalize();
    G.world.add(new Missile({
      camp: 1, level: clamp(this.lv, 0, 4), pos: muz, fwd, target: tgt,
      scale: 1, speedF: 0.5, gravF: 0.25, life: 0, scorch: false,
    }));
    se(0x21, 0.7);
  }

  // ---------- state handlers (fcn.0897c2d0..0897d0e0) ----------
  flyerTimers(stand) {
    if (stand) { this.standTimer = randIntRange(30, 90); this.strafeTimer = 0; }
    else { this.strafeTimer = randIntRange(120, 270); this.standTimer = 0; }
  }

  stateAppear() {
    if (this.stateFrame === 0 && this.moveType === 4) this.mode = 8;
    if (this.stateFrame >= 3) this.setState(1, 1);
  }

  stateWait() {
    if (this.stateFrame === 0) { this.timer = 0; if (!this.hidden) this.mode = 0; this.vel.set(0, 0, 0); }
    if (this.hidden) {
      if (this.mode === 9) {                                    // rising out of the ground
        this.riseY = Math.min(0, this.riseY + 0.06);
        if (this.riseY >= 0) { this.hidden = false; this.setState(4, 1); }
        return;
      }
      if (this.popDelay > 0) {
        if (--this.popDelay === 0) {
          this.mode = 9;
          if (this.actor) { this.actor.obj.visible = true; this.playClip('start', 0); }
          G.fx.effect(13, matrixAt(this.pos), 1.0); se(0x1e, 0.8);
        }
        return;
      }
    }
    const T = this.search();
    if (!T) {
      if (this.param.patType && this.param.patWait <= this.stateFrame) this.setState(2, 1);
    } else {
      this.target = T; this.lastTarget.copy(T.centre()); this.prevTarget.copy(T.centre());
      if (!this.hidden) this.setState(4, 1);
      else if (this.mode !== 9) { this.popDelay = 30; G.fx.effect(12, matrixAt(this.pos), 1.0); se(0x1d, 0.8); }
    }
  }

  statePatrol() {
    if (this.stateFrame === 0) this.mode = 0;
    this.patrolStep();
    const T = this.search();
    if (T) { this.target = T; this.lastTarget.copy(T.centre()); this.prevTarget.copy(T.centre()); this.setState(4, 1); }
    else if (this.param.patTime <= this.stateFrame) this.setState(1, 1);
  }

  stateAlerted() {
    if (this.stateFrame === 0) this.mode = 3;
    this.approach(this.stateFrame === 0);
    if (this.stateFrame % 150 === 30) this.shoutAlert(2);
    const T = this.search();
    if (T) { this.target = T; this.setState(4, 1); }
    else if (this.param.chaseTime <= this.stateFrame) this.setState(6, 1);
  }

  stateAttack() {
    if (this.stateFrame === 0) {
      if (this.moveType !== 4) this.timer = randIntRange(this.param.mgIntS, this.param.mgIntL) >> 1;
      this.flyerTimers(false);
    }
    if (this.mode >= 4 && this.mode <= 6) {                     // firing: flyers keep strafing, ground units hold
      if (this.flying) this.approach(false);
      else this.vel.set(0, 0, 0);
      return;
    }
    if (this.flying && this.moveType !== 5) {
      if (this.standTimer > 0) { if (--this.standTimer === 0) this.flyerTimers(false); }
      else if (this.strafeTimer > 0) { if (--this.strafeTimer === 0) this.flyerTimers(true); }
    }
    if (this.modelId === 9) {                                   // クモ: walk anim + step sound every 4 frames
      const moving = this.vel.lengthSq() > 1e-5;
      this.mode = moving ? 2 : 0;
      if (moving && ++this.spiderSteps % 4 === 0) se(0x2e, 0.35);
    }

    const T = this.target || G.player;
    if (!this.canAttack(T)) {
      if (this.keep(T)) {
        this.approach(this.approachFlag);
        this.mode = 2; this.approachFlag = false;
      }
    } else {
      if (this.timer >= 1) {
        this.timer--;
        this.approach((this.timer & 4) !== 0);
        if (this.turret && this.timer === 30) this.aimTurretBallistic();
      }
      if (this.timer < 1) {
        const bits = this.param.attackBits;
        if (bits & 1) {
          this.mode = 4; this.duration = this.timer = Math.max(1, randIntRange(this.param.mgFireS, this.param.mgFireL));
          this.playClip('attack', 0);
        } else if (bits & 2) {
          this.mode = 5; this.duration = this.timer = 30;
          this.playClip('attack', 0); this.fireBazooka();
        } else if (bits & 4) {
          this.mode = 6; this.duration = this.timer = 30;
          this.fireLightning();
        }
      }
      this.approachFlag = true;
    }

    if (!this.keep(T)) {
      this.setState(5, 1);
    } else if (T) {
      this.prevTarget.copy(this.lastTarget); this.lastTarget.copy(T.centre());
      if (this.stateFrame % 150 === 30) this.shoutAlert(4);
    }
  }

  stateChase() {
    if (this.stateFrame === 0) this.mode = 3;
    this.approach(this.stateFrame === 0);
    const T = this.search();
    this.target = T;
    if (T) this.setState(4, 1);
    else if (this.param.chaseTime <= this.stateFrame) this.setState(6, 1);
  }

  stateGoHome() {
    if (this.stateFrame === 0) { this.lastTarget.copy(this.home); this.prevTarget.copy(this.home); this.mode = 0; }
    this.approach(false);
    const T = this.search();
    if (T) { this.target = T; this.setState(4, 1); }
    else {
      const dx = this.pos.x - this.home.x, dz = this.pos.z - this.home.z;
      if (dx * dx + dz * dz < 4) this.setState(1, 1);
    }
  }

  stateDeath() {                                                // fcn.0897d0e0
    const ground = !this.flying || this.kind === 0x1b;
    const bee = this.kind === 0x1d;
    if (this.stateFrame === 0) {
      this.vel.set(0, 0, 0); this.mode = 7; this.hitFlash = 0; this.delayed.length = 0;
      if (ground && this.kind !== 0x1b) G.fx.effect(7, matrixAt(this.centre()), 1.0);
      this.swapDeadModel();
      if (!this.flying) {
        const wreck = G.fx.effect(0, matrixAt(this.pos), 0.9);
        if (wreck) this.fxSlots.push(wreck);
      }
      if (!this.flying || bee) this.burstDebris();
      se(24, 0.75);                                             // table 0x89aecf0 clamped to index 0 -> always 24
      addScore(this.param.score);
      G.fx.pop(String(this.param.score), this.centre(), SCORE_COLORS[this.param.scoreCol] || SCORE_COLORS[0]);
      if (this.counted && G.addKill) G.addKill(this.kind, this.deathKind);
      if (ground || bee) this.doDrop();                         // 0897d2ac: even the bee consumes an empty roll
    }
    if (this.stateFrame === 3) this.sympatheticBlast();         // 誘爆
    if (this.stateFrame === 20 && this.flying && this.kind !== 0x1b && !bee) {
      this.doDrop(); se(0x18, 0.8);
      G.fx.effect(7, matrixAt(this.centre()), 1.2);
      this.burstDebris();
    }
    // Clear the picture as the loot lands, but keep the original spawn reservation.
    if (this.stateFrame === (this.flying ? 240 : 12)) this.clearFx();
    if (!this.flying && this.actor && this.stateFrame >= 12) {
      const t = (this.stateFrame - 12) / 12;
      if (t < 1) this.actor.obj.scale.setScalar(1 - t*t*(3 - 2*t));
      else {
        scene.remove(this.actor.obj);
        this.actor = this.turretNode = null;
        if (this.chassis) this.chassis.mesh = null;
      }
    }
    if (this.stateFrame >= 600) this.dead = true;               // 20 s corpse blocks spawn point, then removed
  }

  swapDeadModel() {
    if (this.actor) { scene.remove(this.actor.obj); this.actor = null; }
    if (this.shadow) { scene.remove(this.shadow); this.shadow = null; }
    const g = gltfs[this.deadKey];
    if (!g) return;
    const clips = g.animations.map(c => c.name.split('/').pop());
    this.actor = new Actor(g, { once: clips });
    if (illustrated) {
      const b = model(modelFolder(this.modelId, this.showLv), this.deadKey).bounds;
      dressEnemy(this.actor, this.modelId, this.lv, this.col, true, b);
    }
    scene.add(this.actor.obj);
    if (clips.length) this.actor.play(clips[0], 0);
    const dc = this.info.deadColor;
    if (dc[3] >= 0) {
      // Blend toward 死亡カラー by its 4th component (small values 0.05..0.09 -> dark charred tint; my interpretation)
      const k = clamp(dc[3] * 6, 0.25, 0.7);
      TINT.setRGB(1 - k + dc[0] * k, 1 - k + dc[1] * k, 1 - k + dc[2] * k);
      this.actor.setTint(TINT);
    } else {
      this.actor.setTint(TINT.setRGB(0.45, 0.45, 0.48));
    }
    this.syncVisual();
  }

  burstDebris() {
    const p = this.centre();
    for (let i = 0; i < 4; i++) {
      tmpA.set(p.x + randRange(-0.4, 0.4), p.y + randRange(0, 0.4), p.z + randRange(-0.4, 0.4));
      G.fx.puff(tmpA, 7, 0, 18 + G.rng.int(10), 0.2, 0.7, 0.2, 0.7, 0.04);
    }
  }

  sympatheticBlast() {                                          // state 7 frame 3: 誘爆
    if (this.param.synDmg <= 0) return;
    const scale = 0.3 + (this.chainDepth / 4) * 0.4;
    const myC = this.centre();
    for (const o of G.world.list) {
      if (o === this || o.gone || o.targetable <= 0) continue;
      let R = this.param.synDist + this.radius + o.radius;
      if (o.camp === 0) R *= scale;
      const oc = o.centre();
      const dx = myC.x - oc.x, dz = myC.z - oc.z;
      let d2 = dx * dx + dz * dz;
      if (this.kind === 0x17 && (o.kind === 0x18 || o.kind === 0x1a || o.kind === 0x1b)) d2 *= 0.8;
      if (d2 < R * R) {
        if (o.takeHit({ level: 0, damage: this.param.synDmg, at: oc, attacker: this, alert: 0 }, this)) {
          if (o instanceof Enemy) o.chainDepth = this.chainDepth + 1;
        }
      }
    }
  }

  doDrop() {
    if (this.dropDone) return;
    this.dropDone = true;
    if (G.dropItems) G.dropItems(this);
  }

  clearFx() { for (const f of this.fxSlots) G.fx.kill(f); this.fxSlots.length = 0; }

  // ---------- common frame (fcn.0897f5c8) ----------
  commonFrame() {
    // delayed shots (UFO 2nd rocket, カミナリ様 2nd/3rd)
    for (let i = this.delayed.length - 1; i >= 0; i--) {
      if (--this.delayed[i].delay <= 0) { const d = this.delayed.splice(i, 1)[0]; if (!this.gone) d.run(); }
    }

    // 0897f5c8: validate the combined move, including contact resolution, before committing XYZ.
    let nx = clamp(this.pos.x + this.vel.x, -LIMIT + 1, LIMIT - 1);
    let nz = clamp(this.pos.z + this.vel.z, -LIMIT + 1, LIMIT - 1);

    // solid body push-out (vt+0x14)
    if (this.solidBody()) {
      for (const o of G.world.list) {
        if (o === this || !(o instanceof Enemy) || !o.solidBody()) continue;
        const dx = nx - o.pos.x, dz = nz - o.pos.z;
        const minD = this.radius + o.radius, d2 = dx * dx + dz * dz;
        if (d2 > 1e-6 && d2 < minD * minD) {
          const d = Math.sqrt(d2), push = (minD - d) * 0.5;
          nx += (dx / d) * push; nz += (dz / d) * push;
        }
      }
    }
    if (this.flying) this.pos.set(nx, this.pos.y, nz);
    else if (nx !== this.pos.x || nz !== this.pos.z) {
      const g = G.terrain.enemyGround(nx, nz);
      if (g) this.pos.set(nx, g.y, nz);
    }

    // attack mode timers (mode 4 MG, 5 bazooka, 6 lightning)
    if (!this.gone) {
      if (this.mode === 4) {
        if (this.timer >= 1) {
          this.tilt = clamp(1 - this.timer / Math.max(this.duration, 1), 0, 1);
          this.fireMG();
        }
        if (--this.timer < 1) { this.mode = 0; this.timer = randIntRange(this.param.mgIntS, this.param.mgIntL); this.playClip('wait'); }
      } else if (this.mode === 5) {
        if (--this.timer < 1) { this.mode = 0; this.timer = randIntRange(this.param.bzIntS, this.param.bzIntL); this.playClip('wait'); }
      } else if (this.mode === 6) {
        if (--this.timer < 1) { this.mode = 0; this.timer = randIntRange(this.param.bzIntS, this.param.bzIntL); }
      }

      // spider walk/run animation selection
      if (this.modelId === 9) {
        if (this.vel.lengthSq() > 1e-5) this.playClip(this.state === 5 || this.state === 3 ? 'run' : 'walk');
        else this.playClip('wait');
      }

      // turret idle scan (砲台 types outside appear/attack/death)
      if (this.turret && this.state !== 0 && this.state !== 4 && this.state !== 7) {
        if (--this.yawScanTimer < 1) {
          this.yawScanTimer = Math.round(15 * (1 + G.rng.unit() * 3));
          this.yawScanSpeed = G.rng.unit() < 0.5 ? 0 : G.rng.sign() * this.param.turretRot * 0.4;
        }
        this.turretYaw = wrap(this.turretYaw + this.yawScanSpeed);
        if (--this.pitchScanTimer < 1) {
          this.pitchScanTimer = Math.round(15 * (1 + G.rng.unit() * 3));
          this.pitchScanStep = G.rng.unit() < 0.4 ? this.param.turretRot : 0;
          let r = G.rng.unit(), idx = 0;
          for (let i = 0; i < PITCH_PROB.length; i++) { r -= PITCH_PROB[i]; if (r <= 0) { idx = i; break; } }
          if (idx === this.pitchScanIdx) idx = (idx + 1) & 3;
          this.pitchScanIdx = idx; this.pitchScanTarget = PITCH_CAND[idx];
        }
        if (this.pitchScanStep > 0) {
          const d = this.pitchScanTarget - this.turretPitch;
          this.turretPitch += Math.abs(d) > this.pitchScanStep ? Math.sign(d) * this.pitchScanStep : d;
        }
      }

      // hit flash (6..7 frames)
      if (this.hitFlash > 0 && this.actor) {
        this.hitFlash--;
        this.actor.setTint(this.hitFlash & 1 ? FLASH : WHITE);
      }
    }

    if (this.actor) this.actor.update();
    for (const fx of this.fxSlots) fx.M.setPosition(this.centre());
    this.syncVisual();
  }

  syncVisual() {
    if (this.actor) {
      if (this.chassis) seatVehicle(this);
      else {
        this.actor.obj.position.set(this.pos.x, this.pos.y + this.riseY, this.pos.z);
        this.actor.obj.rotation.set(0, this.yaw, 0);
      }
      if (this.turretNode) this.turretNode.rotation.y = wrap(this.turretYaw - this.yaw);
      this.actor.paintMotion?.(this);
    }
    if (this.shadow && !this.chassis) {
      const gy = G.terrain.height(this.pos.x, this.pos.z);
      this.shadow.position.set(this.pos.x, gy + 0.04, this.pos.z);
      this.shadow.rotation.y = this.yaw;
      this.shadow.visible = !this.hidden;
    }
  }

  step() {                                                      // fcn.0897bdd0
    if (this.reqState !== this.state) {
      if (--this.stateCd <= 0) { this.state = this.reqState; this.stateFrame = 0; }
      else this.stateFrame++;
    } else {
      this.stateFrame++;
    }
    if (this.state === 6) this.stateGoHome();
    else if (this.state === 7) this.stateDeath();
    else if (!this.gone) {
      switch (this.state) {
        case 0: this.stateAppear(); break;
        case 1: this.stateWait(); break;
        case 2: this.statePatrol(); break;
        case 3: this.stateAlerted(); break;
        case 4: this.stateAttack(); break;
        case 5: this.stateChase(); break;
      }
    }
    this.commonFrame();
  }

  dispose() {
    this.clearFx();
    if (this.actor) scene.remove(this.actor.obj);
    if (this.shadow) scene.remove(this.shadow);
  }
}

// ---------- Spawner (P, fcn.089870b0 / 08988400 / 089890f8 / 08989d10) ----------
export const BIN_NAMES = ['N', 'E', 'W', 'S', 'NE', 'NW', 'SE', 'SW'];   // table 0x89b1f10
export class Spawner {
  constructor() {
    this.groups = []; this.tier = 0; this.lastGroup = 0;
    this.specialOn = false; this.specialTimer = 150; this.specialType = 5;
    this.enabled = true; this.seCooldown = 0; this.center = new THREE.Vector3();
  }

  init(field) {
    // Mutable copy of the 6 spawn groups (wave replacements rewrite 車 -> クモ/ハチ for the rest of the run)
    this.groups = field.spawns.map(g => g.map(p => ({ type: p[0], pos: new THREE.Vector3(p[1], p[2], p[3]), face: p[4] })));
    this.tier = 0; this.lastGroup = 0;
    this.specialOn = false; this.specialTimer = 150; this.enabled = true; this.seCooldown = 0;
    this.center.set(-field.center[0], 0, field.center[1]);

    // Special flyer type fixed for the whole run (0x89ae3d8, fcn.0896b920)
    const r = G.rng.percent();
    if (G.hard) this.specialType = r < 10 ? 8 : r < 40 ? 7 : 5;
    else this.specialType = r < 2 ? 8 : r < 10 ? 7 : 5;

    // Initial placement: every point of group 0
    for (const pt of this.groups[0]) {
      if (pt.type >= 0) this.spawnAt(pt.type, pt.pos, pt.face);
    }
  }

  enableSpecialFlyer() { this.specialOn = true; }

  spawnAt(modelId, pos, face) {
    const row = LEVELS[this.tier] || LEVELS[0];
    const cell = row.cells[modelId] || 0;
    const lv = Math.floor(cell / 100), col = cell % 100;
    return G.world.add(new Enemy(modelId, lv, col, pos, face));
  }

  refill() {                                                    // fcn.089890f8
    const p = G.player;
    if (!p) return 8;
    const maxGroup = this.tier < 3 ? 2 : this.tier < 6 ? 4 : 6;
    let g = Math.floor((maxGroup - 1.00002) * G.rng.unit());
    if (g === this.lastGroup) g = maxGroup - 1;
    this.lastGroup = g;

    const pts = this.groups[g] || [];
    const bins = [[], [], [], [], [], [], [], []];
    for (let i = 0; i < pts.length; i++) {
      const pt = pts[i];
      if (pt.type < 0) continue;
      const dx = pt.pos.x - p.pos.x, dz = pt.pos.z - p.pos.z;
      if (dx * dx + dz * dz < 100) continue;                    // >= 10 m from player
      let blocked = false;
      for (const o of G.world.list) {
        if (o.dead) continue;                                   // corpses (hp <= 0, !dead) still block
        const bx = pt.pos.x - o.pos.x, bz = pt.pos.z - o.pos.z, r = o.radius + 1;
        if (bx * bx + bz * bz < r * r) { blocked = true; break; }
      }
      if (blocked) continue;

      // Exact bin classification of fcn.089890f8 in game axes (gameX = -webX, gameZ = webZ)
      const a = Math.atan2(dz, -dx);                            // [-pi, pi]
      if (a >= -2.3561945 && a < -0.7853982) bins[0].push(i);   // N
      else if (a >= -0.7853982 && a < 0.7853982) bins[2].push(i); // W
      else bins[1].push(i);                                     // E (original duplicate condition leaves bin 3 empty)

      if (a >= -Math.PI && a < -Math.PI / 2) bins[4].push(i);   // NE
      else if (a >= -Math.PI / 2 && a < 0) bins[5].push(i);     // NW
      else if (a >= 0 && a < Math.PI / 2) bins[7].push(i);      // SW
      else bins[6].push(i);                                     // SE
    }

    let best = 0;
    for (let b = 1; b < 8; b++) if (bins[b].length > bins[best].length) best = b;
    if (bins[best].length === 0) return 8;                      // none free (returning 8 avoids an empty direction notice)

    // 31% wave: replaces 車 (type 1) points in the chosen sector for the rest of the game
    let wave = 0;                                               // 0 none, 1 both, 2 spider, 3 bee
    if (G.rng.percent() < 31) {
      const w = G.rng.percent();
      wave = w <= 20 ? 1 : w <= 60 ? 2 : 3;
    }
    let n = 0;
    for (const idx of bins[best]) {
      const pt = pts[idx];
      if (pt.type === 1 && wave) {
        pt.type = wave === 1 ? ((n++ & 1) ? 9 : 10) : wave === 2 ? 9 : 10;
      }
      this.spawnAt(pt.type, pt.pos, pt.face);
    }
    return best;
  }

  specialFlyer() {                                              // fcn.08989d10
    if (!this.specialOn || !G.player) return;
    if (this.specialTimer === 0) {
      const p = G.player;
      let ox = this.center.x - p.pos.x, oz = this.center.z - p.pos.z;
      const l = Math.hypot(ox, oz);
      if (l > 1e-4) { ox = ox / l * 10; oz = oz / l * 10; } else { ox = 10; oz = 0; }
      const pos = new THREE.Vector3(this.center.x + ox, 0, this.center.z + oz);
      const face = dirToYaw(p.pos.x - pos.x, p.pos.z - pos.z);
      this.spawnAt(this.specialType, pos, face);
    }
    this.specialTimer--;
    if (this.specialTimer < -30 && (-this.specialTimer) % 150 === 0) {
      const anyFlyer = G.world.list.some(o => !o.gone && (o.kind === 0x18 || o.kind === 0x1a || o.kind === 0x1b));
      if (!anyFlyer) this.specialTimer = Math.round(2700 + G.rng.unit() * 1800);   // 90..150 s
    }
  }

  step() {                                                      // fcn.08977258
    this.tier = enemyTier(G.stats.kills);
    let dir = 8;
    if (this.seCooldown > 0) this.seCooldown--;
    if (this.enabled) {
      const alive = G.world.counted(1);
      if (alive >= 1 && alive < 30) {
        dir = this.refill();
        if (dir !== 8 && !(this.seCooldown > 0)) { se(0x26, 0.5); this.seCooldown = 60; }   // 2 s throttle: mine
      }
      this.specialFlyer();
    }
    return dir;
  }
}
