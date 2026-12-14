// 立體模型大作戰 (wars) -- boot, stage loading, scene FSM (title / intro / play / over / result), rank-up by score, HUD, hi-score & test API.
import * as THREE from 'three';
import { FPS, DT, G, $, url, clamp, row, model, Rng, Terrain, BIT, pad, readPad, onKey, V, illustrated, fieldNames } from './common.js';
import { buildDiorama } from './diorama.js';
import { createShowcase } from './showcase.js';
import { initRender, renderer, scene, camera, lightHere, tidy, texLoader, loadGLB, cam, controls, setCamera, cameraTick, sound, se, stopSe } from './render.js';
import { Fx } from './effects.js';
import { initBullets, World, loadObjects, tracers } from './objects.js';
import { initEnemies, loadEnemies, enemyTier, Spawner } from './enemies.js';
import { initItems, resetItems, loadItems, Item, Robot, Pow, Heli, dropItems, summonHeli, heliNeed } from './items.js';
import { P, initPlayerTable, loadPlayer, Soldier } from './player.js';
import { initHud, drawHud, fitHud, RETICLE } from './hud.js';

const STORE_KEY = 'rea.wars.save.v1';
const BAKE = { half: 56.461, y: -7.0155, k: 0.004879 };      // measured on the exported BG model, in game units
const GRADE_TAG = ['S (0)', 'A (1)', 'B (2)', 'C (3)', 'D (4)', 'E (5)'];

let RANKS = [], GRADES = [], ATK_SCORE = [120000, 150000];
// the rank names as the zh-TW menu chip spells them (menuchip07, nineteen rows): the page shows that archive's chips, so its texts use these too
const RANK_TW = ['二等兵', '一等兵', '上等兵', '下士', '中士', '上士', '少尉', '中尉', '上尉', '少校', '中校', '上校', '少將', '中將', '上將', '元帥', '粗魯暴漢', '傳說男子漢', '破壞神'];
let state = 'boot', stateFrame = 0, paused = false, manual = false, ready = false, busy = false;
let fieldChoice = -1, fieldIdx = 0;                          // -1 = random % 3 on start (fcn.0896b920 0x89b3388 == 0)
let curRank = 0, curTier = 0, dangerPhase = 0;
let hiAtStart = 0, hiBeat = false, hiBlink = 0, hitFlash = 0;
let fadeAlpha = 0, fadeStep = 0;
let banner = { text: '', sub: '', timer: 0, max: 1 };
let notice = { text: '', timer: 0 };
let rankBanner = null, chipNotice = null;                     // the chip-drawn notices of hud.js: { rank, lines, timer, max } / { line, timer }
let thank = 0, rescueFlash = 0, shown = 0;   // 08992c18: separate timers for a full gauge and a pickup
let resNewIdx = -1, resAward = false, resChoice = -1, resExit = 0;
let spawner = null, debugOn = false, freeCam = false;

const fieldGroup = new THREE.Group();
scene.add(fieldGroup);
const fieldCache = [null, null, null];
let fieldRequest = 0, showcase = null;
const V0 = V(), PROJ = V();

// ---------- save / hi-score (localStorage is mine; top-5 strictly-greater insert follows fcn.089aa0e8) ----------
function loadSave() {
  const empty = { normal: [], hard: [], award: false, lastHard: false };
  try {
    const raw = JSON.parse(localStorage.getItem(STORE_KEY) || 'null');
    if (!raw || typeof raw !== 'object') return empty;
    return { normal: Array.isArray(raw.normal) ? raw.normal.slice(0, 5) : [], hard: Array.isArray(raw.hard) ? raw.hard.slice(0, 5) : [],
             award: !!raw.award, lastHard: !!raw.lastHard };
  } catch { return empty; }
}
const save = loadSave();
function writeSave() { try { localStorage.setItem(STORE_KEY, JSON.stringify(save)); } catch {} }
const board = hard => hard ? save.hard : save.normal;
const topScore = hard => { const b = board(hard); return b.length ? b[0].score : 0; };
function insertScore(score, rank, grade, hard) {
  const b = board(hard);
  let idx = -1;
  for (let i = 0; i < 5; i++) { if (i >= b.length || score > b[i].score) { idx = i; break; } }
  if (idx >= 0) { b.splice(idx, 0, { score, rank, grade }); if (b.length > 5) b.length = 5; }
  return idx;
}

// ---------- tables: rank by score (fcn.0899ef58) and grade by score + difficulty (fcn.0899f0e8) ----------
function initTables() {
  RANKS = G.data.tables.rank.slice(1).map((r, i) => ({ name: RANK_TW[i] ?? r[0], score: r[1][0], unlock: r[1][1], pcid: r[1][2], power: r[1][3] }));
  GRADES = G.data.tables.grade.slice(1).map(r => ({ id: Number(r[0]), normal: r[1][0], hard: r[1][1] }));
  ATK_SCORE = [row('game', '敵の攻撃力が増すスコアその１')[0], row('game', '敵の攻撃力が増すスコアその２')[0]];
}
function rankOf(score) {
  for (let i = 1; i < RANKS.length; i++) if (score < RANKS[i].score) return i - 1;
  return RANKS.length - 1;
}
function gradeOf(score, hard) {
  for (let i = 1; i < GRADES.length; i++) if (score < (hard ? GRADES[i].hard : GRADES[i].normal)) return GRADES[i - 1].id;
  return GRADES[GRADES.length - 1].id;
}
const fmtTime = sec => {
  const s = Math.max(0, Math.floor(sec)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  const pad2 = n => String(n).padStart(2, '0');
  return h > 0 ? `${h}:${pad2(m)}:${pad2(r)}` : `${pad2(m)}:${pad2(r)}`;
};

// ---------- diorama stage (BG + floor_bake ring + field_0N_00) ----------
async function buildField(n) {
  n = clamp(n | 0, 0, G.data.fields.length - 1);
  const request = ++fieldRequest, terrain = new Terrain(G.data.fields[n]);
  if (illustrated && !fieldCache[n]) fieldCache[n] = [buildDiorama(n, terrain)];
  if (!fieldCache[n]) {
    const archive = '030_field' + String(n).padStart(2, '0') + '.xb';
    const bg = model('data/wars/BG', 'BG', archive), diorama = model('data/wars/field', 'field_0' + n + '_00', archive);
    const [table, land, bake] = await Promise.all([
      loadGLB(bg.file), loadGLB(diorama.file),
      texLoader.loadAsync(url(bg.file.replace('web/data/models/', 'assets_png/').replace(/BG\.psp\.glb$/, 'floor_bake.png'))),
    ]);
    const copies = [];
    table.scene.traverse(o => {
      if (!o.isMesh) return;
      if (o.name.includes('#')) copies.push(o);
      else [].concat(o.material).forEach(m => { m.transparent = false; m.depthWrite = true; });
    });
    copies.forEach(o => o.removeFromParent());
    bake.colorSpace = THREE.NoColorSpace;
    const plane = new THREE.PlaneGeometry(2 * BAKE.half, 2 * BAKE.half), pos = plane.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const X = pos.getX(i), Z = -pos.getY(i);
      plane.attributes.uv.setXY(i, 0.5 + BAKE.k * (X + Z), 0.5 + BAKE.k * (Z - X));
    }
    const ring = new THREE.Mesh(plane, lightHere(new THREE.MeshBasicMaterial({ map: bake, transparent: true, opacity: 165 / 255, depthWrite: false })));
    ring.rotation.x = -Math.PI / 2; ring.position.y = BAKE.y + 0.002;
    tidy(table.scene); tidy(land.scene);
    fieldCache[n] = [table.scene, ring, land.scene];
  }
  if (request !== fieldRequest) return;
  fieldIdx = n;
  G.terrain = terrain;
  fieldGroup.clear();
  fieldGroup.add(...fieldCache[n]);
  if (state === 'title') cam.reset(V0.set(0, G.terrain.height(0, 0), 0));
}

// ---------- helpers ----------
let failed = false;
const status = (t, err = false) => { if (failed && !err) return; if (err) failed = true; const el = $('#status'); if (el) el.textContent = t; };
const wakeAudio = () => sound.wake();
function setState(next) { state = next; stateFrame = 0; syncPanels(); }
function showBanner(text, sub = '', frames = 90) { banner = { text, sub, timer: frames, max: frames }; }
function showNotice(text, frames = 150, airdrop = false) { notice = { text, timer: frames, airdrop }; }
function clearWorld() {
  for (const o of G.world.list) if (o !== G.player) o.dead = true;
  G.world.sweep();
  G.fx.clear();
  stopSe(0x0e);
}
function resetRunStats() {
  Object.assign(G.stats, { score: 0, kills: 0, time: 0, coins: 0 });
  curRank = 0; curTier = 0; dangerPhase = 0;
  hiAtStart = topScore(G.hard); hiBeat = false; hiBlink = 0; hitFlash = 0;
  banner.timer = 0; notice.timer = 0; rankBanner = null; chipNotice = null; thank = rescueFlash = 0; shown = 0;
}

// ---------- unlock & rank-up (fcn.0896bfe0 / fcn.0896c880 / fcn.0899efe0) ----------
function applyUnlocks(prevRank, nextRank) {
  const p = G.player, unlocked = [];
  p.infinite = false;                                        // fcn.0896c880 clears infinite, then re-applies every u unlocked in (prevRank, nextRank]
  for (let u = 0; u < 8; u++) {
    const idx = RANKS.findIndex(r => r.unlock === u);
    if (idx >= 0 && idx <= nextRank && idx > prevRank) { p.unlock(u); unlocked.push(u); }
  }
  return unlocked;
}
function checkRankUp() {
  const nextRank = rankOf(G.stats.score);
  if (nextRank === curRank) return;
  const prevRank = curRank, p = G.player;
  curRank = nextRank;
  const prevRow = RANKS[prevRank], rowNow = RANKS[curRank];
  p.power = rowNow.power;
  p.setLook(rowNow.pcid);
  // the rows of menuchip08 to show: 0..6 the weapon levels, unlimited ammo is row 9, 攻擊力UP!! row 8, the two life-ups rows 10 / 11
  // (which event gets which row is by order and meaning; the HUD function that picks them was not read)
  const lines = applyUnlocks(prevRank, curRank).map(u => (u === 7 ? 9 : u));
  if (rowNow.power > prevRow.power) lines.push(8);
  let gotNoMiss = false, gotPerfect = false;
  for (let i = prevRank + 1; i <= curRank; i++) {
    if (i === RANKS.length - 1) {
      if (p.perfect) { G.world.add(new Item(4, p.pos)); gotPerfect = true; }
      else if (p.clean) { G.world.add(new Item(3, p.pos)); gotNoMiss = true; }
    } else if (p.clean) {
      G.world.add(new Item(3, p.pos)); gotNoMiss = true;
    }
    p.clean = true;
  }
  if (gotPerfect) lines.push(11);
  else if (gotNoMiss) lines.push(10);
  if (rowNow.power > 0) spawner.enableSpecialFlyer();        // fcn.08977300: special flyer starts once bullet level > 0
  se(0x41);
  rankBanner = { rank: curRank, lines, timer: 150, max: 150 };
}

// ---------- scene actions ----------
async function startRun(forceField = null) {
  if (!ready || busy) return;
  wakeAudio();
  busy = true;
  try {
    save.lastHard = !!G.hard; writeSave();
    const pick = forceField != null ? forceField : (fieldChoice < 0 ? G.rng.int(G.data.fields.length) : fieldChoice);
    if (pick !== fieldIdx || !fieldCache[pick]) await buildField(pick);
    paused = false;
    resetRunStats();
    setState('intro');
    syncControls();
  } finally { busy = false; }
}
function chooseResult(choice) {
  if (state !== 'result' || resChoice >= 0) return;
  wakeAudio();
  resChoice = choice; resExit = 30;
  fadeStep = 1 / 30;
}
function toTitle() {
  if (!ready) return;
  stopSe(70); stopSe(72); stopSe(0x0e);
  clearWorld();
  G.player.active = false; G.player.actor.obj.visible = false; G.player.shadow.visible = false;
  paused = false; fadeAlpha = 0; fadeStep = 0; banner.timer = 0; notice.timer = 0; dangerPhase = 0; hitFlash = 0;
  rankBanner = null; chipNotice = null; thank = rescueFlash = 0;
  cam.reset(V0.set(0, G.terrain.height(0, 0), 0));
  setState('title');
  syncControls();
}

// ---------- scene FSM tick (30 Hz) ----------
function step() {
  if (!ready) return;
  if (!pad.manual) readPad();
  G.frame++;
  if (fadeStep !== 0) {
    fadeAlpha = clamp(fadeAlpha + fadeStep, 0, 1);
    if ((fadeStep < 0 && fadeAlpha <= 0) || (fadeStep > 0 && fadeAlpha >= 1)) fadeStep = 0;
  }
  if (banner.timer > 0) banner.timer--;
  if (notice.timer > 0) notice.timer--;
  if (rankBanner && --rankBanner.timer <= 0) rankBanner = null;
  if (chipNotice && --chipNotice.timer <= 0) chipNotice = null;
  if (thank > 0) thank--;
  if (rescueFlash > 0) rescueFlash--;
  if (hiBlink > 0) hiBlink--;
  if (hitFlash > 0) hitFlash--;

  const prev = state;
  if (state === 'title') stepTitle();
  else if (state === 'intro') stepIntro();
  else if (state === 'play') stepPlay();
  else if (state === 'over') stepOver();
  else if (state === 'result') stepResult();
  if (state === prev) stateFrame++;
  if (shown < G.stats.score) shown = Math.min(G.stats.score, shown + Math.max(1, Math.ceil((G.stats.score - shown) / 8)));   // the displayed score counts up (mine)
  if (pad.manual) pad.last = pad.now;
}

function stepTitle() {
  if (pad.hit(BIT.start) || pad.hit(BIT.cir)) startRun();
}

function stepIntro() {                                       // fcn.0896bd08
  const p = G.player;
  if (stateFrame === 0) {
    stopSe(72);
    clearWorld();
    initPlayerTable();
    resetItems();
    p.reset(); p.active = false;
    applyUnlocks(-1, 0);                                     // fcn.0896c880(scene, -1): grenade Lv1
    spawner.init(G.data.fields[fieldIdx]);                   // initial placement: spawn group 0
    cam.reset(V0.set(0, G.terrain.height(0, 0), 0));
    fadeAlpha = 1; fadeStep = -1 / 30;
    se(70, 0.55); se(0x11, 0.7);                             // bgm06 loop + siren start
  }
  if (stateFrame === 30) {
    p.active = true;
    se(0x13);
    showNotice(G.hard ? 'HARD MODE' : 'NORMAL MODE', 75);     // (mine) a line at the top; the PSP shows no banner here
  }
  p.tick();
  G.world.step(); G.world.sweep();
  G.fx.step(); cam.update();
  if (stateFrame >= 45) setState('play');
}

function stepPlay() {                                        // fcn.0896bfe0
  const p = G.player;
  if (p.life <= 0) { setState('over'); return; }
  checkRankUp();
  const nextTier = enemyTier(G.stats.kills);
  if (nextTier !== curTier) { curTier = nextTier; chipNotice = { line: 8, timer: 150 }; se(0x26, 0.5); }   // menuchip11 row 8: 敵軍增援部隊更強悍了！
  if (!hiBeat && hiAtStart > 0 && G.stats.score > hiAtStart) { hiBeat = true; hiBlink = 60; }

  p.tick();
  G.world.step(); G.world.sweep();
  if (p.flags.pow) { p.flags.pow = false; rescueFlash = 15; } // web: flash on pickup rather than after the icon flight
  const dir = spawner.step();
  if (dir !== 8) chipNotice = { line: dir, timer: 150 };        // menuchip11 rows 0..7: the arrow and 出現敵軍增援部隊, the same order as DIR_CN
  const goal = heliNeed();
  if (summonHeli(p, curRank >= RANKS.length - 1)) {
    if (!thank) thank = 90;                                  // scene+0x9d → HUD+0x524
    showNotice(`救援 ${goal} 人达成 · 机甲空投中`, 90, true);
  } else if (p.riding || p.gone) {
    if (notice.airdrop) notice.timer = 0;
  } else if (G.world.list.some(o => o instanceof Robot && !o.popIn && o.justLanded)) {
    showNotice('机甲已落地 · 靠近搭乘', 90, true);
  }
  G.fx.step(); cam.update();

  // fcn.0896cbd0: one-shot 0x25 alert each time the danger blink crosses 0.5 upward (period 15 frames at 0 -> 60 at danger)
  if (!p.riding && p.life > 0 && p.life <= P.danger) {
    const period = 15 + 45 * (p.life / Math.max(1, P.danger)), old = dangerPhase;
    dangerPhase = (dangerPhase + 1 / period) % 1;
    if (old < 0.5 && dangerPhase >= 0.5) se(0x25, 0.45);
  } else dangerPhase = 0;

  G.stats.time += DT;
}

function stepOver() {                                        // fcn.0896c440
  if (stateFrame === 0) { cam.narrow(); stopSe(70); stopSe(0x0e); dangerPhase = 0; }
  if (stateFrame === 60) { se(0x42); showBanner('GAME OVER', '', 105); }
  if (stateFrame === 90) fadeStep = 1 / 60;
  G.player.tick();
  G.world.step(); G.world.sweep();
  G.fx.step(); cam.update();
  if (stateFrame >= 165) setState('result');
}

function stepResult() {                                      // fcn.0896c568 + RES FSM 0 -> 5 -> 6 -> 7 -> 8 -> 9 -> 10
  if (stateFrame === 0) {
    clearWorld();
    G.player.active = false; G.player.actor.obj.visible = false; G.player.shadow.visible = false;
    stopSe(70); stopSe(0x0e); se(72, 0.55);                  // bgm_result_g loop
    const grade = gradeOf(G.stats.score, G.hard);
    resNewIdx = insertScore(G.stats.score, curRank, grade, G.hard);
    resAward = !save.award && curRank >= RANKS.length - 4;   // fcn.089aa4d8: rank >= rankCount - 4 (15 = 元帥), once per save
    if (resAward) save.award = true;
    writeSave();
    resChoice = -1; resExit = 0;
    fadeAlpha = 1; fadeStep = -1 / 15;
    fillResult(grade);
  }
  if (stateFrame === 15 && resNewIdx >= 0) se(0x44);
  if (stateFrame === 45 && resAward) se(0x45);
  if (resChoice < 0 && stateFrame >= 15) {
    if (pad.hit(BIT.cir) || pad.hit(BIT.start)) chooseResult(1);
    else if (pad.hit(BIT.cross)) chooseResult(0);
  } else if (resChoice >= 0 && --resExit <= 0) {
    stopSe(72);
    if (resChoice === 1) { resetRunStats(); setState('intro'); }
    else { fadeAlpha = 0; fadeStep = 0; toTitle(); }
  }
}

// ---------- HUD & panels ----------
const el = {};
let targetNodes = [], barNodes = [];
const hpSeen = new WeakMap();                                 // enemy -> { hp, at }: the life last seen and the frame it last dropped
function cacheDom() {
  for (const id of ['boot', 'boothint', 'hud', 'hudc', 'extra', 'ebars', 'title-panel', 'result-panel', 'targets', 'banner', 'banner-title', 'banner-sub',
                    'notice', 'air-guide', 'fade', 'hitfx', 'debug', 'notes', 'field', 'diff', 'start', 'pause', 'cam', 'mute', 'note',
                    'title-best', 'title-award',
                    'res-mode', 'res-score', 'res-rank', 'res-grade', 'res-kills', 'res-time', 'res-coins', 'res-award', 'res-board']) {
    el[id] = $('#' + id);
  }
  el.targets.innerHTML = '';
  targetNodes = Array.from({ length: 12 }, () => {
    const d = document.createElement('div'); d.className = 'tgt'; d.style.backgroundImage = 'url("' + RETICLE + '")'; el.targets.appendChild(d); return d;
  });
  el.ebars.innerHTML = '';
  barNodes = Array.from({ length: 16 }, () => {
    const d = document.createElement('div'); d.className = 'ebar'; d.appendChild(document.createElement('i')); el.ebars.appendChild(d); return d;
  });
}

function syncPanels() {
  const inPlay = state === 'intro' || state === 'play' || state === 'over';
  el.hud.classList.toggle('on', inPlay);
  fitHud();
  el['title-panel'].classList.toggle('on', state === 'title');
  el['result-panel'].classList.toggle('on', state === 'result');
  if (!inPlay) for (const d of targetNodes.concat(barNodes)) d.style.display = 'none';
  if (state === 'title') fillTitle();
}

function syncControls() {
  if (el.field) el.field.value = String(fieldChoice);
  if (el.diff) el.diff.value = G.hard ? '1' : '0';
  if (el.pause) el.pause.textContent = paused ? '继续（P）' : '暂停（P）';
  if (el.mute) el.mute.textContent = sound.on ? '声音：开（M）' : '声音：关（M）';
  document.querySelectorAll('[data-diff]').forEach(b => b.classList.toggle('on', (b.dataset.diff === '1') === !!G.hard));
  document.querySelectorAll('[data-field]').forEach(b => b.classList.toggle('on', Number(b.dataset.field) === fieldChoice));
}

function fillTitle() {
  const fmt = (hard, label) => {
    const b = board(hard)[0];
    if (!b) return `<div><b>${label}</b><span>暂无记录</span></div>`;
    const r = RANKS[b.rank] ? RANKS[b.rank].name : '';
    return `<div><b>${label}</b><span>${b.score.toLocaleString()} · ${r} · ${GRADE_TAG[b.grade] || b.grade}</span></div>`;
  };
  el['title-best'].innerHTML = fmt(false, '普通最高') + fmt(true, '困难最高');
  el['title-award'].style.display = save.award ? 'block' : 'none';
  syncControls();
}

function fillResult(grade) {
  el['res-mode'].textContent = (G.hard ? 'HARD 困难' : 'NORMAL 普通') + ' · ' + (illustrated ? fieldNames[fieldIdx] : `场地 ${fieldIdx}`);
  el['res-score'].textContent = G.stats.score.toLocaleString();
  el['res-rank'].textContent = RANKS[curRank] ? RANKS[curRank].name : '';
  el['res-grade'].textContent = GRADE_TAG[grade] || String(grade);
  el['res-kills'].textContent = String(G.stats.kills);
  el['res-time'].textContent = fmtTime(G.stats.time);
  el['res-coins'].textContent = String(G.stats.coins);
  el['res-award'].style.display = resAward ? 'block' : 'none';
  const rows = board(G.hard);
  el['res-board'].innerHTML = Array.from({ length: 5 }, (_, i) => {
    const e = rows[i], cls = i === resNewIdx ? ' class="new"' : '';
    if (!e) return `<tr${cls}><td>#${i + 1}</td><td>—</td><td>—</td><td>—</td></tr>`;
    const r = RANKS[e.rank] ? RANKS[e.rank].name : '';
    return `<tr${cls}><td>#${i + 1}</td><td>${e.score.toLocaleString()}</td><td>${r}</td><td>${GRADE_TAG[e.grade] || e.grade}</td></tr>`;
  }).join('');
}

// Web aid: point to the nearest landed air drop only when none is in view.
// Project the mounting position, not the bouncing marker, to keep the arrow steady.
function syncAirGuide() {
  const guide = el['air-guide'], p = G.player;
  guide.hidden = true;
  if (state !== 'play' || !p || p.gone || p.riding || freeCam) return;
  let nearest = Infinity, dx = 0, dy = 0;
  for (const r of G.world.list) {
    if (!(r instanceof Robot) || r.popIn || r.dead || r.rider || !r.grounded) continue;
    const g = G.terrain.ground(r.pos.x,r.pos.z);
    if (!g || g.attr === 0 || g.attr === 23) continue;
    PROJ.copy(r.pos); PROJ.y += .5;
    PROJ.applyMatrix4(camera.matrixWorldInverse);
    const x = PROJ.x, y = -PROJ.y;
    PROJ.applyMatrix4(camera.projectionMatrix);
    if (Math.abs(PROJ.x) < .96 && Math.abs(PROJ.y) < .94 && Math.abs(PROJ.z) <= 1) return;
    const d = r.pos.distanceToSquared(p.pos);
    if (d < nearest) { nearest = d; dx = x; dy = y; }
  }
  if (!Number.isFinite(nearest) || (!dx && !dy)) return;
  const w = innerWidth / 2, h = innerHeight / 2;
  const safeY = Math.max(32, h - Math.min(155, h*.46));
  const k = Math.min((w-55) / Math.abs(dx), safeY / Math.abs(dy));
  guide.style.transform = `translate(${w+dx*k}px,${h+dy*k}px) translate(-50%,-50%)`;
  guide.style.setProperty('--direction', `${Math.atan2(dy,dx)}rad`);
  guide.hidden = false;
}

function syncHud() {
  syncAirGuide();
  el.fade.style.opacity = fadeAlpha > 0.002 ? fadeAlpha.toFixed(3) : '0';
  el.hitfx.style.opacity = hitFlash > 0 ? Math.min(1, hitFlash / 16).toFixed(3) : '0';
  if (banner.timer > 0) {
    const a = Math.min(1, banner.timer / 10, (banner.max - banner.timer + 1) / 10);
    el.banner.style.opacity = a.toFixed(3);
    el.banner.style.display = 'block';
    el['banner-title'].textContent = banner.text;
    el['banner-sub'].textContent = banner.sub;
  } else el.banner.style.display = 'none';
  if (notice.timer > 0) {
    el.notice.classList.toggle('airdrop', !!notice.airdrop);
    el.notice.style.display = 'block';
    el.notice.style.opacity = Math.min(1, notice.timer / 15).toFixed(3);
    el.notice.textContent = notice.text;
  } else el.notice.style.display = 'none';

  const inPlay = state === 'intro' || state === 'play' || state === 'over';
  if (!inPlay || !G.player) return;
  const p = G.player, next = RANKS[curRank + 1];
  const scale = Math.min(innerWidth / 480, (innerHeight - 74) / 272);   // the HUD canvas's PSP-pixel size
  el.targets.style.setProperty('--ret', (32 * scale).toFixed(1) + 'px');   // the lock-on marker, the chip's own 32 pixels
  drawHud({
    p, frame: G.frame, score: shown, best: Math.max(hiAtStart, shown), rank: curRank, level: curRank + 1, need: heliNeed(), hiBlink,
    rescueFlash, thank, thankScale: Math.min(1, (90 - thank) / 7, thank / 7),
    danger: P.danger, rankBanner, chipNotice, ride: P.ride,
    pows: G.world.list.reduce((n, o) => n + (o instanceof Pow && o.state === 1 && !o.dead && !o.gone ? 1 : 0), 0),
  });
  el.extra.textContent = `击破 ${G.stats.kills} · 敌Lv.${curTier + 1} · ${fmtTime(G.stats.time)} · ` +
    (next ? `下一阶 ${next.name}（${next.score} 分）` : '最高军衔');

  // Enemy life bars: a light-blue strip over an enemy for the 90 frames after it lost life, or while the gun is on it
  // (the strip's look is the PSP's; when it shows is mine)
  let nb = 0;
  const bw = 10 * scale, bh = Math.max(4, 2.5 * scale);
  for (const o of G.world.list) {
    if (nb >= barNodes.length) break;
    if (o.camp !== 1 || o.gone || o.dead || o.hidden || !(o.maxHp > 1) || o.hp <= 0) continue;
    let seen = hpSeen.get(o);
    if (!seen) hpSeen.set(o, seen = { hp: o.hp, at: -999 });
    if (seen.hp !== o.hp) { seen.hp = o.hp; seen.at = G.frame; }   // every enemy is watched, so the first hit shows too
    if (o.hp >= o.maxHp || (G.frame - seen.at >= 90 && o !== p.mgLock)) continue;
    PROJ.set(o.pos.x, o.pos.y + o.midY * 2 + 0.1, o.pos.z).project(camera);
    if (PROJ.z > 1 || Math.abs(PROJ.x) > 1.02 || Math.abs(PROJ.y) > 1.02) continue;
    const d = barNodes[nb++];
    d.style.display = 'block'; d.style.width = bw + 'px'; d.style.height = bh + 'px';
    d.style.transform = `translate(${((PROJ.x * 0.5 + 0.5) * innerWidth - bw / 2).toFixed(1)}px,${((-PROJ.y * 0.5 + 0.5) * innerHeight - bh - 2).toFixed(1)}px)`;
    d.firstChild.style.width = (100 * o.hp / o.maxHp).toFixed(1) + '%';
  }
  for (; nb < barNodes.length; nb++) barNodes[nb].style.display = 'none';

  // Target lock reticles (up to 12 aim points from fcn.0899d248)
  const showTgt = state === 'play' && p.active && p.state !== 1;
  const n = showTgt ? p.hudCount : 0;
  const primary = p.mgLock ? p.mgLock.centre() : null;
  for (let i = 0; i < targetNodes.length; i++) {
    const d = targetNodes[i];
    if (i >= n) { d.style.display = 'none'; continue; }
    const pt = p.hudAims[i];
    PROJ.copy(pt).project(camera);
    if (PROJ.z > 1 || PROJ.x < -1.05 || PROJ.x > 1.05 || PROJ.y < -1.05 || PROJ.y > 1.05) { d.style.display = 'none'; continue; }
    d.style.display = 'block';
    d.style.transform = `translate(${((PROJ.x * 0.5 + 0.5) * innerWidth).toFixed(1)}px,${((-PROJ.y * 0.5 + 0.5) * innerHeight).toFixed(1)}px)`;
    d.classList.toggle('main', !!primary && pt.distanceToSquared(primary) < 0.04);
  }
}

function debugText() {
  if (!debugOn) return;
  const p = G.player, g = p && G.terrain ? G.terrain.ground(p.pos.x, p.pos.z) : null;
  el.debug.textContent = [
    `state=${state} sf=${stateFrame} f=${G.frame} field=${fieldIdx} hard=${G.hard ? 1 : 0}`,
    p ? `p=(${p.pos.x.toFixed(2)},${p.pos.y.toFixed(2)},${p.pos.z.toFixed(2)}) yaw=${(p.yaw * 180 / Math.PI).toFixed(0)} st=${p.state} act=${p.action} mot=${p.motionId}` : '',
    p ? `hp=${p.life}/${p.maxLife} inv=${p.invuln} ride=${p.rideTimer}(k${p.robotKind}) pow=${p.powGauge}/${heliNeed()} clean=${p.clean ? 1 : 0} perf=${p.perfect ? 1 : 0}` : '',
    `score=${G.stats.score} rank=${curRank}(${RANKS[curRank]?.name || ''}) kills=${G.stats.kills} tier=${curTier} enemies=${G.world.counted(1)} objs=${G.world.list.length}`,
    g ? `ground y=${g.y.toFixed(2)} attr=${g.attr} ny=${g.ny.toFixed(2)}` : 'ground=none',
  ].filter(Boolean).join('\n');
}

function renderFrame() {
  cameraTick();
  G.fx.build(camera.position);
  tracers.build(camera.position);
  syncHud();
  debugText();
  if (showcase && state === 'title' && !freeCam) showcase.render(renderer, scene, fieldIdx);
  else renderer.render(scene, camera);
}

// ---------- UI wiring ----------
function wireUi() {
  el.start.addEventListener('click', () => startRun());
  $('#title-go').addEventListener('click', () => startRun());
  $('#res-retry').addEventListener('click', () => chooseResult(1));
  $('#res-title').addEventListener('click', () => chooseResult(0));
  el.pause.addEventListener('click', () => { if (state === 'play' || state === 'intro') { paused = !paused; syncControls(); } });
  el.cam.addEventListener('click', () => { freeCam = !freeCam; setCamera(freeCam); });
  el.mute.addEventListener('click', () => { wakeAudio(); sound.setOn(!sound.on); syncControls(); });
  el.note.addEventListener('click', () => el.notes.classList.toggle('on'));
  $('#notes-close').addEventListener('click', () => el.notes.classList.remove('on'));
  el.diff.addEventListener('change', () => { G.hard = el.diff.value === '1'; syncControls(); });
  el.field.addEventListener('change', async () => {
    fieldChoice = Number(el.field.value);
    syncControls();
    if (state === 'title' && fieldChoice >= 0) await buildField(fieldChoice);
  });
  document.querySelectorAll('[data-diff]').forEach(b => b.addEventListener('click', () => {
    wakeAudio(); G.hard = b.dataset.diff === '1'; syncControls();
  }));
  document.querySelectorAll('[data-field]').forEach(b => b.addEventListener('click', async () => {
    wakeAudio(); fieldChoice = Number(b.dataset.field); syncControls();
    if (state === 'title' && fieldChoice >= 0) await buildField(fieldChoice);
  }));
  onKey.push(code => {
    wakeAudio();
    if (code === 'KeyP' && (state === 'play' || state === 'intro')) { paused = !paused; syncControls(); }
    else if (code === 'KeyC') { freeCam = !freeCam; setCamera(freeCam); }
    else if (code === 'KeyM') { sound.setOn(!sound.on); syncControls(); }
    else if (code === 'Backquote') { debugOn = !debugOn; el.debug.style.display = debugOn ? 'block' : 'none'; }
    else if (code === 'Escape' && el.notes.classList.contains('on')) el.notes.classList.remove('on');
  });
  addEventListener('pointerdown', wakeAudio, { passive: true });
}

// ---------- boot ----------
async function boot() {
  cacheDom();
  const q = new URLSearchParams(location.search);
  const seedParam = q.has('seed') ? Number(q.get('seed')) : ((Date.now() ^ (Math.random() * 0x7fffffff)) >>> 0);
  if (q.has('f')) { const n = Number(q.get('f')); if (n >= 0 && n <= 2) { fieldChoice = n; fieldIdx = n; } }
  G.hard = q.has('hard') ? q.get('hard') !== '0' : save.lastHard;
  G.rng = new Rng(seedParam);

  status('加载数据表…');
  const res = await fetch('./data/wars.json');
  if (!res.ok) throw new Error('wars.json HTTP ' + res.status);
  G.data = await res.json();

  initTables();
  initRender();
  if (illustrated) showcase = createShowcase();
  initBullets();
  initPlayerTable();
  initItems();
  initEnemies();

  G.frame = 0;
  G.fx = new Fx();
  G.tracers = [];
  G.world = new World();
  G.stats = { score: 0, kills: 0, time: 0, coins: 0 };
  G.hud = {};
  G.rank = () => curRank;
  G.attackStage = () => G.stats.score < ATK_SCORE[0] ? 0 : G.stats.score < ATK_SCORE[1] ? 1 : 2;
  G.ridingRobot = () => !!(G.player && G.player.riding);
  G.addKill = () => { G.stats.kills++; };
  G.dropItems = dropItems;
  G.sceneFx = n => { hitFlash = n === 0 ? 8 : n === 1 ? 16 : 24; };     // screen-edge hit tint (mine)

  status('加载场地、模型与特效…');
  let enemyDone = 0, enemyTotal = 1;
  const note = tag => status(`加载资源（${tag} · 敌人 ${enemyDone}/${enemyTotal}）…`);
  await Promise.all([
    buildField(fieldChoice >= 0 ? fieldChoice : 0).then(() => note('场地')),
    G.fx.load(note),
    loadObjects().then(() => note('弹药')),
    loadItems(note),
    loadPlayer(note),
    loadEnemies((d, t) => { enemyDone = d; enemyTotal = t; note('敌人'); }),
    initHud(el.hudc).then(() => note(illustrated ? '界面绘制' : 'HUD 芯片')),
  ]);

  G.player = G.world.add(new Soldier());
  G.player.active = false;
  spawner = new Spawner();

  wireUi();
  ready = true;
  el.boot.style.display = 'none';
  setState('title');
  cam.reset(V0.set(0, G.terrain.height(0, 0), 0));
  renderFrame();
}

// ---------- loop & test API ----------
let last = performance.now(), acc = 0;
function loop(now) {
  requestAnimationFrame(loop);
  acc += Math.min(0.25, (now - last) / 1000); last = now;
  if (!manual && ready) while (acc >= DT) { acc -= DT; if (!paused) step(); }
  if (ready) renderFrame();
}

window.__game = {
  get ready() { return ready; },
  get state() { return state; },
  get stateFrame() { return stateFrame; },
  get paused() { return paused; },
  get frame() { return G.frame; },
  G,
  get terrain() { return G.terrain; },
  get player() { return G.player; },
  get world() { return G.world; },
  get spawner() { return spawner; },
  cam, pad, bit: BIT,
  cls: { Item, Robot, Pow, Heli },
  start: f => startRun(f),
  retry: () => { if (state === 'result') chooseResult(1); else { resetRunStats(); setState('intro'); } },
  toTitle,
  pause: v => { paused = v === undefined ? !paused : !!v; syncControls(); },
  field: async n => { fieldChoice = n; await buildField(n); syncControls(); },
  setHard: v => { G.hard = !!v; initPlayerTable(); syncControls(); },
  setScore: n => { G.stats.score = clamp(n | 0, 0, 9999999); },
  hud: () => ({ thank, rescueFlash, shown, rankBanner, chipNotice }),
  step,
};
window.__view = {
  THREE, camera, scene, renderer, controls,
  tick: (n = 1) => { manual = true; for (let i = 0; i < n; i++) step(); renderFrame(); },
  pixel: (x, y) => {
    const c = renderer.domElement, s = document.createElement('canvas'); s.width = s.height = 1;
    s.getContext('2d').drawImage(c, Math.floor(x * c.width / innerWidth), Math.floor(y * c.height / innerHeight), 1, 1, 0, 0, 1, 1);
    return [...s.getContext('2d').getImageData(0, 0, 1, 1).data].slice(0, 3);
  },
  shot: (pos, target) => { freeCam = true; setCamera(true); camera.position.set(...pos); controls.target.set(...target); controls.update(); renderFrame(); },
};

addEventListener('error', e => status('出错：' + e.message, true));
addEventListener('unhandledrejection', e => status('出错：' + (e.reason && e.reason.message || e.reason), true));

boot().catch(e => { console.error(e); status('出错：' + (e && e.message || e), true); });
requestAnimationFrame(loop);
