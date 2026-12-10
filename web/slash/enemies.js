// 爽快痛快！蔬菜斬呀斬 (slash) -- the vegetables, the giants, the items and the manager that spawns them.
// Every address is slash.ovl: the manager 0x0896d778, an enemy's update 0x08970820, its state setter 0x08976850, the damage
// function 0x08979570, the kill progression 0x0896f2e0, the level-up 0x08985b90 / 0x0896fda8, the mass-spawn end 0x0896fd10.
import * as THREE from 'three';
import { FPS, G, clamp, tmpA, tmpB } from './common.js';
import { Actor, loadModel, se } from './render.js';

const COL = n => G.data.params[n][2];           // a param.csv column that is the same in and out of a mass spawn
const VAL = (n, mass) => G.data.params[n][mass ? 3 : 2];
const KIND_FILE = k => k === 9 ? 'enemy12_model_lv0' : 'enemy' + String(k + 3).padStart(2, '0') + '_model_lv0';   // types 0..8 -> enemy03..11
export const KINDS = [0, 1, 2, 3, 4, 5, 6, 7, 8];
// the type table 0x899fbc0 + kind * 0x14: [HP, the rate the motions play at]; types 8 and 9 are all zero in the table
const TYPES = [[1, 1], [3, 1.4], [2, 1.2], [2, 1.2], [1, 1], [1, 1], [1, 1], [1, 1], [1, 1], [1, 1]];
const ONCE = ['mot_attack_13', 'mot_attack_14', 'mot_attack_15', 'mot_attack_16', 'mot_attack_17', 'mot_attack_18', 'mot_tojo_00', 'mot_tojo_01',
  'mot_damage_00', 'mot_damage_01', 'mot_damage_02', 'mot_damage_04', 'mot_damage_05', 'mot_damage_06', 'mot_damage_07', 'mot_damage_08',
  'mot_damage_10', 'mot_damage_11', 'mot_damage_12', 'mot_damage_14', 'mot_damage_15', 'mot_damage_16', 'mot_clash_00'];
const DEATH = ['mot_damage_01', 'mot_damage_02', 'mot_damage_10', 'mot_damage_11', 'mot_damage_12'];   // states 7: motions 12, 13, 19-21
// the four doors at 0x89a8db0 -- (11, 11), (-11, 11), (-11, -11), (11, -11) in the game's x; the page mirrors x
const DOORS = [[-11, 11], [11, 11], [11, -11], [-11, -11]];
const EDGE = 10.5;                              // the table's edge for a vegetable: the cook's 9.5 + 1.0
const GIANT_SCALE = 2.5;                        // (mine) the engine's size of a giant was not read

const files = new Map(), ready = new Map();      // the promise of a file, and the file itself once it is in
const veggieFile = name => { if (!files.has(name)) files.set(name, loadModel(name).then(g => { ready.set(name, g); return g; })); return files.get(name); };
const got = name => ready.get(name);
export const preload = () => Promise.all([...KINDS.map(k => veggieFile(KIND_FILE(k))), veggieFile('item_h01'),
                                          ...[1, 2, 3, 4, 5].map(k => veggieFile('item_w0' + k))]);

export class Veggie {
  constructor(gltf, clips, kind, slot, boss) {
    this.actor = new Actor(gltf, { once: ONCE, clips });
    this.obj = new THREE.Group(); this.obj.add(this.actor.obj);
    this.pos = this.obj.position; this.kind = kind; this.slot = slot; this.boss = boss;
    this.hp = this.maxHp = TYPES[kind][0];
    this.gauge = 0.5;                           // a giant's shown share of life (+0x770): it trails half the real one by 0.02 a frame
    this.scale = boss ? GIANT_SCALE : 0;        // 0: appears at the scale 0.1, 0.2, ... (the +0x434 of state 0)
    this.state = 9; this.sf = 0; this.gone = false; this.hitSwing = false; this.chase = 0;
    this.target = new THREE.Vector3(); this.vy = 0; this.stun = 0; this.timer = 0; this.slide = null;
    // the class of a giant (0x08970210): 20 % never chase (1), 20 % are always in reach and always tick (2)
    this.cls = 0; if (boss) { const r = G.rng.unit() - 0.2; this.cls = r < 0 ? 1 : r < 0.2 ? 2 : 0; }
    this.yaw = 0;
  }
  face(x, z) { this.yaw = Math.atan2(x, z); this.obj.rotation.set(0, this.yaw, 0); }
  get walk() { return this.boss ? 'mot_run_04' : 'mot_run_00'; }
  get wait() { return this.boss ? (this.idleFlag === 1 ? 'mot_wait_07' : 'mot_wait_06') : 'mot_wait_00'; }   // motion 0 / 27 / 28
  // the state setter 0x08976850: every state starts its motion; the walk / wait motions loop, the rest play once
  set(n) {
    this.state = n; this.sf = 0;
    const a = this.actor, R = G.rng;
    const at = (name, frame = 0) => { a.restart(name); if (a.action) a.action.time = frame / FPS; };
    switch (n) {
      case 0: if (this.boss) at('mot_tojo_00'); else at('mot_wait_00', R.int(30)); break;      // (the pumpkin: mot_wait_05)
      case 1: at(this.walk); break;
      case 2: at(this.wait, this.boss ? 0 : R.int(30)); break;
      case 3: at(this.walk); break;              // (the entry of state 3 was not read: the walk clip is my guess)
      case 4:
        this.hitDone = false;
        if (this.boss) {
          this.atk = R.int(4); if (this.atk === 3) this.target.copy(G.player.pos);
          at('mot_attack_' + (15 + this.atk));
        } else { at('mot_attack_13'); se('04_sword_enemy'); }
        break;
      case 5: at(this.wait, R.int(30)); break;
      case 6: at(this.wait); this.vy = 0.1; break;
      case 7: if (!this.boss) at(DEATH[R.int(DEATH.length)]); this.timer = 0; break;
      case 8: {                                    // leaves by the door farthest from the cook
        let best = DOORS[0], bd = -1;
        for (const d of DOORS) { const dd = (d[0] - G.player.pos.x) ** 2 + (d[1] - G.player.pos.z) ** 2; if (dd > bd) { bd = dd; best = d; } }
        this.target.set(best[0] * 1.2, 0, best[1] * 1.2); at(this.walk); break;
      }
    }
  }
  tick(mgr) {
    const P = mgr.P, pl = G.player, R = G.rng, sf = ++this.sf;
    const dx = pl.pos.x - this.pos.x, dz = pl.pos.z - this.pos.z, d2 = dx * dx + dz * dz;
    const inRange = this.cls === 2 || d2 <= P.range * P.range;
    // off the edge of the table (states 2..5), or the cook is thrown up / out: everybody leaves
    if (this.state >= 2 && this.state <= 5 && (Math.abs(this.pos.x) > EDGE || Math.abs(this.pos.z) > EDGE)) { mgr.dropChase(this); this.set(6); }
    if ((pl.state === 7 || pl.state === 5) && this.state !== 7 && this.state !== 8) { mgr.dropChase(this); this.set(8); }
    // the decision of states 0..2: in reach -> wait (2), and the attack ticks there; out of reach and told to chase -> 3
    if (this.state <= 2) {
      if (inRange) {
        if (this.state !== 2) this.set(2);
        else if (this.idleFlag !== 1 || this.cls === 2) {
          const bp = this.boss ? mgr.bossP() : null, frq = Math.max(1, this.boss ? bp.period : P.period);
          const ph = frq / 10 < 1 ? 0 : (this.slot % Math.floor(frq / 10)) * 10;
          if (pl.state !== 7 && pl.state !== 5 && pl.state !== 4 && ph === mgr.frame % frq && R.int(100) < (this.boss ? bp.prob : P.prob)) this.set(4);
        }
      } else if (this.chase && this.state !== 3 && this.cls !== 1) this.set(3);
    }
    // states 0..4 within 0.707 of the cook (the squared distance under 0.5, 0x08970820): moved 0.1 off him, and that is its frame
    const pushed = this.state < 5 && d2 < 0.5 && d2 > 1e-6;
    if (pushed) { const d = Math.sqrt(d2); this.pos.x -= dx / d * 0.1; this.pos.z -= dz / d * 0.1; }
    else switch (this.state) {
      case 0:
        if (this.boss) {
          if (sf === 11) { G.game.shake(25, 0.3); se('04_boss_v_1'); se('04_boss_foot2'); }
          if (this.actor.ended && sf > 4) this.set(2);
        } else { this.scale += 0.1; if (this.scale >= 1) { this.scale = 1; this.set(1); } }
        break;
      case 1: {
        const tx = this.target.x - this.pos.x, tz = this.target.z - this.pos.z, d = Math.hypot(tx, tz);
        if (d > 1.0) {
          const sp = P.speed * (this.boss ? COL(22) : 1);
          this.pos.x += tx / d * sp; this.pos.z += tz / d * sp; this.face(tx, tz);
          if (Math.abs(this.pos.x) > EDGE || Math.abs(this.pos.z) > EDGE) this.target.set(clamp(this.target.x, -9, 9), 0, clamp(this.target.z, -9, 9));
        } else this.set(2);                      // (the pumpkin hops on to the next door here)
        break;
      }
      case 2:
        // who may come at the cook: as many as the limit says chase for 90 frames; past the limit one in three stands idle
        if (!this.chase && this.idleFlag !== 1) {
          if (mgr.chasers < Math.floor(P.attackers)) { this.chase = 1; mgr.chasers++; this.chaseTimer = COL(21); }
          else if (!mgr.mass && mgr.idlers < 5 && R.int(3) === 0) { this.idleFlag = 1; mgr.idlers++; }
        }
        // an idle one looks up again at once in a mass spawn, or when the cook is within 1.0 and more than 0.7 rad off the way it faces
        if (this.idleFlag === 1) {
          const turn = Math.acos(clamp((Math.sin(this.yaw) * dx + Math.cos(this.yaw) * dz) / (Math.sqrt(d2) || 1), -1, 1));
          if (mgr.mass || (d2 < 1.0 && turn > 0.7)) { this.idleFlag = 0; mgr.idlers--; }
        }
        break;
      case 3:
        if (--this.chaseTimer <= 0) { mgr.dropChase(this); this.set(2); }
        else if (inRange) { mgr.dropChase(this); this.set(2); }
        else {
          const d = Math.sqrt(d2) || 1, sp = P.speed * (this.boss ? COL(22) : 1);
          this.pos.x += dx / d * sp; this.pos.z += dz / d * sp; this.face(dx, dz);
          if (this.boss && (Math.floor(this.actor.frame) === 5 || Math.floor(this.actor.frame) === 25)) se('04_boss_foot');
        }
        break;
      case 4: {
        const f = Math.floor(this.actor.frame);
        let win;
        if (!this.boss) win = f === 25 || f === 26;                      // motion 8: frames 25-26
        else win = this.atk === 0 ? f >= 27 && f <= 29 : this.atk === 1 ? f >= 26 && f <= 27
               : this.atk === 2 ? (f >= 19 && f <= 21) || (f >= 43 && f <= 45) : f >= 32 && f <= 33;
        if (win && !this.hitDone && pl.invuln < 1) {
          const r = P.range + (this.boss && this.atk >= 2 ? 0.5 : 0);
          if (d2 <= r * r) { this.hitDone = true; se('04_sword_hit'); pl.hurt(tmpA.set(dx, 0, dz), this.boss ? 2 : 1); }
        }
        if (this.actor.ended && sf > 4) this.set(2);
        break;
      }
      case 5: if (--this.stun < 1) this.set(2); break;
      // off the table: the engine's y climbs 0.1, then 0.01 more a frame, to 4.0 -- a drop below the table's top
      case 6: this.pos.y -= this.vy; this.vy += 0.01; if (this.pos.y < -4.0) this.set(7), mgr.progress(this); break;
      case 7:
        if (this.boss) { if (sf > 45) this.gone = true; break; }
        if (this.slide) {                          // a struck body: slides, and a batted one cuts what it passes
          this.pos.x += this.slide.x; this.pos.z += this.slide.z; this.slide.n--;
          if (this.slide.bat) for (const o of mgr.list) {
            if (o === this || o.gone || o.boss || o.state === 7 || o.state === 8 || o.state === 9) continue;
            const r = 0.7 + G.player.level / 5;
            if ((o.pos.x - this.pos.x) ** 2 + (o.pos.z - this.pos.z) ** 2 < r * r) mgr.damage(o, 999, 0, 0);
          }
          if (Math.abs(this.pos.x) > EDGE || Math.abs(this.pos.z) > EDGE) { this.pos.y -= 0.2; if (this.pos.y < -3) this.gone = true; this.slide = null; break; }
          if (this.slide.n <= 0) this.slide = null;
        }
        if (++this.timer > mgr.P.corpse) { this.pos.y -= 0.0333; if (this.pos.y < -1) this.gone = true; }   // then it sinks
        break;
      case 8:
        if (Math.abs(this.pos.x) > EDGE + 0.5 || Math.abs(this.pos.z) > EDGE + 0.5) this.gone = true;
        else {
          const tx = this.target.x - this.pos.x, tz = this.target.z - this.pos.z, d = Math.hypot(tx, tz) || 1, sp = P.speed * (this.boss ? COL(22) : 1);
          this.pos.x += tx / d * sp; this.pos.z += tz / d * sp; this.face(tx, tz);
        }
        break;
    }
    // a giant's shown share of life comes down 0.02 a frame, never above half the real one (+0x770)
    if (this.boss && this.state !== 7) { const half = this.hp / this.maxHp * 0.5; if (half < this.gauge) this.gauge = Math.max(half, this.gauge - 0.02); }
    // the rate of the motion: the type's rate, a giant's by its shown share of life (0.5 * ratio + 2.5, or + 3.0)
    let rate = TYPES[this.kind][1];
    if (this.boss) rate *= 0.5 * Math.max(0, this.hp / this.maxHp) + ([2, 3, 8].includes(this.kind) ? 3.0 : 2.5);
    this.actor.rate = rate;
    this.obj.scale.setScalar(Math.max(0.02, this.scale));
    this.actor.update();
  }
}

// an item on the table: a weapon (1..5) or a heart (5 is the heart's own kind in the lottery)
class Item {
  constructor(kind, x, z) {
    this.actor = new Actor(got(kind === 5 ? 'item_h01' : 'item_w0' + kind));
    this.obj = this.actor.obj; this.pos = this.obj.position; this.kind = kind;
    const a = G.rng.unit() * Math.PI * 2;
    this.vel = new THREE.Vector3(Math.sin(a) * 0.08, 0.18, Math.cos(a) * 0.08);   // (mine) a short toss: about 2.5 units in 33 frames
    this.pos.set(clamp(x, -EDGE, EDGE), 0.4, clamp(z, -EDGE, EDGE));
    this.landed = false; this.life = 0; this.gone = false;
  }
  tick(mgr) {
    const pl = G.player;
    if (!this.landed) {                          // the toss: 0.3 sideways, then down (the arc is mine)
      this.pos.add(this.vel); this.vel.y -= 0.012;
      if (this.pos.y <= 0) { this.pos.y = 0; this.landed = true; this.life = COL(186); }
    } else if (--this.life <= 0) { se('04_item_lost'); this.gone = true; }
    this.obj.rotation.y += 0.05236;              // 3 degrees a frame
    this.obj.visible = !(this.landed && this.life < 90 && this.life % 6 < 3);   // blinks through the last 90 frames
    if (!this.landed || pl.state === 7) return;
    const r = this.kind === 5 ? 1.0 : 0.5, dx = pl.pos.x - this.pos.x, dz = pl.pos.z - this.pos.z;
    if (dx * dx + dz * dz < r * r) { this.gone = true; mgr.pickup(this); }
  }
}

export class EnemyMgr {
  constructor(clips) { this.clips = clips; this.list = []; this.items = []; this.on = false; this.reset(); }
  reset() {
    for (const v of this.list) v.obj.removeFromParent();
    for (const it of this.items) it.obj.removeFromParent();
    this.list = []; this.items = []; this.frame = 0; this.slot = 0;
    this.kills = 0; this.combo = 0; this.maxCombo = 0; this.comboAtSwing = 0;
    this.mass = false; this.killsMass = 0; this.killsSince = 0; this.extra = 0; this.massEnd = COL(46);   // row 46: 70
    this.interval = COL(50);                     // row 50: every 60 kills of the normal phase
    this.massLevels = 0; this.intervalUps = 0; this.events = 0;   // EM+0x12e8, P.+0x1d4, P.+0x1b4 (the last one is shared by the two blocks below)
    this.typeKills = KINDS.map(() => 0); this.trophies = []; this.trophyQ = []; this.hold = 0;   // the kills of each type this run, the trophies it earned, the ceremonies waiting, the frames without spawning
    this.giantN = 0; this.giantWarn = 0; this.giants = 0;
    this.chasers = 0; this.idlers = 0; this.milestone = 0;
    this.kinds = [0, 1, 2];                      // (mine) the three kinds the first stretch uses; the lottery replaces them
    this.recalc();
  }
  // the parameters as they stand: a level-up adds its step and keeps the result only while it is below the cap
  // (0x08985b90: value += add; if (value < limit) keep; else value = limit -- so the attack period, 91 + 3 against a
  // cap of 31, lands on 31 with the first level-up and stays there)
  recalc() {
    const L = G.player ? G.player.maxLevel : 0;
    const st = (row, inc, lim, l = L) => { const v = row + inc * l; return l > 0 && !(v < lim) ? lim : v; };
    const m = this.mass;
    this.P = {
      cap: st(VAL(1, m), VAL(2, m), VAL(3, m)),
      speed: st(VAL(4, m), VAL(5, m), VAL(6, m)),
      range: st(VAL(7, m), VAL(8, m), VAL(9, m)),
      period: L > 0 ? VAL(12, m) : VAL(10, m), // + VAL(11, m) is never below the cap of row 12 once L > 0
      prob: st(VAL(13, m), VAL(14, m), VAL(15, m)),
      attackers: st(VAL(16, m), VAL(17, m), VAL(18, m)) + (m ? this.extra : 0),
      itemEvery: COL(184) + COL(185) * L,
      corpse: VAL(0, m),
    };
  }
  // a giant's numbers: 30 + 10 a step, the period 91 - 3 a step, the chance 50 + 5 a step
  bossP() {
    const m = this.mass, k = this.kills;
    return { hp: VAL(23, m) + VAL(24, m) * Math.min(COL(26), Math.floor(k / VAL(25, m))),
             period: Math.max(1, VAL(27, m) - VAL(28, m) * Math.min(COL(30), Math.floor(k / VAL(29, m)))),
             prob: VAL(31, m) + COL(32) * Math.min(COL(34), Math.floor(k / COL(33))) };
  }

  // ---------- the frame ----------
  step() {
    const pl = G.player;
    this.frame++;
    // one vegetable a frame while there is room (corpses keep their slot), none while the cook is thrown up or out of the game,
    // and none in the second the giant's warning counts down (fcn_0896d778)
    // (the giant's own spawn is the first after the warning and passes over the cap; the trophy ceremony holds the rest back)
    const room = this.giantPending || this.list.length < this.P.cap;
    if (this.on && this.giantWarn < 1 && this.hold < 1 && room && pl.state !== 7 && pl.state !== 5) this.spawnOne();
    if (this.giantWarn > 0 && --this.giantWarn === 0) G.game.warn(false);
    if (this.hold > 0 && --this.hold === 0 && this.trophyQ.length) G.game.trophyNext();
    for (const v of this.list) if (!v.gone) v.tick(this);
    for (const it of this.items) if (!it.gone) it.tick(this);
    this.sweep();
  }
  sweep() {
    this.list = this.list.filter(v => { if (v.gone) { v.obj.removeFromParent(); if (v.chase) this.chasers--; } return !v.gone; });
    this.items = this.items.filter(it => { if (it.gone) it.obj.removeFromParent(); return !it.gone; });
  }
  spawnOne() {
    const R = G.rng, pl = G.player, r = () => R.unit() * 18 - 9;
    // the giant comes with the first spawn after its warning has counted down
    if (this.giantPending && this.giantWarn === 0) {
      this.giantPending = false;
      const v = this.add(this.giantKind, R.unit() * 18 - 9, -8.0, true);
      const bp = this.bossP(); v.hp = v.maxHp = bp.hp;
      G.game.focus(v); se('04_alert');
      return;
    }
    let tx = r(), tz = r();
    if (this.mass) { if (R.int(2)) tx += (R.int(2) ? 1 : -1) * R.unit() * 11; else tz += (R.int(2) ? 1 : -1) * R.unit() * 11; }
    // the door nearest to the target, among the three that are not the one nearest the cook (0x0896e2a8: the least distance wins)
    const pd = DOORS.map(d => (d[0] - pl.pos.x) ** 2 + (d[1] - pl.pos.z) ** 2), near = pd.indexOf(Math.min(...pd));
    let best = -1, bd = Infinity;
    DOORS.forEach((d, i) => { if (i === near) return; const dd = (d[0] - tx) ** 2 + (d[1] - tz) ** 2; if (dd < bd) { bd = dd; best = i; } });
    const v = this.add(this.kinds[R.int(this.kinds.length)], DOORS[best][0], DOORS[best][1], false);
    v.target.set(tx, 0, tz);
    return v;
  }
  add(kind, x, z, boss) {
    const v = new Veggie(got(KIND_FILE(kind)), this.clips, kind, this.slot++, boss);
    v.pos.set(x, 0, z); v.set(0);
    if (boss) this.giants++;
    this.list.push(v); G.world.add(v.obj);
    return v;
  }
  spawn(kind, x, z, motion) {                    // the test API: a vegetable of a kind at a place
    const v = this.add(kind, -x, z, false); v.scale = 1; v.target.set(-x, 0, z);
    if (motion) { v.actor.restart(motion); }
    return v;
  }
  clear() { this.on = false; this.list = []; this.items = []; this.sweep(); }
  dropChase(v) { if (v.chase) { v.chase = 0; this.chasers--; } }

  // ---------- what the cook's swings ask for ----------
  near(pos, r) {
    for (const v of this.list) if (!v.gone && !v.boss && v.state >= 1 && v.state <= 5 && (v.pos.x - pos.x) ** 2 + (v.pos.z - pos.z) ** 2 < r * r) return true;
    return false;
  }
  wallAt(pos) {                                  // 0x0897b138: which edge the cook is pinned to, or -1
    if (pos.x >= 9.5) return 0; if (pos.x <= -9.5) return 1; if (pos.z >= 9.5) return 2; if (pos.z <= -9.5) return 3; return -1;
  }
  swingStart() {                                 // the combo that did not grow since the last swing starts over
    if (this.comboAtSwing === this.combo) this.combo = 0; else this.comboAtSwing = this.combo;
    for (const v of this.list) v.hitSwing = false;
  }
  clearHitFlags() { for (const v of this.list) v.hitSwing = false; }
  // the damage function 0x08979570: dmg = the swing's power, killType 1 = knocked away
  damage(e, dmg, killType, point) {
    const pl = G.player, w = pl.weapon - 1;
    if ((w === 0 || w === 1) && pl.step < 2) G.game.shake(25, 0.1);
    e.hp = Math.max(0, e.hp - dmg);
    this.combo++; if (this.combo > this.maxCombo) this.maxCombo = this.combo;
    // a kill by one of the finishing motions (16, 17, 8, 26, 27, 37, 38: death kind 2) counts twice
    if (e.hp <= 0 && FINISH.includes(pl.id)) { this.combo++; if (this.combo > this.maxCombo) this.maxCombo = this.combo; }
    pl.cutOne();
    if (e.hp <= 0) {
      // a body struck by the third swing of the fork or the pan flies off at 4.0; a batted one is the chain's projectile
      e.launch = (w === 2 || w === 3) && pl.step === 2 ? 4.0 : w === 4 ? 0.6 : 0;
      this.kill(e, killType);
    } else if (e.boss) {
      se('04_boss_hit'); e.stun = 3;
      tmpA.copy(e.pos).sub(pl.pos).setY(0).normalize().multiplyScalar(0.2); e.pos.add(tmpA);   // pushed off the point a little
    } else { e.stun = 3; this.dropChase(e); e.set(5); }
  }
  kill(e, killType) {
    this.dropChase(e);
    if (e.boss) {
      se('04_boss_die'); G.game.shake(25, 0.3); e.set(7); this.giants--;
    } else {
      se(['04_kill_piiman', '04_kill_tomato', '04_kill_renkon'][this.kills % 3]);
      e.set(7);
      if (e.launch > 0) {
        tmpA.copy(e.pos).sub(G.player.pos).setY(0);
        const bat = G.player.weapon === 5;          // (mine) a batted body flies 0.5 a frame for 24 frames, the others 0.4 for 12
        tmpA.normalize().multiplyScalar(bat ? 0.5 : 0.4);
        e.slide = { x: tmpA.x, z: tmpA.z, n: bat ? 24 : 12, bat };
      }
    }
    this.progress(e);
  }
  // the kill progression 0x0896f2e0(EM, 1)
  progress(e) {
    const pl = G.player, R = G.rng;
    this.kills++;
    if (!this.mass) this.killsSince++;
    this.killsMass++;
    // the experience: 1.0 plus the combo's share, and the level-up is only booked here
    const c = this.combo;
    pl.exp += 1 + (c < 10 ? 0 : c < 25 ? 0.2 : c < 50 ? 0.3 : c < 100 ? 0.4 : 0.5);
    const need = G.data.levelup[pl.level + pl.booked];
    if (need && c >= need[1]) { pl.booked++; se('04_gauge_up'); }
    while (this.milestone < MILESTONES.length && this.kills >= MILESTONES[this.milestone]) this.milestone++;
    // a giant is due every 200 kills from the 100th, while fewer than five are up
    if (this.kills === COL(35) + COL(36) * this.giantN) {
      this.giantN++;
      if (this.giants < 5) { this.giantPending = true; this.giantWarn = 60; this.giantKind = this.bossBag(); G.game.warn(true); }
    }
    if (this.kills % COL(179) === 0) this.lottery();          // row 179: every 500 kills the kinds are drawn again
    if (this.killsMass > 0 && this.killsMass % VAL(19, 1) === 0 && this.extra < VAL(20, 1)) { this.extra++; this.recalc(); }   // one more attacker a 50 kills; it only counts in a mass spawn
    // the stretches of the normal phase: every 60 kills of one (row 50) the next grows by 10, and so does the end of the
    // mass spawn (at most 23 times, row 48); once two level-ups were spent inside a mass spawn it shrinks by 10 instead
    if (!this.mass && this.killsSince > 0 && this.killsSince % this.interval === 0) {
      if (this.massLevels < COL(54)) { this.interval += COL(47); if (this.events < COL(48)) { this.events++; this.massEnd += COL(47); } }
      else if (this.massLevels === COL(54)) this.interval = Math.max(10, this.interval - COL(47));   // (mine) never below 10
      this.killsMass = 0; this.killsSince = 0;
    }
    if (e.kind < KINDS.length) { this.typeKills[e.kind]++; G.game.tally(e.kind, this.typeKills[e.kind]); }   // the trophies, per type
    // an item every so many kills, or a heart by chance
    // an item every so many kills of a common vegetable (0x08976850); a giant's death leaves a heart by chance, 50 less 2 a 100 kills
    if (!e.boss && this.P.itemEvery > 0 && this.kills % this.P.itemEvery === 0) this.lotteryItem(e);
    else if (e.boss && R.int(100) < Math.max(0, COL(200) - COL(201) * Math.min(COL(203), Math.floor(this.kills / COL(202))))) this.addItem(5, e);
    if (e.boss) this.startMass();
  }
  // the kinds of vegetable: 3, 4, 5 or 7 of the nine, drawn every 500 kills (5 / 20 / 50 / 25 percent)
  lottery() {
    const r = G.rng.int(100), n = r < COL(180) ? 3 : r < COL(181) ? 4 : r < COL(182) ? 5 : 7, bag = [...KINDS];
    for (let i = bag.length - 1; i > 0; i--) { const j = G.rng.int(i + 1); [bag[i], bag[j]] = [bag[j], bag[i]]; }
    this.kinds = bag.slice(0, n);
  }
  bossBag() { return KINDS[G.rng.int(KINDS.length)]; }       // (the giant's own bag 0x0896fbb8 cycles the kinds)
  // the item lottery: 15 lots per weapon the level has opened (rows 187-196), the heart's lots by the hearts left
  lotteryItem(e) {
    const pl = G.player, bag = [];
    for (let k = 1; k <= 5; k++) if (pl.level + 1 >= COL(187 + 2 * (k - 1) + 1)) for (let i = 0; i < COL(187 + 2 * (k - 1)); i++) bag.push(k);
    const hw = pl.hearts >= 5 ? COL(197) : pl.hearts >= 3 ? COL(198) : COL(199);
    for (let i = 0; i < hw; i++) bag.push(5);
    this.addItem(bag.length ? bag[G.rng.int(bag.length)] : 5, e);
  }
  addItem(kind, e) {
    if (this.items.length >= 3) return;
    const it = new Item(kind, e.pos.x, e.pos.z);
    this.items.push(it); G.world.add(it.obj);
    se(kind === 5 ? '04_life_app' : '04_item_app');
  }
  pickup(it) {
    const pl = G.player;
    if (it.kind === 5) { pl.hearts = Math.min(pl.maxHearts, pl.hearts + 2); se('04_life_up'); }
    else if (it.kind === pl.weapon) se('04_item_get');
    else {
      pl.setWeapon(it.kind); pl.setState(0); se('04_item_get');
      if (this.combo > 0) { this.combo = 0; this.comboAtSwing = 0; }
      pl.step = 2;
    }
  }
  // the end of a chain (0x0897ddc8): the combo is gone, and a booked level-up is applied -- nothing else; in particular a mass
  // spawn outlives a chain that booked none
  chainEnd() { this.combo = 0; this.comboAtSwing = 0; this.applyLevels(); }
  // the cook was hit (the case 3 of 0x089843a8): the combo is gone, and the mass spawn ends once enough were killed since the
  // last stretch boundary; the level-up applied after it (Player.hurt) ends it as well
  playerHit() { this.combo = 0; this.comboAtSwing = 0; this.massEndCheck(true); }
  // the booked level-up is applied when the chain ends or when the cook is hit; applying one is the other way a mass spawn ends
  // (func_0x0896fd10(EM, 0) stands right after both loops, inside their "booked >= 1"). Each of the booked ones is applied in
  // turn: the next level's hits rise, and one spent inside a mass spawn (fcn.0896fda8) lengthens the next stretch by 5, twice
  applyLevels() {
    const pl = G.player;
    if (pl.booked < 1) return;
    const n = pl.booked;
    pl.booked = 0;
    for (let i = 0; i < n; i++) {
      pl.level = Math.min(COL(45) - 1, pl.level + 1); pl.limit++;   // the cook starts at Lv 1, so 29 steps reach the cap of 30
      if (this.mass && this.massLevels < COL(53)) {
        this.massLevels++;
        if (this.intervalUps < COL(52)) { this.intervalUps++; this.interval += COL(51); }
      }
    }
    if (pl.level > pl.maxLevel) { pl.maxLevel = pl.level; this.recalc(); }
    se('04_gauge_up');
    this.massEndCheck(false);
  }
  // a giant's death turns the mass spawn on; 0x0896fd10 turns it off: when hit after massEnd kills (46: 70) counted from the
  // last stretch boundary -- nothing resets that count here -- or when a booked level-up is applied
  startMass() {
    if (this.mass) return;
    this.mass = true; this.recalc();
    G.game.banner(0);
  }
  massEndCheck(whenHit) {
    if (!this.mass) return;
    if (whenHit && this.killsMass < this.massEnd) return;
    this.mass = false; this.extra = 0;
    if (this.events < COL(48)) { this.events++; this.massEnd += COL(47); }   // 0x0896fd10: the next end is 10 further, 23 times at most
    this.recalc();
    G.game.banner(2);
    for (const v of this.list) if (!v.gone && !v.boss && v.state !== 7 && v.state !== 8 && v.state !== 9) { this.dropChase(v); v.set(8); }
  }
}
// the kill milestones 0x089a8220: the fourth one (700) is what makes the cook run faster
const MILESTONES = [100, 250, 450, 700, 1000, 1350, 1750, 2200, 2700, 3000];
const FINISH = [16, 17, 8, 26, 27, 37, 38];     // the cook's motions that kill with the death kind 2 (0x08979570)
// the nine types in the order of enemy03..11_model_lv0, named (mine: the game keeps no names for them) in the zh-TW words
export const KIND_TW = ['紅蘿蔔', '白蘿蔔', '青椒', '番茄', '茄子', '洋蔥', '高麗菜', '蓮藕', '地瓜'];
