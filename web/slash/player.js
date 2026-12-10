// 爽快痛快！蔬菜斬呀斬 (slash) -- the cook (pc02_model) and the weapon in the right hand: the state machine, the combos,
// the technical input, the damage rules. Every address is slash.ovl (Ghidra address = real virtual address, base 0x0896b200):
// the player update 0x0897ddc8, the state setter 0x089843a8, the damage function 0x08984028, the motion table 0x089a1210.
import * as THREE from 'three';
import { FPS, G, clamp, BIT, pad, tmpA, tmpB } from './common.js';
import { Actor, loadModel, se } from './render.js';

export const WEAPONS = [null, 'weapon01', 'weapon02', 'weapon03', 'weapon04', 'weapon05'];   // param rows 187-196: 包丁 長剣 フォーク フライパン バット
export const WEAPON_TW = ['', '菜刀', '长剑', '叉子', '平底锅', '球棒'];
const COL = n => G.data.params[n][2];          // a param.csv column that is the same in and out of a mass spawn
const BOUNDS = 9.5;                            // the clamp of 0x0897b138: x and z stay within the table

// engine motion index -> clip name (the pointer table 0x089a10f8, 69 entries; the empty slots are left out)
const CLIP = { 0: 'mot_wait_00', 1: 'mot_run_00', 2: 'mot_attack_00', 3: 'mot_attack_01', 5: 'mot_attack_02', 8: 'mot_jump_01', 9: 'mot_dash_01',
  11: 'mot_longsword_02', 15: 'mot_dash_03', 16: 'mot_jump_02', 17: 'mot_jump_03', 18: 'mot_longsword_00', 19: 'mot_longsword_01', 20: 'mot_attack_03',
  21: 'mot_attack_04', 22: 'mot_longsword_03', 23: 'mot_longsword_04', 24: 'mot_dash_04', 25: 'mot_dash_02', 26: 'mot_jump_04', 27: 'mot_jump_05',
  28: 'mot_bat_01', 29: 'mot_bat_02', 30: 'mot_bat_00', 31: 'mot_attack_02up', 32: 'mot_attack_04up', 33: 'mot_longsword_02up', 34: 'mot_longsword_04up',
  35: 'mot_dash_01up', 36: 'mot_dash_02up', 37: 'mot_jump_01up', 38: 'mot_jump_05up', 39: 'mot_bat_00up', 40: 'mot_bat_03up', 41: 'mot_attack_00run',
  42: 'mot_attack_01run', 44: 'mot_attack_02run', 47: 'mot_dash_03run', 48: 'mot_longsword_00run', 49: 'mot_longsword_01run', 50: 'mot_attack_03run',
  51: 'mot_attack_04run', 52: 'mot_longsword_03run', 53: 'mot_bat_01run', 54: 'mot_bat_02run', 55: 'mot_bat_03run', 56: 'mot_attack_04up_run',
  57: 'mot_longsword_04up_run', 58: 'mot_bat_00up_run', 59: 'mot_damage_00', 60: 'mot_pc_damage_02', 61: 'mot_pc_damage_01', 62: 'mot_start_01',
  63: 'mot_start_01_wait_00', 64: 'mot_start_01_wait_01', 65: 'mot_start_01_wait_02', 66: 'mot_rakka_00', 67: 'mot_rakka_01', 68: 'mot_rakka_02' };
// the clip being played -> its engine index (the actor's motion id), which the camera's zoom goes by (main.js)
export const CLIP_ID = Object.fromEntries(Object.entries(CLIP).map(([id, name]) => [name, +id]));

// the motion table 0x089a1210 + id * 0x2c, an attack id per row:
// [clip with the stick neutral, clip with the stick held, -, power, input allowed, cancel frame, trail on, trail off, hit from, hit to, last]
const MOT = [
  [2, 41, 1, 1, 1, 12, 1, 12, 7, 12, -1], [3, 42, 1, 1, 1, 12, 1, 12, 7, 12, -1], [2, 2, 1, 1, 1, 25, 10, 19, 7, 17, 15],
  [5, 44, 2, 5, 1, 30, 10, 25, 18, 19, 18], [2, 2, 1.5, 5, 0, -1, 0, 12, 0, 12, -1], [2, 2, 5, 5, 0, -1, 0, 15, 12, 18, -1],
  [8, 8, 1, 5, 1, 25, 7, 15, 12, 15, 16], [11, 11, 2, 5, 1, 40, 18, 30, 18, 23, 20], [2, 2, 2, 5, 0, -1, 10, 25, 18, 19, -1],
  [9, 9, 1.5, 5, 1, 40, 0, 18, 0, 18, 12], [2, 2, 1.5, 5, 0, -1, 0, 6, 0, 6, -1], [2, 2, 1, 1, 1, 12, 1, 12, 7, 12, -1],
  [2, 2, 1, 1, 1, 12, 1, 12, 7, 12, -1], [15, 47, 1, 1, 1, 13, 0, 12, 10, 13, -1], [15, 47, 1, 1, 1, 18, 0, 12, 10, 13, -1],
  [16, 16, 1, 1, 1, 15, 0, 12, 6, 12, -1], [17, 17, 1, 1, 1, 15, 0, 12, 6, 12, -1], [18, 48, 1, 5, 1, 12, 1, 15, 7, 12, -1],
  [19, 49, 1, 5, 1, 12, 1, 15, 7, 12, -1], [20, 50, 1, 1, 1, 12, 1, 12, 7, 12, -1], [21, 51, 2, 5, 1, 30, 10, 25, 18, 19, 18],
  [22, 52, 1, 1, 1, 12, 1, 15, 7, 12, -1], [23, 23, 2, 5, 1, 40, 18, 30, 18, 23, 20], [24, 24, 1, 5, 1, 18, 0, 12, 10, 13, -1],
  [25, 25, 1.5, 5, 1, 40, 0, 18, 0, 18, 12], [26, 26, 1, 1, 1, 15, 0, 12, 6, 12, -1], [27, 27, 1, 5, 1, 25, 7, 15, 12, 15, 16],
  [28, 53, 1, 1, 1, 22, 1, 17, 16, 17, -1], [29, 54, 1, 1, 1, 22, 1, 17, 16, 17, -1], [30, 55, 1, 1, 1, 22, 1, 17, 16, 17, -1],
  [31, 31, 2, 5, 1, 30, 10, 25, 18, 19, 18], [32, 56, 2, 5, 1, 30, 10, 25, 18, 19, 18], [33, 33, 2, 15, 1, 40, 18, 30, 18, 23, 20],
  [34, 57, 2, 30, 1, 40, 18, 30, 18, 23, 20], [35, 35, 1.5, 5, 1, 40, 0, 18, 0, 18, 12], [36, 36, 1.5, 5, 1, 40, 0, 18, 0, 18, 12],
  [37, 37, 1, 5, 1, 25, 7, 15, 12, 15, 16], [37, 37, 1, 5, 1, 25, 7, 15, 12, 15, 16], [38, 38, 1, 1, 1, 22, 1, 17, 16, 17, -1],
  [39, 58, 1, 1, 1, 22, 1, 17, 16, 17, -1] ];
// the attack table 0x089a8188 + type * 0x24 gives the three ids of a type; the type comes from the weapon
const ATK = [[27, 28, 29], [0, 1, 8], [13, 14, 10], [3], [0, 1, 8], [15, 16, 6]];
const TYPE = [4, 4, 2, 5, 0];                   // weapon - 1 -> type
function baseId(w, step) {
  const id = ATK[TYPE[w]][step];
  return id === 8 ? (w === 1 ? 7 : 3) : id === 0 && w === 1 ? 17 : id === 1 && w === 1 ? 18 : id === 10 ? 9 : id;
}
// the first row of the pair of param.csv that holds the hit frames / the powers of an id (the switch at 0x0897ddc8)
const HITROW = { 0: 106, 1: 108, 19: 108, 3: 110, 20: 110, 30: 110, 31: 110, 17: 112, 18: 114, 21: 114, 7: 116, 22: 116, 32: 116, 33: 116,
  13: 118, 14: 120, 23: 120, 9: 122, 34: 122, 24: 124, 35: 124, 15: 126, 16: 128, 25: 128, 6: 130, 26: 130, 36: 130, 37: 130,
  27: 132, 28: 134, 38: 134, 29: 136, 39: 136 };
const POWROW = { 0: [86, 86], 1: [87, 89], 3: [88, 90], 8: [88, 90], 13: [96, 96], 14: [97, 99], 9: [98, 100], 10: [98, 100], 7: [93, 95],
  15: [101, 101], 16: [102, 104], 26: [103, 105], 36: [103, 105], 37: [103, 105] };
// the cancel frame and the SP frame of an id: rows 138-147 and 148-157 (the same switch in both places)
const CANCELROW = { 0: 138, 1: 139, 3: 139, 19: 139, 20: 139, 30: 139, 31: 139, 7: 141, 18: 141, 21: 141, 22: 141, 32: 141, 33: 141,
  13: 142, 15: 144, 17: 140, 27: 146, 6: 145, 16: 145, 25: 145, 26: 145, 36: 145, 37: 145, 9: 143, 14: 143, 23: 143, 24: 143, 34: 143, 35: 143,
  28: 147, 29: 147, 38: 147, 39: 147 };
// the ids whose input is the technical one: the swing goes on only while the technical window is met
const THIRD = new Set([3, 20, 30, 31, 7, 22, 32, 33, 9, 14, 23, 24, 34, 35, 6, 16, 25, 26, 36, 37, 29, 38, 39]);
const SKIP = [8, 15, 13, 0, 0];                 // rows 68-72: 繋ぎ用スキップフレーム, per weapon
const CHAIN = { 29: 38, 6: 36, 9: 34, 7: 32, 3: 30 };   // the id of a continued chain; + 1 is its finisher

const hitWin = id => { const r = HITROW[id]; return r ? [COL(r), COL(r + 1)] : [MOT[id][8], MOT[id][9]]; };
function power(id, counter, w) {
  if (w === 4) return COL(178);                 // the bat: row 178 (999), whatever the swing
  const r = POWROW[id];
  return r ? COL(r[counter > 0 ? 1 : 0]) : MOT[id][3];
}
const cancelF = id => CANCELROW[id] !== undefined ? COL(CANCELROW[id]) : MOT[id][5];
const spF = id => CANCELROW[id] !== undefined ? COL(CANCELROW[id] + 10) : MOT[id][5];

const weaponFiles = new Map();
// The weapon models are rigid: their nodes (the grip locators eff_weapon_01..10, the blade's mesh node) are animated by the
// cook's own attack clips, which carry tracks for them as well. So the weapon is a second actor playing the same-named
// clip, attached to the cook's right hand at eff_weapon_root (child of Bip01RHand, the grip locator, which no clip moves).
// The engine's attach code was not read: "origin at eff_weapon_root, no extra rotation" is my reading of the data.
function makeWeapon(id) {
  if (!weaponFiles.has(id)) weaponFiles.set(id, loadModel(WEAPONS[id]).then(g => new Actor(g)));
  return weaponFiles.get(id);
}

export class Player {
  constructor(gltf) {
    const loop = new Set(['mot_wait_00', 'mot_run_00', 'mot_start_01_wait_00', 'mot_start_01_wait_01', 'mot_start_01_wait_02']);
    this.actor = new Actor(gltf, { once: gltf.animations.filter(c => !loop.has(c.name.split('/').pop())).map(c => c.name) });
    // the page's frame: x = -the game's x, y = -the game's y (the engine's is down), z = the game's z; the model faces +z
    this.obj = this.actor.obj;
    this.pos = this.obj.position;
    this.yaw = 0;                                // about Y; the model faces (sin yaw, 0, cos yaw)
    this.weapon = 1; this.weaponActor = null;
    this.active = false;
    this.nodes = [];                             // the ten locators of the weapon, rebuilt per weapon
    this.knockDir = new THREE.Vector3(); this.dir = new THREE.Vector3(); this.fwd = new THREE.Vector3();
    this.points = Array.from({ length: 10 }, () => new THREE.Vector3());
    this.rads = new Float32Array(10);
    this.reset();
  }
  reset() {
    this.state = 0; this.sf = 0; this.step = 2; this.id = 0; this.counter = 0; this.limit = 1;
    this.buf = 0; this.fin = 0; this.ok = 0; this.used = 0; this.runFlag = 0; this.lastStep = 0; this.tech = 0; this.batOk = 0;
    this.cut = 0; this.hitIdx = 0; this.stop = -1; this.hop = -1; this.sndLeft = 0;
    this.level = 0; this.maxLevel = 0; this.booked = 0; this.exp = 0;
    this.hearts = 6; this.maxHearts = 6; this.baseHearts = 6;   // hearts are half hearts: 6 = the three the cook starts with
    this.invuln = 0; this.knock = 0; this.wallGauge = 0; this.heavy = 0; this.launch = 0;
    this.overAsked = false; this.heartFlash = 0;   // +0x590 (the banner asked for), the white blink over the half heart
  }
  get frame() { return this.actor.frame; }
  get clipIdx() { return MOT[this.id][this.runFlag]; }
  get expNeed() { return this.level < G.data.levelup.length ? G.data.levelup[this.level][1] : 0; }   // (mine) the next level's hits, for the gauge
  async setWeapon(id) {
    const w = await makeWeapon(id);
    if (this.weaponActor) this.weaponActor.obj.removeFromParent();
    this.weapon = id; this.weaponActor = w;
    const hand = this.obj.getObjectByName('Bip01RHand'), grip = this.obj.getObjectByName('eff_weapon_root');
    hand.add(w.obj);
    w.obj.position.copy(grip.position); w.obj.quaternion.copy(grip.quaternion); w.obj.scale.copy(grip.scale);
    this.nodes = [];
    for (let i = 1; i <= 10; i++) { const n = w.obj.getObjectByName('eff_weapon_' + String(i).padStart(2, '0')); if (n) this.nodes.push(n); }
    return w;
  }
  // the clip of the cook's, and the weapon's nodes with it: a clip the weapon has no tracks for leaves it at its rest pose
  play(name, fade) {
    this.actor.play(name, fade);
    this.followWeapon();
  }
  // an attack clip from a given frame (the skip frame of the swing), without the cross fade
  playFrom(name, frame) {
    this.actor.restart(name);
    this.actor.action.time = frame / FPS;
    this.followWeapon();
  }
  followWeapon() {
    const w = this.weaponActor; if (!w) return;
    const name = this.actor.current;
    if (name && w.actions[name]) { if (w.current !== name) w.restart(name); w.mixer.setTime(this.actor.time); }
    else { w.mixer.stopAllAction(); w.current = null; }
  }
  face(dir, k) {                                // turn toward a direction: yaw += difference * k
    const t = Math.atan2(dir.x, dir.z); let d = t - this.yaw;
    while (d > Math.PI) d -= Math.PI * 2; while (d < -Math.PI) d += Math.PI * 2;
    this.yaw += d * k; this.obj.rotation.set(0, this.yaw, 0);
  }
  forward() { return this.fwd.set(Math.sin(this.yaw), 0, Math.cos(this.yaw)); }
  // the stick as the camera sees it: up runs away from the camera, right runs to the right of the screen, whatever way the
  // cook faces (the player update turns the stick by the camera's angle, fcn.08987608)
  stickDir() {
    const f = Math.sin(G.camYaw), c = Math.cos(G.camYaw);
    return this.dir.set(-c * pad.sx - f * pad.sy, 0, f * pad.sx - c * pad.sy).normalize();
  }
  setState(n) { this.state = n; this.sf = 0; }

  // ---------- the frame ----------
  tick() {
    if (!this.active) return;
    this.sf++;
    const held = pad.sx !== 0 || pad.sy !== 0, down = (pad.now & BIT.cir) !== 0;
    if (this.state === 0) {
      if (held) { this.setState(1); this.play('mot_run_00'); }
      this.tryAttack(held, down);
    } else if (this.state === 1) {
      this.run(held);
      if (!held) { this.setState(0); this.play('mot_wait_00'); }
      this.tryAttack(held, down);
    } else if (this.state === 2) this.attack(down, held);
    else if (this.state === 3) this.damaged();
    else if (this.state === 4) this.wall(down);
    else if (this.state === 5) this.launched();
    else if (this.state === 7) this.dead();
    if (this.state !== 2 && this.state !== 5) this.pos.y = 0;
    if (this.invuln > 0) this.invuln--;
    if (this.heartFlash > 0) this.heartFlash--;
    this.actor.obj.visible = this.invuln < 1 || (G.frame % 3) !== 2;     // the blink of the 65 invulnerable frames
    this.actor.update(); this.followWeapon(); this.obj.updateMatrixWorld(true);
    if (this.state === 2 && this.hitNow) this.hitTest();
  }
  tryAttack(held, down) {                       // 0x0897ddc8: not in states 2..7, the button down (held: every frame)
    if (this.state < 2 && down) this.startAttack(held);
  }
  run(held) {
    // runspeed.csv row 0 (0.154 a frame; 0.1848 once the kill milestone 0x089a8220 has been passed four times)
    const sp = G.enemies.milestone > 3 ? 0.1848 : 0.154;
    if (held) {
      this.stickDir(); this.face(this.dir, 0.85);
      this.pos.addScaledVector(this.dir, sp * (G.enemies.near(this.pos, 0.5) ? 0.2 : 1));
    }
    this.clampPos();
  }
  clampPos() { this.pos.x = clamp(this.pos.x, -BOUNDS, BOUNDS); this.pos.z = clamp(this.pos.z, -BOUNDS, BOUNDS); }

  // ---------- the attack ----------
  startAttack(held) {
    this.runFlag = held ? 1 : 0;
    this.counter = 0; this.cut = 0; this.hitIdx = 0; this.lastStep = 0;
    this.buf = 0; this.fin = 0; this.ok = 0; this.used = 0; this.tech = 0;
    this.step = (this.step + 1) % 3; if (this.step === 2) this.lastStep = 1;
    this.batOk = 1;
    this.id = baseId(this.weapon - 1, this.step);
    this.setState(2);
    this.swingStart();
  }
  swingStart() {
    const id = this.id, w = this.weapon - 1;
    // the frame the clip starts from: rows 68-72 once a chain goes on, else 6 (long sword) / 4 (knife) for the first two steps
    const skip = this.counter > 0 ? SKIP[w] : this.step < 2 ? (w === 1 ? 6 : w === 0 ? 4 : 0) : 0;
    this.cut = 0; this.hitNow = false;
    G.enemies.swingStart();
    const m = MOT[id];
    this.playFrom(CLIP[m[this.runFlag]], skip);
    if (this.counter < this.limit) G.game.techWin(this, COL(73 + w) || 0, COL(58 + 2 * w), COL(59 + 2 * w));
  }
  attack(down, held) {
    const id = this.id, w = this.weapon - 1, m = MOT[id], f = Math.floor(this.frame), [a, b] = hitWin(id);
    // the input, taken once per swing while nothing is booked
    if (down && !this.buf && !this.fin && !this.ok && !this.used && m[4]) {
      if (!THIRD.has(id)) { if (cancelF(id) <= f) this.ok = 1; else this.buf = 1; }
      else {
        if (this.counter >= this.limit) this.used = 1; else this.lastStep = 1;
        // the technical input: past the 暴発防止 frame, an enemy cut in this swing, inside the window of rows 58-67
        if (f >= COL(73 + w) && this.cut >= 1 && COL(58 + 2 * w) <= f && f <= COL(59 + 2 * w)) {
          if (this.counter + 1 === this.limit) this.fin = 1; else this.ok = 1;
          this.counter++;
          G.game.techMark(this);
        }
      }
    }
    // the next swing of the chain
    if ((this.buf && f >= cancelF(id)) || (this.ok && (this.counter === 0 || f >= spF(id))) || (this.fin && f >= spF(id))) { this.chain(); return; }
    // facing and the step forward: with the stick held the cook turns with it, the fork lunges at its own facing, the others
    // move inside their hit frames (the fork's own frames are in the first branch)
    const forced = w === 2; let sp = 0;
    if (id === 13 || id === 14 || id === 23) sp = f >= 5 && f <= 8 ? (id === 13 ? 0.3333 : 0.5) : 0.154;
    else if (id === 34 || id === 35) sp = f <= 55 ? 0.2772 : 0;
    else if (id === 24) sp = f <= 55 ? 0.308 : 0;
    else if (id === 9) sp = f <= 45 ? 0.308 : 0;
    else if (id === 3 || id === 30 || id === 31) sp = (held || f >= 12) && f <= 55 ? 0.2464 : 0;
    else sp = f >= a && f <= b ? 0.308 : 0;
    if (held) this.stickDir(), this.face(this.dir, 0.85);
    else if (forced) this.dir.copy(this.forward()); else this.dir.set(0, 0, 0);
    if (this.stop >= 0) this.stop--; else this.pos.addScaledVector(this.dir, sp);
    this.clampPos();
    // the hop of the frying pan's third swing (clip 8): 0.154 along the direction with a vertical part that turns from -0.8
    // upward in the engine's y-down world, i.e. up first and down after
    if (m[this.runFlag] === 8) {
      if (f > 3 && this.hop < 7) { this.hop++; this.pos.y += 0.154 * (0.8 - 0.22 * this.hop); }
    }
    // the swing sounds, by weapon and frame
    const c = this.counter;
    if (w === 0 && f === 7) se('04_sword_s'); else if (w === 1 && f === 10) se('04_sword_l'); else if (w === 4 && f === 10) se('04_bat');
    if (f === 10 && (id === 15 || id === 16 || id === 25)) se('04_flypan');
    if (f === 10 && (id === 6 || id === 26 || id === 36 || id === 37)) se('04_flypan_big');
    if (f === 7 && (id === 3 || id === 8 || id === 30 || id === 20 || id === 31)) se('04_sword_s_big');
    if (f === 10 && (id === 7 || id === 32 || id === 22 || id === 33)) se('04_sword_l_big');
    if (w === 2 && ((f === 7 && c < 2) || (f === 14 && c > 1)) && (id === 4 || id === 9 || id === 34 || id === 24 || id === 35)) se('04_fork_big');
    if (w === 2 && f === 7 && (id === 13 || id === 14 || id === 23)) se('04_fork');
    if (f === 20 && (id === 6 || id === 36 || id === 26 || id === 37)) se('04_hammer2');
    if (f === 16 && (id === 15 || id === 16 || id === 25)) se('04_hammer2');
    // the weapon's hit flags come back at the motion table's own last hit frame, so a long swing can cut twice
    if (f === m[9] && f >= 0) G.enemies.clearHitFlags();
    this.hitNow = f >= a && f <= b;
    if (!this.hitNow && this.actor.ended && this.sf > 2) this.chainEnd();
  }
  chain() {
    this.step = (this.step + 1) % 3; if (this.step === 2) this.lastStep = 1;
    let next = baseId(this.weapon - 1, this.step);
    if (this.counter >= 1) { next = CHAIN[next] ?? next; if (this.fin) next++; }
    if (this.counter >= 1) {                     // a technical swing: the sound of its place in the chain
      if (this.fin) { this.tech = 1; se('04_critical_hit'); }
      se('04_combo_' + (this.counter === 3 ? 3 : this.counter === 2 ? 2 : this.counter === 1 ? 1 : 4));
    }
    this.buf = 0; this.fin = 0; this.ok = 0;
    this.setState(2);
    this.id = next;
    this.swingStart();
  }
  // the swing ended with nothing booked: the chain is over
  chainEnd() {
    G.game.techWin(null);
    this.pos.y = 0;
    G.enemies.chainEnd();
    this.setState(0);
    this.play('mot_wait_00');
  }
  // the chain signal of 0x08985ed0: an enemy was cut in this swing
  cutOne() { this.cut++; this.hitIdx++; }

  // the ten locators of the weapon against the vegetables (0x0897ddc8): radius = 11.8 engine units * the locator's scale,
  // + 1.0 (+ 0.7 for a giant); an enemy is cut once per swing
  hitTest() {
    const w = this.weapon - 1, pow = power(this.id, this.counter, w);
    for (let i = 0; i < this.nodes.length; i++) {
      const n = this.nodes[i]; n.getWorldPosition(this.points[i]);
      this.rads[i] = 1.18 * tmpB.setFromMatrixColumn(n.matrixWorld, 2).length();
    }
    let hit = false;
    for (const e of G.enemies.list) {
      if (e.gone || e.state === 7 || e.state === 8 || e.state === 9 || e.hitSwing) continue;
      if (w === 4 && !this.batOk) break;         // the bat cuts the first enemy of a swing only
      for (let i = 0; i < this.nodes.length; i++) {
        const dx = this.points[i].x - e.pos.x, dy = this.points[i].y - e.pos.y, dz = this.points[i].z - e.pos.z, d2 = dx * dx + dy * dy + dz * dz;
        const r = this.rads[i] + 1.0 + (e.boss ? 0.7 : 0);
        if (d2 <= r * r) {
          e.hitSwing = true;
          if (!hit) this.stop = 5; else if (this.stop < 2) this.stop = 2;      // the hit stop: 5 frames, then 2
          hit = true;
          this.sndLeft = 3;
          G.enemies.damage(e, pow, w === 3 && i === 9 ? 1 : 0, i);
          if (w === 4) this.batOk = 0;
          break;
        }
      }
    }
  }

  // ---------- being hit (0x08984028): dir points from the cook toward the attacker, dmg 1 = half a heart, 2 = a heart ----------
  hurt(dir, dmg) {
    if (this.state === 5 || this.state === 6 || this.state === 7) return;   // thrown, or down for good (the page's rule)
    const id = this.id, f = Math.floor(this.frame), pan3 = id === 6 || id === 26 || id === 36 || id === 37;
    // the super armour of the frying pan's swings and of the bat's technical ones
    if (this.state === 2 && ((pan3 && f < 21) || ((id === 15 || id === 16 || id === 25) && f < 16) || ((id === 38 || id === 39) && f >= 6))) return;
    this.hearts = Math.max(0, this.hearts - dmg);
    this.heartFlash = 40;                        // the blink over the half heart (its length is mine)
    this.knockDir.copy(dir).setY(0).normalize();
    this.heavy = dmg < 2 ? 0 : 1;
    if (dmg < 2) { this.knock = 0.4; this.play('mot_pc_damage_01'); this.face(tmpA.copy(dir).negate(), 1); }   // the light one: faces the attacker
    else { this.knock = 0.8; this.play('mot_pc_damage_02'); }
    G.game.shake(25, 0.2);
    this.setState(3); this.pos.y = 0; this.invuln = 65;
    se('04_hit_light');
    G.enemies.playerHit();
    // (the case 3 of 0x089843a8) the last half heart: state 7 at once, the same clip playing on; else the booked level-ups are applied
    if (this.hearts < 1) { se('04_op_motion'); se('04_pl_09d'); this.sf = 0; this.state = 7; }
    else G.enemies.applyLevels();
  }
  damaged() {
    if (this.sf < (this.heavy ? 45 : 25)) this.pos.addScaledVector(this.knockDir, this.knock / 4);
    this.clampPos();
    if (this.heavy && (this.sf === 22 || this.sf === 31)) se('04_damage_boss');
    const wall = G.enemies.wallAt(this.pos);
    if (wall >= 0) {                            // knocked into the edge of the table: state 4
      this.wallGauge = 0; this.wallSide = wall; this.setState(4); this.play('mot_rakka_01');
    } else if (this.actor.ended && this.sf > 4) { this.setState(0); this.play('mot_wait_00'); }
  }
  wall(down) {                                   // pinned to the edge: the gauge climbs 1.2 a frame, a press takes 10 off
    this.wallGauge += 1.2; if (down) this.wallGauge -= 10;
    if (this.wallGauge <= -20) { this.setState(0); this.play('mot_wait_00'); }
    else if (this.wallGauge > 50 || this.sf >= 120) { this.launch = 0; this.setState(5); this.play('mot_rakka_02'); }
  }
  // thrown off the table (0x0897ddc8 case 5): the engine's y climbs 0.2 a frame to 3.8, i.e. the cook drops below the table's
  // top; there the clip is jumped to its frame 33; once the clip is over -- with the banner not yet asked for (+0x590) -- the
  // combo is cleared and the GAME OVER banner is asked for (0x0898ce50). Nothing brings the cook back: being thrown is the end
  launched() {
    this.pos.y = Math.max(-3.8, this.pos.y - 0.2);
    if (this.pos.y <= -3.8) { if (!this.launch) { this.launch = 1; if (this.frame < 33) this.actor.action.time = 33 / FPS; } }
    if (this.launch && this.actor.ended && !this.overAsked) { this.overAsked = true; G.enemies.combo = 0; G.enemies.comboAtSwing = 0; this.enterOver(); }
  }
  // the last half heart (0x0897ddc8 case 7): the damage clip plays to its end; the knock goes on for the first 22 frames, at
  // frame 22 two sounds, and once the clip is over the GAME OVER banner is asked for and the combo cleared. Which files the two
  // calls (0x08993e78, 0x089949e0) name is the page's guess
  dead() {
    if (this.frame < 22) this.pos.addScaledVector(this.knockDir, this.knock / 4);
    this.clampPos();
    if (Math.floor(this.frame) === 22) { se('04_game_over'); se('04_pl_09b'); }
    if (this.actor.ended && this.sf > 4 && !this.overAsked) { this.overAsked = true; G.enemies.combo = 0; G.enemies.comboAtSwing = 0; this.enterOver(); }
  }
  enterOver() { G.game.over(); }
}
