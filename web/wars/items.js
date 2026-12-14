// 立體模型大作戰 (wars) -- items: the drop object (fcn.089a01c0..089a1b48), the roll a dead enemy makes (fcn.08984970), pick-up
// (fcn.0899d6d0), the rescued-soldier burst objects (fcn.089ac338..089adac8), the robot (fcn.089a5420..089a7640) and the transport
// helicopter (fcn.089a6708 / 089a6aa0) with its summon rule (fcn.0896c930).
// What this file expects of the player object (player.js): pos, radius, life, gone, rideTimer (> 0 while riding), unlocked {bazooka,
// grenade, mine}, ammo {bazooka, grenade, mine}, infinite, flags (per-frame HUD flags), powGauge, heal(v), gainMaxLife(v, frames),
// addAmmo(name, v), tickBonus(), ride(kind) -> bool.
import * as THREE from 'three';
import { G, DEG, clamp, row, model, Rng, tmpA, tmpB, tmpC, illustrated } from './common.js';
import { dressRobot, dressPlane } from './fleet.js';
import { dressItem, signal, survivor } from './supplies.js';
import { scene, camera, cam, se, stopSe, loadGLB, loadTex, PNG10, Actor } from './render.js';
import { Obj, sphere, overlap, addScore } from './objects.js';

export const ITEM = [];
const ONCE = ['item00_hakai', 'wars_nomissbonus', 'wars_perfectbonus', 'coin_get00'];   // clips that play a single time
const SUPPLY = ['药箱', '上限', '手雷', '地雷', '火箭', '金币'];
const AMMO = { 2: 'grenade', 3: 'mine', 4: 'bazooka' };                                   // item type -> the player's ammo counter
const gltfs = {};
const parts = (it, special) => { const p = 'data/' + it.dir.replace(/^\/+/, '') + (special ? it.special : it.model), i = p.lastIndexOf('/'); return [p.slice(0, i), p.slice(i + 1)]; };
const entry = (it, special) => model(...parts(it, special));
const hitRadius = it => {                                     // +0x58: clamp(table[7], 0.35, 0.5). How the run-time table takes it from the model was not read:
  const b = entry(it, false).bounds;                         // half the model's footprint is my stand-in
  return b ? clamp(Math.hypot((b[1][0] - b[0][0]) / 2, (b[1][2] - b[0][2]) / 2), 0.35, 0.5) : 0.35;
};
const clipFrames = (it, special) => { const n = special ? it.special : it.model, c = entry(it, special).clips.find(c => c.name.split('/').pop() === n); return c ? c.frames : 0; };
const bad = g => !g || g.attr === 0 || g.attr === 23;        // the two attributes every item test treats as "no valid ground"
const within = (a, b, r) => { const dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z; return dx * dx + dy * dy + dz * dz < r * r; };
const tri = t => t < 1 ? t : 2 - t;
let burstRng = new Rng(1), heliThreshold = 20, DROP_AT = [42, 60, 51], HELI_SPEED = 0.2;

export function initItems() {
  ITEM.length = 0;
  for (const r of G.data.tables.item.slice(1)) {
    const v = r[1];
    ITEM.push({ name: r[0], dir: v[0], model: v[1], special: v[2], type: v[3], value: v[4], scale: v[5], shadow: v[6], loop: v[7],
                blink: v[8], vanish: v[9], follow: v[10], breakScore: v[11] });
  }
  heliThreshold = 20;                                         // fcn.0896bd08: scene+0xa0 starts at 20
  burstRng = new Rng(1);                                     // independent 0x089b6d40, initialized at 0x089b3314
  DROP_AT = [Math.round(row('player', '輸送ヘリからロボ０落とし時間')[0] * 30), Math.round(row('player', '輸送ヘリからロボ１落とし時間')[0] * 30)];
  DROP_AT.push(Math.trunc((DROP_AT[0] + DROP_AT[1]) / 2));
  HELI_SPEED = row('player', '輸送ヘリの移動速度')[0] / 30;
}
export const resetItems = () => { heliThreshold = 20; };

export async function loadItems(progress) {
  const jobs = [];
  const take = (folder, name) => { const m = model(folder, name), key = folder + '/' + name; if (m && !gltfs[key]) jobs.push(loadGLB(m.file).then(g => { gltfs[key] = g; })); };
  for (const it of ITEM) { take(...parts(it, false)); take(...parts(it, true)); }
  for (let k = 0; k < 5; k++) take('data/wars/robot', 'robot_0' + k);
  take('data/wars/pc_item/c130', 'c130');
  const sprite = t => new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, side: THREE.DoubleSide });
  if (illustrated) {
    matHelp = sprite(signal('救援', '#ffb941'));
    matIn = sprite(signal('搭乘', '#64efc6'));
  } else {
    jobs.push(loadTex(PNG10 + 'pow/pow.png').then(t => { matPow = sprite(t); }));
    jobs.push(loadTex(PNG10 + 'menu/hukidashi_help.png').then(t => { matHelp = sprite(t); }));
    jobs.push(loadTex(PNG10 + 'menu/get_on.png').then(t => { matIn = sprite(t); }));
  }
  await Promise.all(jobs);
  if (progress) progress('道具');
}

// ---------- little billboards: the game's GIM pictures, as stored ----------
let matPow = null, matHelp = null, matIn = null;
function sheet(w, h, u0 = 0, v0 = 0, u1 = 1, v1 = 1) {      // u v 0,0 = the top left of the file (textures are loaded unflipped); whole file by default
  const g = new THREE.PlaneGeometry(w, h), uv = g.attributes.uv;
  uv.setXY(0, u0, v0); uv.setXY(1, u1, v0); uv.setXY(2, u0, v1); uv.setXY(3, u1, v1);
  return g;
}
const POW_CELLS = [0, 1, 2, 3].map(c => sheet(0.5, 0.5, c * 0.25, 0, c * 0.25 + 0.25, 0.25));   // the top row of pow.png: a cheering figure
const helpSheet = sheet(1.1, .55), rideSheet = illustrated ? sheet(1.24, .62) : sheet(.8, .8);
const supplyTags = new Map();
function supplyTag(type) {
  if (!supplyTags.has(type)) {
    const map = signal(SUPPLY[type], type === 0 ? '#83ffcf' : '#ffe78e');
    supplyTags.set(type, new THREE.MeshBasicMaterial({ map, transparent:true, depthTest:false, depthWrite:false }));
  }
  const tag = billboard(helpSheet, supplyTags.get(type));
  tag.renderOrder = 26;
  scene.add(tag);
  return tag;
}
function billboard(g, mat) { const m = new THREE.Mesh(g, mat); m.frustumCulled = false; m.renderOrder = 6; return m; }
const face = m => m.quaternion.copy(camera.quaternion);
let shadMat = null, shadSquare = null, shadRound = null;
function shadow(kind) {                                       // 影タイプ: 1 square, 2 round (only the coin has 2; that it is round is mine)
  if (!kind) return null;
  if (!shadMat) {
    shadMat = new THREE.MeshBasicMaterial({ color: 0x05070a, transparent: true, opacity: 0.42, depthWrite: false });
    shadSquare = new THREE.PlaneGeometry(0.7, 0.7); shadSquare.rotateX(-Math.PI / 2);
    shadRound = new THREE.CircleGeometry(0.4, 16); shadRound.rotateX(-Math.PI / 2);
  }
  const m = new THREE.Mesh(kind === 1 ? shadSquare : shadRound, shadMat);
  m.renderOrder = 2; scene.add(m);
  return m;
}

// ---------- the item drop ----------
export class Item extends Obj {
  constructor(kind, pos) {
    super();
    const it = ITEM[kind], r = hitRadius(it);
    // 089a01c0: +0x22 is zero except for medicine. Blasts bypass hitTest, so guard takeHit too.
    Object.assign(this, { kind: kind + 6, camp: 2, counted: false, targetable: it.type === 0 ? 10 : 0, itemKind: kind, row: it, scale: it.scale,
                          state: 1, stateFrame: 0, next: -1, delay: 0, yaw: 0, actor: null });
    this.radius = r * it.scale * (it.type === 5 ? 0.3 : 1);   // +0x8c collision sphere; the pick-up test itself uses +0x58 (pickR)
    this.pickR = r;
    this.vel.y = 0.2;                                         // 0x89b0e60, thrown up (game −Y)
    this.pos.copy(pos); this.prev.copy(pos);
    this.show(false);
    this.shadow = shadow(it.shadow);
    // Parked wrecks can cover the entire crate. Mark its actual pickup point, not the vehicle origin.
    this.tag = illustrated && it.vanish ? supplyTag(it.type) : null;
    if (this.tag) this.tag.visible = false;
    if (this.actor) this.actor.obj.position.copy(this.pos);
  }
  show(special) {                                             // the model, or the 特殊ファイル the get / break states swap in
    const it = this.row;
    if (this.actor) { scene.remove(this.actor.obj); this.actor = null; }
    const g = gltfs[parts(it, special).join('/')];
    if (!g) return;
    this.actor = new Actor(g, { once: ONCE });
    this.actor.play(special ? it.special : it.model, 0);
    if (illustrated) dressItem(this.actor, this.itemKind, special);
    this.actor.obj.scale.setScalar(this.scale);
    scene.add(this.actor.obj);
  }
  req(next, delay = 1) { this.next = next; this.delay = delay; }   // fcn.089a19d8, ticked by fcn.089a1b48 (5 frames after a hit)
  breakable() { return this.targetable > 0 && (this.state === 2 || this.state === 3); }
  hitTest(s) { return this.breakable() && overlap(s, sphere(this.pos, this.radius)); }
  takeHit() { if (!this.breakable()) return false; this.req(5, 5); return true; }
  collect(p) {                                                // slot 13 = fcn.089a1618
    if (this.state === 4 || this.state === 5) return;
    this.req(4);
    const r = this.row;
    if (r.type === 0) p.heal(r.value);
    else if (r.type === 1) p.gainMaxLife(r.value, clipFrames(r, true));   // fcn.0899d920: applied when the get animation has run
    else if (AMMO[r.type]) p.addAmmo(AMMO[r.type], r.value);
    else if (r.type === 5 && G.stats) G.stats.coins = (G.stats.coins || 0) + 1;
    if (this.tag) G.fx.pop('拾取' + SUPPLY[r.type], tmpA.copy(p.pos).setY(p.pos.y + 1.1), '#89ffdf');
    se(r.type === 0 || r.type === 1 ? 0x27 : r.type === 5 ? 0x40 : 0x29);
  }
  step() {                                                    // slot 4 = fcn.089a05f8
    const r = this.row;
    if (this.state === 1) {                                   // 089a09f8: the fall
      this.vel.y -= 0.0217778;                                // 0x89b0e58 (game +Y)
      this.pos.add(this.vel);
      const g = G.terrain.ground(this.pos.x, this.pos.z);
      if (g && this.vel.y < 0 && this.pos.y <= g.y + 0.2 * this.scale) { this.pos.y = g.y + 0.2 * this.scale; this.req(2); }
      else if (this.pos.y < -60) this.dead = true;            // off the map (never so in the game's fields)
    } else if (this.state === 2) {                            // 089a0bf0
      if (r.vanish && this.stateFrame === 300) this.req(3);   // 0x89b0e70: 10 s
    } else if (this.state === 3) {                            // 089a0c60: two more seconds, drawn on the odd frames only
      if (this.stateFrame === 60) this.dead = true;
    } else if (this.state === 4) {                            // 089a0c90
      if (r.type === 5 || r.type === 1) {
        if (r.follow && G.player) this.pos.copy(G.player.pos);
        if (this.stateFrame === 0) this.show(true);
        if (!this.actor || this.actor.ended) this.dead = true;
      } else this.dead = true;
    } else if (this.state === 5) {                            // 089a0f08
      if (this.stateFrame === 0) {
        if (r.breakScore > 0) { addScore(r.breakScore); G.fx.pop(String(r.breakScore), this.pos, 0); }   // a 0 shows no pop-up (mine)
        if (r.type !== 0) this.dead = true;
        else { this.show(true); se(0x2b); }
      } else if (!this.actor || this.actor.ended) this.dead = true;
    }
    if (this.dead) return;
    if (r.loop === 0) this.yaw += 3 * DEG;                    // fcn.089a1130: a spinning item
    // fcn.089a1b48: a request of the same state or one whose delay has not run out only counts the frame; delay 1 switches on the next tick
    if (this.next < 0 || this.state === this.next || --this.delay > 0) this.stateFrame++;
    else { this.state = this.next; this.next = -1; this.stateFrame = 0; }
    const odd = (G.frame & 1) === 1;
    if (this.actor) {
      this.actor.update();
      this.actor.obj.position.copy(this.pos);
      this.actor.obj.rotation.y = this.yaw;
      // 出現明滅: the game flips the node's scale every frame of the fall; with back faces culled that reads as a flicker, which is what is drawn
      this.actor.obj.visible = !(this.state === 1 && r.blink && !odd) && (this.state !== 3 || odd);
    }
    if (this.tag) {
      this.tag.visible = this.state < 4 && (this.state !== 3 || (this.stateFrame % 10) < 7);
      this.tag.position.copy(this.pos);
      this.tag.position.y += (this.state === 1 ? .7 : 1.35) + .07 * Math.sin(G.frame * .16);
      face(this.tag);
    }
    if (this.shadow) {
      const g = G.terrain.ground(this.pos.x, this.pos.z);
      this.shadow.visible = this.state !== 3 || odd;
      this.shadow.position.set(this.pos.x, (g ? g.y : this.pos.y) + 0.04, this.pos.z);
    }
  }
  dispose() {
    if (this.actor) scene.remove(this.actor.obj);
    if (this.shadow) scene.remove(this.shadow);
    if (this.tag) scene.remove(this.tag);
  }
}

// fcn.0899d6d0: the end of every player frame
export function pickUp(p) {
  if (p.gone) return;
  const pR = p.hitRadius ? p.hitRadius() : p.radius;           // fcn.0899c4b0: × 0.2 only in actions 3 / 4, which nothing ever starts, so the full radius
  for (const o of G.world.list) {
    if (!(o instanceof Item) || o.dead) continue;
    if (o.kind === 0xe || o.kind === 9 || o.kind === 0xa || within(p.pos, o.pos, pR + o.pickR)) o.collect(p);   // the life-up kinds need no distance
  }
  if (p.tickBonus) p.tickBonus();                             // the pending max-life-up waits for the get animation
}

// fcn.08984970: what a dead enemy leaves behind
const medicineOpen = kind => (G.rank ? G.rank() : 0) < row('game', kind === 0 ? '薬（小）が出なくなる階級' : '薬（大）が出なくなる階級')[0];
const medicineOut = () => G.world.list.some(o => o instanceof Item && !o.dead && o.itemKind <= 2);
export function dropItems(enemy) {
  const g = G.terrain.ground(enemy.pos.x, enemy.pos.z), p = G.player;
  if (bad(g)) return;                                         // died over no valid ground: nothing
  const r = G.rng.percent();                                  // one roll for all four slots
  let chosen = -1, total = 0;
  for (const [kind, w] of enemy.param.drops) {                // each slot: [item id, %]
    if (w < 1 || kind < 0) { total += w; if (r < total) break; continue; }   // an empty slot only moves the roll
    const it = ITEM[kind];
    let ok = true, weight = w;
    if (it.type === 0) {                                      // medicine: rank limits, one on the field, none while riding
      if ((kind === 1 && !medicineOpen(1)) || (kind === 0 && !medicineOpen(0)) || (p && p.rideTimer > 0) || medicineOut()) ok = false;
    } else if (AMMO[it.type]) {                               // only a weapon in use, and never past 99 rounds
      const n = AMMO[it.type];
      if (!p || !p.unlocked[n] || (p.infinite ? 100 : p.ammo[n]) >= 100) ok = false;
    }
    if (!ok) continue;                                        // a closed slot adds nothing
    if (!(p && p.heliSummoned) && it.type !== 0) weight = Math.trunc(w * 3 / 4);   // before the first helicopter: 3 / 4
    total += weight;
    if (r < total) { chosen = kind; break; }
  }
  if (chosen >= 0) {
    // Ground drops start at the centre (vt+0x50); flyers use the origin raised by 0.5.
    const at = enemy.flying ? tmpA.copy(enemy.pos).setY(enemy.pos.y + .5) : enemy.centre();
    G.world.add(new Item(chosen, at));
    se(ITEM[chosen].type === 0 ? 0x2a : 0x28);
    return;
  }
  if (enemy.kind !== 0x16) return;                            // トラック (model 3): the only source of the robot and of the bursts
  // 08984f1c / 089850b0: a blocked robot roll ends the branch. Otherwise rescue
  // has its own draw, even when all the eligible weights plus 30 exceed 100.
  if (G.rng.percent() < 4) {
    if (!p || p.riding || G.world.list.some(o => o.kind === 0x10 && !o.gone)) return;
    G.world.add(new Robot(4, enemy.pos, { popIn: true }));
    se(0x28);
  } else if (G.rng.percent() < total + 30) burst(enemy.pos);
}

// ---------- the rescued soldiers a truck leaves (the "coin" of the code) ----------
export class Pow extends Obj {
  constructor(origin, angle, delay) {                         // fcn.089ac338
    super();
    Object.assign(this, { kind: 0xf, camp: 2, counted: false, targetable: 10, radius: 0.3, state: 0, delay, timer: 0, noHit: 45, dying: 0,
                          spin: 0, angle, origin: origin.clone(), rest: new THREE.Vector3(), settled: false, fig: null, tag: null, cell: -1 });
    this.pos.copy(origin); this.prev.copy(origin);
  }
  centre() { return tmpC.copy(this.pos).setY(this.pos.y + 0.3); }
  shapeOf() { return sphere(this.centre(), this.radius); }
  hitTest(s) { return this.state === 1 && this.noHit < 1 && this.dying < 1 && overlap(s, this.shapeOf()); }   // fcn.089ad940: 45 frames safe
  takeHit(d) {                                                // 089ad940: +0x90 protects against chain blasts as well
    if (this.noHit > 0 || this.gone) return false;
    this.hp -= d.damage;
    if (this.hp <= 0) this.dying = 5;
    return true;
  }
  leave() { this.dead = true; se(0x2d); }                     // 089ad188: the pick-up effect and sound
  glide() {                                                   // 089ad1c8: 0.05 a frame toward the resting point, zig-zagging
    if (this.settled) return;
    const dx = this.rest.x - this.pos.x, dz = this.rest.z - this.pos.z;
    if (dx * dx + dz * dz < 0.0025) { this.pos.copy(this.rest); this.settled = true; return; }   // 0x89b1c38
    const a = Math.atan2(dz, dx) + (burstRng.unit() * 2 - 1) * 30 * DEG, vx = Math.cos(a) * 0.05, vz = Math.sin(a) * 0.05;   // 0x89b1c30
    const nx = this.pos.x + vx, nz = this.pos.z + vz, g = G.terrain.ground(nx, nz);
    if (bad(g)) { this.settled = true; return; }              // the edge of the field: it stays where it is
    let px = nx + vx * 3, pz = nz + vz * 3;                   // the probe two steps further (one, when that point has no ground)
    if (!G.terrain.ground(px, pz)) { px = nx + vx; pz = nz + vz; }
    for (const o of G.world.list) {                           // an enemy in the way: it stays where it is
      if (o.camp !== 1 || o.gone || o.targetable <= 0) continue;
      const ex = px - o.pos.x, ez = pz - o.pos.z;
      if (ex * ex + ez * ez < o.radius * o.radius) { this.settled = true; return; }
    }
    this.pos.set(nx, g.y, nz);
  }
  step() {                                                    // fcn.089ac968
    if (this.delay > 0) { this.delay--; return; }             // queued: one every third frame
    if (this.state === 0) {                                   // 089acd18: where it will come to rest
      const d = 1.25 + burstRng.unit() * 1.25;                // 0x89b1c18: 2.5 · (1/2 + rand · 1/2)
      this.rest.copy(this.origin).add(tmpB.set(Math.cos(this.angle) * d, 0, Math.sin(this.angle) * d));
      se(0x2c);
      this.state = 1;
      this.fig = illustrated ? survivor() : billboard(POW_CELLS[0], matPow);
      this.tag = billboard(helpSheet, matHelp);
      scene.add(this.fig, this.tag);
    } else {
      this.glide();
      if (this.dying > 0) { if (--this.dying < 1) this.leave(); }
      else if (this.timer === 900) this.leave();              // 30 s
    }
    if (this.noHit > 0) this.noHit--;
    if (--this.spin < -60) this.spin = 0;                     // a 61-frame cycle (0x89b1c48, 0x89b6d50)
    this.timer++;
    if (!this.fig) return;
    const s = this.spin > -5 ? 0.5 - this.spin * 0.1 : 1;     // fcn.089aca18: back from half size over the five frames after the wrap
    this.fig.position.copy(this.pos); this.fig.scale.setScalar(s);
    if (illustrated) this.fig.wave(this.timer);
    else { this.fig.position.y += .25 * s; face(this.fig); }
    this.tag.position.copy(this.pos); this.tag.position.y += illustrated ? .99 : .5; this.tag.scale.setScalar(s); face(this.tag);
    let nearer = 0;                                             // mine: the HELP! bubble only over the three nearest still waiting
    const d2 = this.pos.distanceToSquared(G.player.pos);
    for (const o of G.world.list) {
      if (o !== this && o instanceof Pow && o.state === 1 && !o.dead && !o.gone && o.pos.distanceToSquared(G.player.pos) < d2) nearer++;
    }
    this.tag.visible = nearer < 3;
    const c = Math.floor(this.timer / 5) % 4;                 // the four cells of the cheering row: my timing
    if (!illustrated && c !== this.cell) { this.cell = c; this.fig.geometry = POW_CELLS[c]; }
  }
  dispose() { if (this.fig) { scene.remove(this.fig); scene.remove(this.tag); } }
}
export function burst(origin) {                               // fcn.089adac8: six of them, one every third frame
  // The original shuffles sprite variants with a local copy, not the live trajectory RNG.
  for (let i = 0; i < 6; i++) {
    const angle = (-45 + 15 * i + 3.75 + burstRng.unit() * 7.5) * DEG;   // −45° + 15°·i + 3.75° + rand · 7.5°
    G.world.add(new Pow(origin, angle, i * 3));
  }
}

// ---------- the robot ----------
const ROBOT_SCALE = 0.6, Z0 = new THREE.Vector3(0, 0, 1);
const robotModel = k => model('data/wars/robot', 'robot_0' + k);
export const robotGltf = k => gltfs['data/wars/robot/robot_0' + k];
function robotRadius(k) {                                     // +0x44 = 0.4 · sqrt(m4² + m6²) of the model's bounds
  const b = robotModel(k).bounds;
  return 0.4 * Math.hypot((b[1][0] - b[0][0]) / 2, (b[1][2] - b[0][2]) / 2);
}
export class Robot extends Obj {
  constructor(kindId, pos, { popIn = false } = {}) {          // fcn.089a5420 / 089a5878
    super();
    Object.assign(this, { kind: 0x10, camp: 2, counted: false, targetable: 0, robotKind: kindId, timer: 0, popIn, grow: popIn ? 0 : 1, size: 1,
                          grounded: popIn ? 1 : 0, up: new THREE.Vector3(0, 1, 0), carrier: null, rider: null, actor: null, marker: null });
    this.radius = robotRadius(kindId);
    this.pos.copy(pos); this.prev.copy(pos);
    this.actor = new Actor(robotGltf(kindId));
    this.actor.play('robot_0' + kindId + '_wait', 0);
    this.actor.obj.matrixAutoUpdate = false; scene.add(this.actor.obj);
    if (illustrated) dressRobot(this.actor, kindId, robotModel(kindId).bounds);
    this.marker = billboard(rideSheet, matIn); scene.add(this.marker);
    this.sync();
  }
  carry(p) { this.pos.copy(p); this.sync(); }                 // mode 1: carried under the helicopter
  release() { this.carrier = null; this.vel.set(0, 0, 0); se(0xc); }   // mode 0: +0x6c = 0, it falls
  hitTest() { return false; }                                 // whether the game lets shots hit a robot was not traced (vtable[11] = 089a6348 is not decompiled)
  step() {                                                    // slot 4 = fcn.089a59e8, only while it still owns its model
    this.justLanded = false;
    if (this.rider || this.carrier) return;
    if (!this.popIn && !this.grounded) {
      this.vel.y -= 0.0217778;                                // 0x89b1218 (game +Y)
      this.pos.add(this.vel);
      const g = G.terrain.ground(this.pos.x, this.pos.z);
      if (g) {
        this.size = clamp(1 - Math.abs(g.y - this.pos.y) / 4.5, 0, 1);   // out of sight 4.5 up, full size at the ground
        this.up.set(g.nx, g.ny, g.nz).normalize();           // tilted to the slope below it
      }
      if (g && this.pos.y <= g.y) {                           // 089a59e8: snap to the terrain on touchdown
        this.vel.set(0, 0, 0); this.grounded = 1; this.size = 1; this.pos.y = g.y;
        this.justLanded = !bad(g);
        G.fx.scorch(this.pos, 2, 1.8); se(0xd);               // func_0x089782a0(1.8, ·, 2), sound 0xd
      }
    }
    if (++this.timer >= 900) { this.dead = true; return; }    // 0x89b10c0: 30 s
    this.sync();
  }
  sync() {                                                    // slot 5 = fcn.089a5d88
    const a = this.actor;
    if (this.popIn && this.grow < 1) this.grow = Math.min(1, this.grow + 0.06);   // scale-in, 0.06 a frame
    a.update();
    const s = ROBOT_SCALE * this.grow * this.size;
    a.obj.visible = s > 0.01 && !(this.timer >= 750 && (G.frame & 1));   // blinks during its last five seconds
    tmpB.crossVectors(this.up, Z0); if (tmpB.lengthSq() < 1e-6) tmpB.set(1, 0, 0); tmpB.normalize();   // x = up × z, z = x × up
    tmpC.crossVectors(tmpB, this.up);
    a.obj.matrix.makeBasis(tmpB, this.up, tmpC).scale(tmpA.setScalar(s)).setPosition(this.pos);
    a.obj.matrixWorldNeedsUpdate = true;
    const b = robotModel(this.robotKind).bounds;
    this.marker.visible = !!this.grounded && !this.rider && !this.carrier;
    this.marker.position.copy(this.pos).addScaledVector(this.up, b[1][1] * ROBOT_SCALE + 0.3 + 0.5 * tri((this.timer % 30) / 15));   // bobbing, (timer % 30) / 15
    face(this.marker);
  }
  dispose() { scene.remove(this.actor.obj); scene.remove(this.marker); }
}
export function mountRobot(p, robot) {                        // fcn.0899dbd0, reached from the body-collision loop of fcn.08998ff8
  if (!p.ride(robot.robotKind)) return;
  robot.rider = p; robot.dead = true;                         // the player owns the model from here on; the object is let go (inferred from the slot-13 call it gets)
}

// ---------- the transport helicopter ----------
const SIDES = [[1, -1, 0], [-1, -1, 0], [0, -1, 0]];          // the entry table 0x89b6cc0, in the page's frame: one below, ±1 beside
// Test the empty transport against the follow camera, not the optional orbit viewer.
function leftView(pos) {                                      // 089a7238 / 0885d10c: sphere of radius 2
  const forward = tmpB.subVectors(cam.look, cam.pos).normalize();
  const offset = tmpC.subVectors(pos, cam.pos);
  const z = offset.dot(forward), slope = Math.tan(cam.fov * DEG / 2);
  return Math.abs(offset.x) > z*slope + 2*Math.hypot(1,slope) ||
    Math.abs(offset.y*forward.z - offset.z*forward.y) > z*slope/camera.aspect + 2*Math.hypot(1,slope/camera.aspect) ||
    z < camera.near - 2 || z > camera.far + 2;
}
export class Heli extends Obj {
  constructor(topRank) {                                      // fcn.089a6708 / 089a6988; the request flag of 089a7420 picks the pair
    super();
    Object.assign(this, { kind: 0x11, camp: 2, counted: false, targetable: 0, hp: 100, timer: 0, slots: [null, null], actor: null });
    const t = cam.look;                                       // 0896c9e8: camera +0x60, not the moving player's target
    this.pos.set(t.x - row('player', '輸送ヘリの出現Ｘオフセット')[0], t.y - row('player', '輸送ヘリの出現Ｙオフセット')[0], t.z);
    this.actor = new Actor(gltfs['data/wars/pc_item/c130/c130']);
    if (illustrated) dressPlane(this.actor, model('data/wars/pc_item/c130', 'c130').bounds);
    this.actor.play('c130', 0);
    this.actor.obj.position.copy(this.pos);
    this.actor.obj.rotation.y = -Math.PI / 2;                  // original local +Z = game +X = web -X
    scene.add(this.actor.obj);
    const kinds = topRank ? [3, 2] : [0, 1];                  // table 0x89b1298 = {0, 1, 3, 2}
    for (let i = 0; i < 2; i++) {
      const r = this.slots[i] = G.world.add(new Robot(kinds[i], this.pos));
      r.carrier = this;
      r.actor.obj.visible = false;                            // first carry() places it under the wing
    }
    se(0xe);                                                  // transport arrival (089a7398)
  }
  step() {                                                    // slot 4 = fcn.089a6aa0
    this.pos.x -= HELI_SPEED;                                // move first, then test both slots (089a6aa0)
    for (let i = 0; i < 2; i++) {
      const r = this.slots[i];
      if (!r) continue;
      const k = this.slots[1] ? i : 2;                       // sole remaining cargo uses centre and mean time
      const side = SIDES[k];
      r.carry(tmpA.set(this.pos.x + side[0], this.pos.y + side[1], this.pos.z + side[2]));
      const { x, z } = r.pos;
      if (this.timer < DROP_AT[k]) {
        if (i === 1 && !bad(G.terrain.ground(x, z)) && bad(G.terrain.ground(x - 2 * HELI_SPEED, z))) this.letGo(i);
      } else if (i !== 0 || !bad(G.terrain.ground(x + HELI_SPEED, z))) this.letGo(i);
    }
    if (++this.timer >= 1800 || (!this.slots[0] && !this.slots[1] && leftView(this.pos))) this.dead = true;
    this.actor.update();
    this.actor.obj.position.copy(this.pos);
  }
  letGo(i) { this.slots[i].release(); this.slots[i] = null; }
  dispose() {                                                 // 089a6870: cancel carried cargo, not a normal release
    for (const r of this.slots) if (r) { r.carrier = null; r.dead = true; r.actor.obj.visible = false; }
    scene.remove(this.actor.obj); stopSe(0xe);
  }
}
// fcn.0896c930: the end of the play-state update
export function summonHeli(p, topRank) {
  if (p.rideTimer > 0 || p.powGauge < heliThreshold) return false;
  G.world.add(new Heli(topRank));
  p.powGauge = Math.max(p.powGauge - heliThreshold, 0);
  p.flags.heli = true;                                        // scene+0x9d: the HUD flash
  p.heliSummoned = true;                                      // GW+0x344: ammo no longer drops at 3 / 4
  heliThreshold = Math.min(heliThreshold + 10, 50);           // 0x89ae4c0 = 50
  return true;
}
export const heliNeed = () => heliThreshold;

// the two things the player's body-collision loop (fcn.08998ff8) does with these objects
export function touchBodies(p) {
  for (const o of G.world.list) {
    if (o.gone) continue;
    if (o instanceof Robot) {
      if (!o.rider && !o.carrier && o.grounded && within(p.pos, o.pos, p.radius + o.radius)) { mountRobot(p, o); break; }   // grounded: mine
    } else if (o instanceof Pow && o.state === 1) {
      if (within(p.pos, o.pos, p.radius + o.radius)) { o.dead = true; se(0x2d); p.powGauge++; p.flags.pow = true; }   // fcn.0899de28: the gauge (GW+0x2f8), flash GW+0x341
    }
  }
}
