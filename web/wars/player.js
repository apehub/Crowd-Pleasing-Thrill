// 立體模型大作戰 (wars) -- the player: frame fcn.089971d0, states fcn.089975a8 (intro) / 08997928 (play) / 089980f0 (weapon) /
// 089983b0 (knock-down), movement fcn.08998ff8, actions fcn.08998550 + motion events fcn.08998bc8, lock-on fcn.0899c870 / 0899d460 /
// 0899cfc8 / 0899d248, weapons fcn.0899aa50 (MG) / 0899afd0 (bazooka) / 0899b990 (grenade) / 0899bd38 (mine) / 0899bfb0 (robot
// missiles) / 0899b3d0 (robot bazooka) / 0899e380 (punch), damage fcn.0899dfa0, riding fcn.0899dbd0 / 0899dd40, life / ammo
// fcn.0899d8a0 / 0899d920, levels fcn.0899d5d0.
import * as THREE from 'three';
import { G, FPS, DEG, TAU, clamp, row, model, passable, pad, BIT, Rng, V, illustrated } from './common.js';
import { dressRobot } from './fleet.js';
import { scene, cam, se, loadGLB, Actor, tidy } from './render.js';
import { Obj, B, sphere, overlap, Tracer, Rocket, Grenade, Landmine, Missile, matrixAt, nodeHalf } from './objects.js';
import { pickUp, touchBodies, robotGltf } from './items.js';

export const P = {};                         // player.csv, lengths and times in per-frame units
const EYE = 0.9;                             // the aim starts at PL+0x90, an eye point above the feet; its height was not read (mine)
const ROBOT = 0.6;                           // the robot is drawn at 0.6 while ridden, as the free one is (items.js)
const UP = new THREE.Vector3(0, 1, 0), WHITE = new THREE.Color(1, 1, 1);
const FLASH = new THREE.Color(2.2, 2.2, 2.2), DARK = new THREE.Color(0.1, 0.1, 0.12);   // the two damage colours are mine
const HAND = 'Bip01RHand';                   // the weapon files name their node "Bip01RHand9obj_arms0X": the engine cuts the name at the
// '9' and looks the text before it up among the soldier's nodes (fcn.088596d0), so both weapons hang under this bone.
const CLIP = ['PC_wait00', 'PC_wait01', 'PC_wait02', 'PC_walk00', 'PC_walk01', 'PC_run00', 'PC_run01', 'PC_run03', 'PC_run04',
              'PC_attack00', 'PC_attack01', 'PC_attack02', 'PC_attack03', 'PC_damage00', 'PC_damage01', 'PC_down00', 'PC_down01', 'PC_robot00'];
const BORDER = [[-0.3, -0.3], [0.3, -0.3], [-0.3, 0.3], [0.3, 0.3]];   // 3 · (±0.1, 0, ±0.1): the four points around a foot; r · (±0.1) on the kind-4 robot
const V1 = V(), V2 = V(), V3 = V(), V4 = V(), V5 = V(), V6 = V();
const stickOn = () => pad.sx * pad.sx + pad.sy * pad.sy >= 0.25;
const press = b => pad.hit(b) ? 0 : (pad.now & b) ? 1 : pad.freed(b) ? 3 : 2;   // 0 pressed, 1 held, 2, 3 released this frame

// By row index, T[0] being the header row: a wrong label would fail silently. 1 ライフ, 3 ヒットスケール, 4..7 the speeds, 8 喰らい後に
// 動けるまでのフレーム, 9 無敵時間, 10 ダメージエフェクト時間, 11 / 12 the damage, 13 ロボ搭乗時間, 15 / 16 MG reload, 18 MGランダムぶれ,
// 22 MG視野距離, 23 MG床補正限界角, 24..30 grenade, 32..39 bazooka, 40 / 41 mine, 42..46 robot missiles, 47..50 robot bazooka,
// 38 ニンジンスケール, 51..59 punch.
export function initPlayerTable() {
  const T = G.data.tables.player, h = G.hard ? 1 : 0, all = i => T[i][1], v = i => T[i][1][0];
  P.life = all(1)[h]; P.hitScale = v(3);
  P.walk = v(4) / FPS; P.run = v(5) / FPS; P.crawl = v(6) / FPS; P.robot = v(7) / FPS;
  P.hitLock = Math.round(v(8)); P.hitInvuln = Math.round(v(9) * FPS); P.dmgTime = Math.round(v(10) * FPS);
  P.small = all(11); P.big = all(12); P.ride = Math.round(v(13) * FPS);
  P.reload = Math.round(v(15) * FPS); P.reloadFor = Math.round(v(16) * FPS);
  P.mgJitter = v(18) * DEG; P.mgRange = v(22); P.mgFloor = v(23) * DEG;
  P.grStart = v(24); P.grAt = v(25); P.grPitch = v(26) * DEG; P.grFan = v(27) * DEG; P.grRand = v(28) * 0.01;
  P.grLife = Math.round(v(29) * FPS); P.grLifeStep = Math.round(v(30) * FPS);
  P.bzAt = v(32); P.bzPitch = v(33) * DEG; P.bzRange = v(36); P.bzRate = v(37); P.bzInvuln = Math.round(v(39) * FPS);
  P.mnStart = v(40); P.mnAt = v(41);
  P.msWait = Math.round(v(42) * FPS); P.msPitch = v(43) * DEG; P.msRange = v(44); P.msCount = v(45); P.msInvuln = Math.round(v(46) * FPS);
  P.rbCount = v(47); P.rbYaw = v(48) * DEG; P.rbPitch = v(49) * DEG; P.rbG = v(50); P.carrot = v(38);
  P.punchSpeed = v(51) / FPS; P.punchCruise = v(52) / FPS; P.punchAt = v(53); P.punchRange = v(54); P.punchAngle = v(55) * DEG;
  P.punchHit = v(56); P.punchZ = v(57); P.punchX = v(58); P.punchGap = v(59);
  P.danger = row('game', '危険判定ライフ')[h];
}

const gltfs = { pc: [], rifle: null, bazooka: null, para: null };
let makeCostume = null;
export async function loadPlayer(progress) {
  const one = (folder, name) => { const m = model(folder, name); return m ? loadGLB(m.file) : null; };
  const jobs = [];
  if (illustrated) {
    jobs.push(import('./scout-game.js').then(m => { makeCostume = m.scoutCostume; }));
  }
  for (let i = 0; i < 6; i++) jobs.push(one('data/wars/pc', 'PC_0' + i).then(g => { gltfs.pc[i] = g; }));
  jobs.push(one('data/wars/pc', 'PC_obj_01').then(g => { gltfs.rifle = g; }));     // slot 0, "minimi" (table 0x89b03d8 = [1, 0])
  jobs.push(one('data/wars/pc', 'PC_obj_00').then(g => { gltfs.bazooka = g; }));   // slot 1
  jobs.push(one('data/wars/pc_item/para', 'para_open').then(g => { gltfs.para = g; }));
  await Promise.all(jobs);
  if (progress) progress('玩家');
}

export class Soldier extends Obj {
  constructor() {
    super();
    Object.assign(this, { kind: 1, camp: 0, hittable: false, counted: false, targetable: 1, stealth: false });
    this.active = false;
    this.aim = V(); this.camTarget = V(); this.paraPos = V(); this.muzzleR = V(); this.muzzleB = V();
    this.hudAims = Array.from({ length: 12 }, V);
    this.jr = new Rng(0x5eed);               // the spread of the machine gun and the grenades has a generator of its own in the game; its seed was not found (mine)
    this.shadow = new THREE.Mesh(new THREE.CircleGeometry(0.4, 24).rotateX(-Math.PI / 2),     // the drop shadow, a disc on the ground (its look is mine)
                                 new THREE.MeshBasicMaterial({ color: 0x05070a, transparent: true, opacity: 0.42, depthWrite: false }));
    this.shadow.renderOrder = 2; scene.add(this.shadow);
    this.para = new Actor(gltfs.para, { once: ['para_open', 'para_close'] });
    this.para.obj.visible = false; scene.add(this.para.obj);
    this.actor = null; this.motionId = -1; this.bot = null; this.hand = null;
    this.costume = makeCostume?.(this.para, this.shadow);
    this.setLook(0);
    this.reset();
  }

  // ---------- look and stage start ----------
  setLook(pcid) {                             // fcn.0899c398: the soldier model of the rank (PC_00..PC_05)
    pcid = clamp(pcid | 0, 0, gltfs.pc.length - 1);
    const old = this.actor, id = this.motionId, looping = this.looping, time = old ? old.time : 0;
    if (old) scene.remove(old.obj);
    this.pcid = pcid;
    const a = this.actor = new Actor(gltfs.pc[pcid]);
    this.radius = P.hitScale * Math.hypot(nodeHalf(a.obj).x, nodeHalf(a.obj).z);     // +0x58 = S+0xc x the model's footprint (mine: the node cloud of the rest pose)
    this.hand = a.obj.getObjectByName(HAND) || a.obj;
    this.rifle = this.arms(gltfs.rifle, 'efect00', a);
    this.bazooka = this.arms(gltfs.bazooka, 'effect00', a);
    this.costume?.attach(this);   // after measuring the unchanged logical rig
    scene.add(a.obj);
    if (old && id >= 0) {                     // the rank changed in the middle of a motion: the new model carries on in it
      this.motionId = -1; this.motion(id, looping);
      if (a.action) a.action.time = time;
    }
  }
  // How the engine places a weapon (EBOOT). A model keeps two node matrix arrays: the file's locals and, at handle + 0xc, their
  // chain (fcn.088561dc: copy the locals, then fcn.08838ee8 in place), which are the rest-pose world matrices. fcn.088596d0 binds
  // every weapon node whose name holds a '9' ("Bip01RHand9obj_arms01") to the soldier node named before the '9': its live matrix
  // becomes own rest world x inverse(hand rest world), and fcn.0885a2a0 recomputes it every frame as live x hand chain x
  // inverse(own root local) before the node chain runs (out[i] = local[i] x out[parent]; fcn.08826e28(a, b, c) is c x b). The
  // root term cancels the weapon's own root, so the mesh goes through restWorld x handRest^-1 x hand(t): it stays where it was
  // modelled, relative to the hand. In three.js that is a plain parent: the weapon root under the hand bone at the inverse of the
  // hand's bind-pose world matrix. (The bazooka's small grip hangs under a second '9' node nested in the first; the chain would
  // turn that one twice. It is not copied: the whole weapon follows the hand.)
  // The muzzle is 0.526 m from the hand's rest position and keeps that distance while the soldier moves (the page, 2026-12-09).
  arms(g, locator, a) {
    const root = g.scene.clone(true); tidy(root);
    const bones = a.skin ? a.skin.skeleton.bones : null, i = bones ? bones.indexOf(this.hand) : -1;
    root.matrixAutoUpdate = false;
    if (i >= 0) root.matrix.copy(a.skin.skeleton.boneInverses[i]);
    root.matrixWorldNeedsUpdate = true;
    this.hand.add(root);
    a.mats.length = 0;
    a.obj.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) { m.userData.base = m.color.clone(); a.mats.push(m); } });
    return { root, muzzle: root.getObjectByName(locator) };
  }
  reset() {                                   // the stage start (fcn.089973c8) with the constructor's levels and ammunition
    const g = G.terrain ? G.terrain.ground(0, 0) : null;
    Object.assign(this, { state: 0, reqState: 1, stateDelay: 0, stateTimer: 0, action: 0, rate: 1, looping: true,
                          cooldown: 0, counter: 0, fire: false, sub: 0, launched: false, remembered: null, mgLock: null, bazLock: null,
                          hold: 0, holdFlag: false, dmgTimer: 0, invuln: 0, knock: 0, rideTimer: 0, robotKind: 0, slow: 0, punch: false,
                          swing: false, swingFresh: false, noAct: 0, strafe: false, strafeEnded: false, overFx: false, botHold: false,
                          yaw: Math.PI, moveAngle: Math.PI, strafeAngle: Math.PI, maxLife: P.life, life: P.life, infinite: false, power: 0,
                          ammo: { bazooka: 0, grenade: P.grStart, mine: P.mnStart }, powGauge: 0, heliSummoned: false,
                          pendingLife: 0, pendingDelay: 0, clean: true, perfect: true, hudCount: 0 });
    this.lv = { mg: 1, bazooka: 0, grenade: 0, mine: 0 };
    this.flags = { pow: false, heli: false, ride: false, heal: false, maxLife: false, ammoBazooka: false, ammoGrenade: false, ammoMine: false };
    this.pos.set(0, g ? g.y : 0, 0); this.prev.copy(this.pos);
    this.para.obj.visible = false; this.paraMode = 'off';
    if (this.bot) scene.remove(this.bot.obj);
    this.motionId = -1;
    this.setLook(0);
    this.actor.obj.visible = false;
    this.shadow.visible = false;
  }
  dispose() { scene.remove(this.actor.obj, this.shadow, this.para.obj); if (this.bot) scene.remove(this.bot.obj); }

  get gone() { return this.dead || this.life <= 0 || !this.active; }
  get riding() { return this.rideTimer > 0; }
  get unlocked() { return { bazooka: this.lv.bazooka > 0, grenade: this.lv.grenade > 0, mine: this.lv.mine > 0 }; }
  get clock() { return this.actor.frame; }    // the model's frame counter, read before the model moves on
  cross(e) { const c = this.clock; return c < e && e <= c + this.rate + 1e-4; }
  aimPoint(out) { return out.set(this.pos.x, this.pos.y + EYE, this.pos.z); }
  centre() { return this.pos; }
  hitRadius() { return this.radius; }
  hitTest(s) { return !this.gone && this.state !== 1 && this.invuln < 1 && overlap(s, sphere(this.pos, this.hitRadius())); }   // state !== 1: drop guard (mine)
  step() {}                                   // the world list holds this object only so that blasts reach it; main.js runs tick()

  tick() {                                    // fcn.089971d0
    if (!this.active) return;
    if (this.state !== this.reqState) { if (--this.stateDelay <= 0) { this.state = this.reqState; this.stateTimer = 0; } }
    else this.stateTimer++;
    this.fire = false; this.mgLock = this.bazLock = null;
    for (const k in this.flags) this.flags[k] = false;
    [this.idle, this.intro, this.playState, this.weaponState, this.downState][this.state].call(this);
    if (this.invuln > 0) this.invuln--;
    if (this.dmgTimer > 0) this.dmgTimer--;
    if (this.rideTimer > 0 && --this.rideTimer === 0) this.dismount();   // counts down only while riding (the game leaves it at 0)
    this.events();
    pickUp(this);
    this.sync();
  }
  request(state, delay) { this.reqState = state; this.stateDelay = delay; if (state === 3) this.cooldown = 0; }
  idle() { this.request(1, 0); }              // state 0

  // ---------- state 1: the parachute drop ----------
  intro() {                                    // fcn.089975a8, no input
    const t = this.stateTimer, g = G.terrain.ground(this.pos.x, this.pos.z), gy = g ? g.y : this.pos.y;
    if (t === 0) {
      this.pos.y = gy + 17; this.prev.copy(this.pos);
      this.yaw = this.moveAngle = this.strafeAngle = Math.PI; this.strafe = this.strafeEnded = false;
      this.setAction(0xe);
    }
    if (t === 30) this.paraOpen();
    if (t >= 1) {
      this.pos.y -= t <= 42 ? 1 / 3 : 1 / 15;
      if (this.pos.y <= gy) { this.pos.y = gy; this.paraLand(); this.request(2, 1); }
    }
    if (t <= 42) cam.reset(this.camTarget.set(this.pos.x, this.pos.y + (this.pos.y - gy) * 0.1, this.pos.z));
  }

  // ---------- state 2: play ----------
  playState() {                                // fcn.08997928
    if (this.stateTimer === 0) this.setAction(0);
    if (this.cooldown > 0) this.cooldown--;
    let b1 = false, b2 = false, b3 = false, b4 = false, b5 = false, b6 = false, fire = false, sub = 0;
    const riding = this.riding, canAct = !this.gone && this.noAct !== 1, melee = this.action === 3 || this.action === 4;
    if (canAct && !melee && this.action !== 10) {
      if (this.cooldown < 1 && (press(BIT.cir) === 0 || press(BIT.r) === 0) && riding) { if (this.robotKind !== 4) b4 = true; else b5 = true; }
      if (!riding) {
        const k = press(BIT.cir);
        if (k === 0 || k === 1 || press(BIT.r) < 2) { if (this.cooldown < 1) { fire = true; this.fire = true; } b6 = true; }
        if (press(BIT.sq) === 0 && this.lv.bazooka > 0) { if (this.infinite || this.ammo.bazooka > 0) { b1 = true; sub = 1; } else se(0x3d); }
        if (press(BIT.tri) === 0 && this.lv.grenade > 0) { if (this.infinite || this.ammo.grenade > 0) { b2 = true; sub = 2; } else se(0x3d); }
        if (this.lv.mine > 0) {
          if (!(this.infinite || this.ammo.mine > 0)) { if (press(BIT.cross) === 0) se(0x3d); }
          else {
            const m = press(BIT.cross);
            if (m === 0) { b3 = true; sub = 3; } else if (m === 1 && this.lv.mine > 1) { b3 = true; sub = 3; }
          }
        }
      }
    }
    const moved = this.move(1);
    if (fire) {
      if (!this.strafe) this.turnToLock();
      if (this.lv.mg > 1 || !(this.counter & 1)) this.fireMg();
    }
    if (b1) this.request(3, 1);
    else if (b2) { this.request(3, 1); this.holdFlag = true; this.hold = 0; }
    else if (b3) {
      if (this.lv.mine > 1 && moved) this.setAction(10); else this.request(3, 1);
    } else if (b4) { this.cooldown = P.msWait; sub = 4; this.setAction(9); }
    else if (b5) this.setAction(0xf);
    this.sub = sub;
    this.counter = fire ? this.counter + 1 : 0;
    if (this.counter > P.reload) { this.cooldown = P.reloadFor; this.counter = 0; se(1); }
    if (!b6) this.remembered = null;
    this.aimList();                            // fcn.0899d248, rebuilt every play frame
  }

  // ---------- state 3: the one-shot weapons ----------
  weaponState() {                              // fcn.089980f0
    if (this.stateTimer === 0) {
      this.bazookaAim();
      this.launched = false;
      this.setAction(this.sub === 3 ? 8 : this.sub === 2 ? 7 : 6);
    }
    if (this.sub === 2 && this.holdFlag) {
      this.holdFlag = press(BIT.tri) === 1;
      if (this.holdFlag) this.hold++;
    }
    if (!this.launched && !this.actor.ended) {
      if (this.cooldown > 0) this.cooldown--;
      this.move(0);
      let aim = false;
      if (this.cooldown < 1 && !this.gone && this.noAct !== 1 && !this.riding && (press(BIT.cir) < 2 || press(BIT.r) < 2)) aim = true;
      if (aim) { this.turnToLock(); if (this.lv.mg > 1 || !(this.counter & 1)) this.fireMg(); this.cooldown = 0; }
      this.counter = aim ? this.counter + 1 : 0;
      if (this.counter > P.reload) { this.cooldown = P.reloadFor; this.counter = 0; se(1); }
    } else { this.request(2, 1); this.launched = false; }
  }

  // ---------- state 4: knocked down ----------
  downState() {                                // fcn.089983b0
    if (this.action === 0xd) {                 // the death: it stays here while the scene runs its game-over sequence
      this.fire = false; this.counter = 0;
      if (this.clock >= 30 && !this.overFx) { this.overFx = true; if (G.sceneFx) G.sceneFx(2); }
      return;
    }
    if (this.actor.ended) { this.request(2, 1); return; }
    if (this.action === 0xc && this.clock >= P.hitLock && (stickOn() || (pad.now & (BIT.up | BIT.down | BIT.left | BIT.right)))) this.request(2, 1);
  }

  // ---------- the motion's events ----------
  events() {                                   // fcn.08998bc8
    switch (this.action) {
      case 0xd: case 0xc:
        if (this.clock <= 30) { this.move(0, Math.abs(this.knock)); this.knock *= 0.97; }
        break;
      case 10:
        if (this.cross(5.0)) { this.placeMine(); this.launched = true; }
        if (this.actor.ended) this.setAction(2);
        break;
      case 8:
        if (this.cross(5.0)) { this.placeMine(); this.launched = true; }
        break;
      case 7:
        if (this.cross(8.0)) { this.throwGrenade(); this.launched = true; }
        break;
      case 6:
        if (this.cross(4.0)) this.fireBazooka();
        break;
      case 0xf:
        if (this.actor.ended) { this.punch = false; this.swing = false; }
        break;
    }
  }

  // ---------- movement ----------
  move(a1, knock = 0) {                        // fcn.08998ff8 -> fcn.089a0470: the stick, the facing, the step and the ground under it
    const canAct = !this.gone && this.noAct !== 1;
    if (!canAct && knock <= 0) return false;
    const riding = this.riding, old = V4.copy(this.pos), punch = riding && this.punch;
    let moved = false;
    if (stickOn()) { moved = true; this.moveAngle = Math.atan2(pad.sx, pad.sy); }
    else if (knock <= 0) {
      const dx = (pad.now & BIT.right ? 1 : 0) - (pad.now & BIT.left ? 1 : 0), dz = (pad.now & BIT.down ? 1 : 0) - (pad.now & BIT.up ? 1 : 0);
      if (dx || dz) { moved = true; this.moveAngle = Math.atan2(dx, dz); }
    } else moved = true;
    const l = press(BIT.l);
    if (l === 1 || (l === 0 && this.invuln === 0)) { if (!this.strafe) this.strafeAngle = this.moveAngle; this.strafe = true; }
    else { this.strafeEnded = this.strafe; this.strafe = false; }
    if (this.invuln >= 1 && this.strafe && !riding) this.strafe = false;
    if (!this.strafe) {
      if (this.strafeEnded) { this.strafeEnded = false; this.moveAngle = this.strafeAngle; }
      this.yaw = this.moveAngle;
    }
    if (punch && !this.swing) {                // the wind-up: the robot turns to the nearest enemy in reach (mine: whatever the stick says)
      this.search(true);
      const t = this.mgLock;
      if (t) this.yaw = Math.atan2(t.pos.x - this.pos.x, t.pos.z - this.pos.z);
      if (this.cross(P.punchAt)) {
        this.swing = true; this.swingFresh = true; this.slow = 0;
        G.fx.effect(1, matrixAt(this.pos), 1); se(0x30);
      }
    }
    let code = moved && a1 !== 0 ? 2 : 0;
    if (code === 2 && this.life <= P.danger) code = 1;
    if (a1 !== 0 && this.action !== 10) { if (code === 0 && this.fire) code = 5; if (!punch) this.setAction(code); }
    if (!(code === 1 || code === 2 || code === 4 || code === 10 || (a1 === 0 && (moved || knock > 0)))) return moved;
    let speed = knock > 0 ? knock : P.walk;
    if (a1 !== 0) speed = riding ? P.robot : code === 1 ? P.walk : code === 4 ? P.crawl : P.run;
    if (punch) {
      speed = this.swing ? P.punchSpeed - this.slow : P.punchCruise;
      if (this.swing) { this.slow = Math.min(P.punchSpeed, this.slow + P.punchSpeed * (this.swingFresh ? 0.55 : 0.05)); this.swingFresh = false; }
    }
    const dir = this.strafe ? this.moveAngle : this.yaw, v = V5.set(Math.sin(dir) * speed, 0, Math.cos(dir) * speed);
    this.pos.add(v);
    touchBodies(this);                         // robots to mount, rescued soldiers to count
    for (const o of G.world.near(old, speed + 2 * this.radius + v.length())) {
      if (o === this || typeof o.solidBody !== 'function' || !o.solidBody()) continue;
      if (!overlap(sphere(this.pos, this.radius), o.shapeOf())) continue;
      this.pos.copy(old);                      // the first solid body met: back, slide along it, stop there (the test is mine)
      const dx = this.pos.x - o.centre().x, dz = this.pos.z - o.centre().z, d = Math.hypot(dx, dz);
      if (d < 1e-6 || v.lengthSq() < 1e-12) break;
      const k = v.x * dx / d + v.z * dz / d;
      v.x -= dx / d * k; v.z -= dz / d * k;
      this.pos.add(v);
      break;
    }
    const g = G.terrain.ground(this.pos.x, this.pos.z);
    let ok = passable(g);
    for (let r = riding && this.robotKind === 4 ? 9 : 1; ok && r >= 1; r--) {
      const s = 0.1 * r * (riding && this.robotKind === 4 ? 1 : 3);
      for (const [dx, dz] of BORDER) if (!passable(G.terrain.ground(this.pos.x + dx / 0.3 * s, this.pos.z + dz / 0.3 * s))) { ok = false; break; }
    }
    if (ok) this.pos.y = g.y; else this.pos.copy(old);
    if (punch && this.swing) this.punchHit();
    return moved;
  }
  punchHit() {                                 // fcn.0899e380, every frame of the swing
    const s = Math.sin(this.yaw), c = Math.cos(this.yaw), r = P.punchHit + this.radius;
    V6.set(this.pos.x + s * P.punchZ - c * P.punchX, this.pos.y, this.pos.z + c * P.punchZ + s * P.punchX);   // the side offset's sign is mine
    for (const o of G.world.near(V6, r + 2)) {
      if (o === this || o.targetable <= 0 || !(o.camp === 1 || o.kind === 0xf)) continue;    // enemies and the rescued soldiers
      if (!o.hitTest(sphere(V6, r))) continue;
      o.takeHit({ level: 0, damage: 1000, at: o.pos, attacker: this }, this);
      G.fx.effect(1, matrixAt(o.centre()), 1);
    }
  }

  // ---------- lock-on ----------
  search(punch = false) {                      // fcn.0899c870: the lock holds while it lives within 6 m of the aim, else the nearest enemy
    const eye = this.aimPoint(V1), r = this.remembered;
    if (r && !r.gone && r.camp === 1 && r.counted && V2.copy(r.centre()).distanceToSquared(eye) < 36) {
      this.mgLock = this.bazLock = r;
      return [[36, r]];
    }
    const list = [], fx = Math.sin(this.yaw), fz = Math.cos(this.yaw);
    for (const o of G.world.list) {
      if (o === this || o.gone || o.hidden || o.camp !== 1 || !o.counted || o.targetable <= 0) continue;   // +0x0f == 0: a hidden nest is no target until it rises
      const d2 = V2.copy(o.centre()).distanceToSquared(eye);
      if (punch) {
        const dx = o.pos.x - this.pos.x, dz = o.pos.z - this.pos.z, d = Math.hypot(dx, dz);
        if (d2 >= P.punchRange * P.punchRange || d < 1e-6 || (dx * fx + dz * fz) / d < Math.cos(P.punchAngle)) continue;   // the cone is mine
      }
      list.push([d2, o]);
    }
    list.sort((a, b) => a[0] - b[0]);
    const range = punch ? P.punchRange : P.mgRange;
    if (!punch) this.bazLock = list.length ? list[0][1] : null;
    this.mgLock = list.length && list[0][0] < range * range ? list[0][1] : null;
    return list;
  }
  turnToLock() {                               // fcn.0899cfc8: the body turns to the machine gun's lock, never while strafing
    if (!this.mgLock) this.search();
    const t = this.mgLock;
    if (!t || this.strafe) return;
    const dx = t.pos.x - this.pos.x, dz = t.pos.z - this.pos.z;
    if (dx * dx + dz * dz > 0.0001) this.yaw = Math.atan2(dx, dz);
  }
  aimList() {                                  // fcn.0899d248: the nearest enemies' aim points, up to twelve (HUD markers, robot missiles)
    const eye = this.aimPoint(V1), list = [];
    for (const o of G.world.list) {
      if (o === this || o.gone || o.hidden || o.camp !== 1 || !o.counted || o.targetable <= 0) continue;   // +0x0f == 0
      list.push([V2.copy(o.centre()).distanceToSquared(eye), o]);
    }
    list.sort((a, b) => a[0] - b[0]);
    this.hudCount = Math.min(list.length, this.hudAims.length);
    for (let i = 0; i < this.hudCount; i++) this.hudAims[i].copy(list[i][1].centre());
  }
  bazookaAim() {                               // fcn.0899d460
    if (!this.bazLock) this.search();
    const t = this.bazLock;
    if (t && this.lv.bazooka > 0) return this.aim.copy(t.centre());
    return this.aim.copy(this.pos).addScaledVector(V1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw)), P.bzRange);
  }
  freeAim() {                                  // fcn.0899aa50 without a lock: 11.4 ahead of the eye, bent down onto the floor within 15°
    const a = this.aimPoint(this.aim);
    a.x += Math.sin(this.yaw) * 11.4; a.z += Math.cos(this.yaw) * 11.4;
    const g = G.terrain.ground(a.x, a.z);
    if (!g) return a;
    const e = this.aimPoint(V1), nx = a.x - e.x, ny = g.y - e.y, nz = a.z - e.z, l = Math.hypot(nx, ny, nz) || 1;
    if (Math.acos(clamp(Math.hypot(nx / l, nz / l), -1, 1)) < P.mgFloor) a.y = g.y;
    return a;
  }

  // ---------- the weapons ----------
  fireMg() {                                   // fcn.0899aa50
    const t = this.mgLock, aim = t ? V2.copy(t.centre()) : this.freeAim();
    const muz = V3.copy(this.pos).add(this.muzzleR), d = V4.subVectors(aim, muz), h = Math.hypot(d.x, d.z);
    const f = V1.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    if (h > 0.01) { f.y += d.y / h; f.normalize(); }
    if ((this.counter & 3) === 0) G.fx.flash(matrixAt(muz, f), 0.6, 0.6, this.jr.unit() * TAU, 2);
    f.applyAxisAngle(UP, this.jr.unit() * 2 * P.mgJitter - P.mgJitter);
    G.world.add(new Tracer({ camp: 0, level: this.power, pos: muz, fwd: f, scale: 1, speedF: 1, gravF: 1, life: 0, colour: 0 }));
    se(4, 0.6);
    if (t) this.remembered = t;
  }
  fireBazooka() {                              // fcn.0899afd0
    if (!this.infinite && this.ammo.bazooka > 0) { this.ammo.bazooka--; this.flags.ammoBazooka = true; }
    const muz = V1.copy(this.pos).add(this.muzzleB);
    G.fx.flash(matrixAt(muz), 1.0, 1.0, this.jr.unit() * TAU, 8);
    const d = V2.subVectors(this.aim, this.pos), k = d.length() * B.g / (B.bzSpeed * B.bzSpeed);
    const pitch = k <= 1 ? Math.asin(Math.min(1, k)) * 0.5 : 45 * DEG;
    const yaw = Math.abs(d.x) < 0.0001 && Math.abs(d.z) < 0.0001 ? this.yaw : Math.atan2(d.x, d.z);
    const f = V3.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
    G.world.add(new Rocket({ camp: 0, level: this.power, pos: V1.set(this.pos.x, this.pos.y + 0.5, this.pos.z), fwd: f, scale: 1, speedF: 1,
                             gravF: 1, radiusIdx: this.lv.bazooka > 1 ? 1 : 0, model: 0, scorch: true, life: 0 }));   // half a unit up: mine
    se(2);
    this.invuln = P.bzInvuln;
  }
  throwGrenade() {                             // fcn.0899b990: level 2 spreads with the hold, 3 up to 5, thrown farther the longer it was held
    if (!this.infinite && this.ammo.grenade > 0) { this.ammo.grenade--; this.flags.ammoGrenade = true; }
    let n = 1;
    if (this.lv.grenade > 1) {
      if (this.hold < 8) n = 3;
      else { const r = this.jr.unit(); n = r < 0.1 ? 5 : r < 0.2 ? 4 : 3; }
    }
    const base = this.yaw + P.grFan * (n - 1) / 2, sf = 0.5 + this.hold / 8 * 0.6;
    const o = V1.set(this.pos.x + Math.sin(this.yaw) * 0.3, this.pos.y + 0.9, this.pos.z + Math.cos(this.yaw) * 0.3);   // the start: mine
    for (let i = 0; i < n; i++) {
      const yaw = base - P.grFan * i;
      const f = V2.set(Math.sin(yaw) * Math.cos(P.grPitch), Math.sin(P.grPitch), Math.cos(yaw) * Math.cos(P.grPitch));
      const speed = sf * (1 - P.grRand + 2 * P.grRand * this.jr.unit());
      G.world.add(new Grenade({ camp: 0, level: this.power, pos: o, fwd: f, scale: 1, speedF: speed, gravF: 1, life: P.grLife + P.grLifeStep * i }));
    }
  }
  placeMine() {                                // fcn.0899bd38
    if (!this.infinite && this.ammo.mine > 0) { this.ammo.mine--; this.flags.ammoMine = true; }
    G.world.add(new Landmine({ level: this.power, pos: V1.copy(this.pos) }));
    se(7);
  }
  robotVolley() {                              // fcn.08998550 case 3 / 9: what the robot fires depends on its kind
    const k = this.robotKind;
    if (k === 0 || k === 3) this.volleyMissiles();
    else if (k !== 4) { this.volleyFan(); if (k === 1) this.motion(9, false); }
  }
  volleyMissiles() {                           // fcn.0899bfb0: one homing missile per aim point of the list, up to six
    const n = Math.min(this.hudCount, P.msCount);
    for (let i = 0; i < n; i++) {
      const t = this.hudAims[i], yaw = Math.atan2(t.x - this.pos.x, t.z - this.pos.z);
      const f = V1.set(Math.sin(yaw) * Math.cos(P.msPitch), Math.sin(P.msPitch), Math.cos(yaw) * Math.cos(P.msPitch));
      G.world.add(new Missile({ camp: 0, level: this.power, pos: V2.set(this.pos.x, this.pos.y + 0.8, this.pos.z), fwd: f, target: t, scale: 1,
                                speedF: 0.25, gravF: 1, life: 0, scorch: true, model: this.robotKind === 3 ? 1 : 0 }));   // 0.8 up: mine
    }
    se(0xf);
    this.invuln = P.msInvuln;
  }
  volleyFan() {                                // fcn.0899b3d0: six rockets in a 90° fan, lifted for a target high enough ahead
    let pitch = P.rbPitch;
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw), top = 75 * DEG;
    for (const [, o] of this.search()) {
      const c = o.centre(), dx = c.x - this.pos.x, dz = c.z - this.pos.z, d = Math.hypot(dx, dz);
      if (d < 1e-6 || (dx * fx + dz * fz) / d < Math.cos(45 * DEG)) continue;
      const dy = c.y - this.pos.y - EYE, a = Math.acos(clamp(dy / Math.hypot(dx, dy, dz), -1, 1));
      if (a < top && P.rbPitch + a <= top) { pitch = P.rbPitch + a; break; }
    }
    const carrot = this.robotKind === 2, n = P.rbCount;
    for (let i = 0; i < n; i++) {
      const yaw = this.yaw + P.rbYaw * i / (n - 1) - P.rbYaw / 2;
      const f = V1.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
      G.world.add(new Rocket({ camp: 0, level: this.power, pos: V2.set(this.pos.x, this.pos.y + 0.8, this.pos.z), fwd: f, scale: 1,
                               speedF: carrot ? P.carrot : 1, gravF: P.rbG, radiusIdx: 0, model: carrot ? 1 : 0, life: 0 }));
    }
    se(2);
    this.invuln = P.msInvuln;
  }

  // ---------- actions ----------
  setAction(code) {                            // fcn.08998550
    if (code === 0xf && this.punch && this.clock < P.punchGap) { this.action = code; return; }   // no restart before 20 frames
    this.action = code; this.rate = 1; this.knock = 0;
    const riding = this.riding;
    if (riding) this.botClip(code);
    switch (code) {
      case 0: this.motion(0, true); break;
      case 1: case 2:
        if (riding) { if (this.motionId !== 5) this.motion(5, true); }
        else this.motion(this.fire ? (code === 2 ? 6 : 4) : (code === 2 ? 5 : 3), true);
        break;
      case 3: case 9: this.robotVolley(); break;
      case 4: this.motion(0x10, true); break;
      case 5: this.motion(10, false); break;
      case 6: this.motion(9, false); if (this.lv.bazooka > 1) this.rate = P.bzRate; break;
      case 7: this.motion(0xb, false); break;
      case 8: this.motion(0xc, false); this.rate = 4; break;
      case 10: this.motion(7, false); this.rate = 2; break;
      case 0xb: this.motion(0xd, false); if (G.sceneFx) G.sceneFx(0); break;
      case 0xc: this.motion(0xe, false); if (G.sceneFx) G.sceneFx(1); break;
      case 0xd: this.motion(0xe, false); break;
      case 0xe: this.motion(0, false); this.paraStart(); break;
      case 0xf: {
        if (this.robotKind !== 4) break;
        this.motionId = -1; this.motion(6, false);       // the punch restarts its motion
        this.punch = true; this.swing = false; this.swingFresh = false; this.slow = 0;
        this.search(true);
        if (this.mgLock) this.yaw = Math.atan2(this.mgLock.pos.x - this.pos.x, this.mgLock.pos.z - this.pos.z);
        else if (stickOn() || (pad.now & (BIT.up | BIT.down | BIT.left | BIT.right))) this.yaw = this.moveAngle;   // turned to where the stick points
        break;
      }
    }
  }
  motion(id, loop) {                           // fcn.08995ef0: the same motion keeps its clock and only has its loop flag turned
    const a = this.actor.actions[CLIP[id]];
    if (!a) return;
    this.looping = loop;
    if (this.motionId === id) {
      if (a.loop === (loop ? THREE.LoopRepeat : THREE.LoopOnce)) return;
      a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, loop ? Infinity : 1);
      a.clampWhenFinished = !loop;
      if (loop) a.paused = false;
      return;
    }
    if (this.actor.current) this.actor.actions[this.actor.current].stop();
    a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, loop ? Infinity : 1);
    a.clampWhenFinished = !loop;
    a.reset().play();
    this.actor.current = CLIP[id];
    this.motionId = id;
  }
  botClip(code) {                              // the robot's own clip while it is ridden (not traced: inferred from the clips the models carry)
    const b = this.bot, k = this.robotKind, name = 'robot_0' + k + '_';
    if (this.botHold) { if (!b.ended) return; this.botHold = false; }
    if (code === 3 || code === 9 || code === 0xf) {
      if (b.actions[name + 'attack']) { b.play(name + 'attack', 0); this.botHold = code !== 0xf; return; }
    }
    b.play(name + (code === 1 || code === 2 ? 'run' : 'wait'), 0);
  }

  // ---------- damage ----------
  takeHit(info, attacker) {                    // fcn.0899dfa0 -> 0899e110
    if (this.invuln >= 1 || this.gone || !this.active || this.state === 1) return false;   // state === 1: drop guard (mine)
    if (this.riding) return false;
    const lvl = clamp((attacker ? attacker.level : info.level) || 0, 0, 4), before = this.life, small = !attacker || attacker.hitSize < 11;   // no level: 0, never NaN
    if (small) { this.setAction(0xb); this.invuln = P.hitInvuln; this.life = Math.max(0, this.life - P.small[lvl]); }
    else { this.setAction(0xc); this.invuln = 2 * P.hitInvuln; this.life = Math.max(0, this.life - P.big[lvl]); }
    this.request(4, 1);
    if (before > P.danger && this.life < 1) this.life = 1;   // a player who was not in danger survives the hit with 1
    this.dmgTimer = P.dmgTime;
    if (this.life <= 0) { this.setAction(0xd); this.pendingLife = 0; this.pendingDelay = 0; }
    if (this.action === 0xc || this.action === 0xd) {        // thrown away from the attacker (a hit without one: from where it landed)
      const from = attacker ? attacker.pos : info.at;
      if (from) this.moveAngle = this.yaw = Math.atan2(this.pos.x - from.x, this.pos.z - from.z);
      this.strafe = false; this.knock = 1 / 12;
    }
    this.clean = false; this.perfect = false;
    return true;
  }

  // ---------- the robot ----------
  ride(kind) {                                 // fcn.0899dbd0
    if (this.gone) return false;
    this.robotKind = kind; this.rideTimer = P.ride;
    if (!this.bot || this.botKind !== kind) {  // the player owns the robot's model from here on; it exists before the first clip is asked for
      if (this.bot) scene.remove(this.bot.obj);
      const clip = 'robot_0' + kind + '_attack', once = robotGltf(kind).animations.some(c => c.name.split('/').pop() === clip) ? [clip] : [];
      this.bot = new Actor(robotGltf(kind), { once }); this.botKind = kind;
      if (illustrated) dressRobot(this.bot, kind, model('data/wars/robot', 'robot_0' + kind).bounds);
      this.bot.obj.scale.setScalar(ROBOT);
      this.seat = this.bot.obj.getObjectByName('pc_position');
    }
    scene.add(this.bot.obj);
    this.setAction(0);
    se(0x27);
    this.life = clamp(this.life + 5, 0, this.maxLife); this.flags.heal = true;
    cam.wide();
    return true;
  }
  dismount() {                                 // fcn.0899dd40
    this.rideTimer = 0; this.punch = this.swing = this.swingFresh = false; this.slow = 0;
    this.invuln = 30;
    cam.normal();
    if (this.bot) scene.remove(this.bot.obj);
  }

  // ---------- life, levels, ammunition ----------
  heal(v) {                                    // fcn.0899d8a0
    this.life = clamp(this.life + v, 0, this.maxLife);
    if (v > 0) this.flags.heal = true;
  }
  gainMaxLife(v, frames = 0) {                 // fcn.0899d920: only the maximum rises; a delay queues it for the item's get animation
    if (frames !== 0) { this.pendingLife += v; this.pendingDelay = frames; return; }
    this.maxLife = Math.max(0, this.maxLife + v);
    this.life = clamp(this.life, 0, this.maxLife);
    if (v > 0) this.flags.maxLife = true;
  }
  tickBonus() {
    if (this.pendingDelay > 0 && --this.pendingDelay <= 0) { const v = this.pendingLife; this.pendingLife = 0; this.gainMaxLife(v); }
  }
  addAmmo(name, v) {                           // 0..99
    this.ammo[name] = clamp(this.ammo[name] + v, 0, 99);
    if (name === 'bazooka') this.flags.ammoBazooka = true; else if (name === 'grenade') this.flags.ammoGrenade = true; else this.flags.ammoMine = true;
  }
  unlock(id) {                                 // fcn.0896c7a0 -> fcn.0899d5d0: the level only, no ammunition
    if (id === 0) this.lv.grenade = 1; else if (id === 1) this.lv.mine = 1; else if (id === 2) this.lv.bazooka = 1; else if (id === 3) this.lv.mg = 2;
    else if (id === 4) this.lv.grenade = 2; else if (id === 5) this.lv.mine = 2; else if (id === 6) this.lv.bazooka = 2; else if (id === 7) this.infinite = true;
  }

  // ---------- the parachute (fcn.08998550 case 0xe, fcn.08995c18) ----------
  paraStart() {                                // folded until frame 30 of the drop
    this.para.mixer.stopAllAction();
    this.para.actions.para_open.reset().play(); this.para.mixer.update(0);
    this.para.current = 'para_open'; this.para.obj.visible = true; this.paraMode = 'hold';
  }
  paraOpen() { this.paraMode = 'open'; se(0x12); }
  paraLand() {                                 // it closes where it touched down
    this.para.mixer.stopAllAction();
    this.para.actions.para_close.reset().play(); this.para.current = 'para_close';
    this.paraPos.copy(this.pos); this.paraMode = 'close';
  }

  // ---------- what is drawn ----------
  sync() {                                     // fcn.0899a638
    const riding = this.riding, a = this.actor, g = G.terrain.ground(this.pos.x, this.pos.z);
    if (riding) this.bot.update();
    a.rate = this.rate; a.update();
    const pa = this.para;
    if (this.paraMode === 'open' || this.paraMode === 'close') {
      pa.update();
      if (this.paraMode === 'close' && pa.ended) { pa.obj.visible = false; this.paraMode = 'off'; }
    }
    if (pa.obj.visible) {
      if (this.paraMode === 'close') pa.obj.position.copy(this.paraPos); else pa.obj.position.copy(this.pos);
      pa.obj.rotation.set(0, this.yaw, 0);
    }
    const o = a.obj;
    if (riding) {                              // the robot carries the soldier at its seat (mine)
      const b = this.bot.obj;
      b.position.copy(this.pos); b.rotation.set(0, this.yaw, 0); b.updateMatrixWorld(true);
      if (this.seat) this.seat.getWorldPosition(o.position); else o.position.copy(this.pos);
    } else o.position.copy(this.pos);
    o.rotation.set(0, this.yaw, 0);
    let blink;
    if (riding) blink = this.rideTimer < 61 && (G.frame & 1);
    else blink = this.invuln > 0 && this.dmgTimer <= 0 && (G.frame & 1) === 1;
    o.visible = !blink;
    if (riding) this.bot.obj.visible = !blink;
    a.setTint(this.dmgTimer > 0 ? (this.dmgTimer & 1 ? DARK : FLASH) : WHITE);
    const armed = !riding && this.state !== 1;   // which action shows which weapon is mine
    this.rifle.root.visible = armed && (this.action < 3 || this.action === 5);
    this.bazooka.root.visible = armed && this.action === 6;
    this.costume?.update(this);
    o.updateMatrixWorld(true);
    if (this.rifle.muzzle) this.rifle.muzzle.getWorldPosition(this.muzzleR).sub(this.pos); else this.muzzleR.set(0, EYE, 0);
    if (this.bazooka.muzzle) this.bazooka.muzzle.getWorldPosition(this.muzzleB).sub(this.pos); else this.muzzleB.set(0, EYE, 0);
    if (g) {
      this.shadow.visible = true;
      this.shadow.position.set(this.pos.x, g.y + (this.state === 1 && this.stateTimer === 0 ? 0.3 : 0.05), this.pos.z);
      this.shadow.quaternion.setFromUnitVectors(UP, V1.set(g.nx, g.ny, g.nz).normalize());
      this.shadow.scale.setScalar(riding ? 1.6 : 1);
    } else this.shadow.visible = false;
    const gy = g ? g.y : this.pos.y;
    if (this.state === 1) this.camTarget.set(this.pos.x, this.pos.y + (this.pos.y - gy) * 0.1, this.pos.z);
    else this.camTarget.set(this.pos.x, this.pos.y + EYE, this.pos.z);
  }
}
