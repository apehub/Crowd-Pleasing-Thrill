// 爽快痛快！蔬菜斬呀斬 (slash) -- boot, the scene FSM, the camera, the HUD, the hi-score and the test API.
// The camera offsets are slash.ovl's (fcn.08986248); the title / result screens around the game are the page's own.
import * as THREE from 'three';
import { FPS, DT, G, $, clamp, Rng, BIT, pad, readPad, onKey } from './common.js';
import { initRender, renderer, scene, camera, tidy, loadModel, cam, controls, setFree, cameraTick, sound, initSound, se, setLights } from './render.js';
import { Player, WEAPON_TW, CLIP_ID } from './player.js';
import { EnemyMgr, preload, KINDS, KIND_TW } from './enemies.js';
import { initHud, drawHud, fitHud } from './hud.js';

const STORE_KEY = 'rea.slash.save.v3';          // v3: the kills of each type and the trophies join the board
const BGM = 'audio/slash/sound/bgm04.ogg';                          // sound/bgm04.sgh, the game's music (tools/slash_data.py lists it under audio.streams)
const COL = n => G.data.params[n][2];
let state = 'boot', stateFrame = 0, paused = false, manual = false, ready = false;
let fadeAlpha = 0, fadeStep = 0, hitFlash = 0, debugOn = false, freeCam = false;
let resNewIdx = -1, resChoice = -1, resExit = 0, shown = 0, LEVELS = 0;

// ---------- save / ranking (localStorage and the top-5 insert are mine; the per-type kills and trophies are the game's) ----------
const blank = () => ({ board: [], types: KINDS.map(() => 0), trophy: KINDS.map(() => 0) });
function loadSave() {
  try {
    const raw = JSON.parse(localStorage.getItem(STORE_KEY) || 'null');
    if (raw && Array.isArray(raw.board)) {
      const nine = a => Array.isArray(a) && a.length === 9 ? a.map(n => Math.max(0, n | 0)) : null;
      return { board: raw.board.slice(0, 5), types: nine(raw.types) || KINDS.map(() => 0), trophy: nine(raw.trophy) || KINDS.map(() => 0) };
    }
  } catch {}
  return blank();
}
const save = loadSave();
const writeSave = () => { try { localStorage.setItem(STORE_KEY, JSON.stringify(save)); } catch {} };
// (0x08988358, at the end of the GAME OVER banner) the run goes in before the first entry with a lower best chain (HUD + 0x94);
// equal chains go by the hits the next level wants + 3 (PM0 + 0x8d4), then by the kills. The store itself is the page's
function insertScore(kills, combo, atk) {
  let idx = -1;
  for (let i = 0; i < 5; i++) {
    const b = save.board[i];
    if (!b) { idx = i; break; }
    const ba = b.atk || 0, bc = b.combo || 0;
    if (combo > bc || (combo === bc && (atk > ba || (atk === ba && kills > b.kills)))) { idx = i; break; }
  }
  if (idx >= 0) { save.board.splice(idx, 0, { kills, combo, atk }); if (save.board.length > 5) save.board.length = 5; }
  return idx;
}
const fmtTime = sec => `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(Math.floor(sec % 60)).padStart(2, '0')}`;
const GRADE_TW = ['', '銅', '銀', '金'];         // rows 223-225: the 1000th, 5000th and 10000th kill of one type

// ---------- helpers ----------
let failed = false;
const status = (t, err = false) => { if (failed && !err) return; if (err) failed = true; const el = $('#status'); if (el) el.textContent = t; };
const wakeAudio = () => sound.wake();
function setState(next) { state = next; stateFrame = 0; syncPanels(); }
const world = new THREE.Group(); scene.add(world);               // everything a run places: the cook, the vegetables, the items
G.world = world;

// ---------- the camera: fcn.08986248 ----------
// The engine's world is y down, so the function's negative heights are up in the page. The camera keeps a yaw of its own (L / R
// turn it 0.05 rad a frame, R to the right; nothing else moves it) and sits behind the cook along it: 6.3199 back, 2.4879 up,
// looking at a point 0.9599 above him, plus a dolly along the same axis that grows with the cook's depth d in the arena
// (0.8 - 0.2 d + 0.01 d^2: the fVar9 * fVar4 term, read as dot(cook, axis)). The 30 frames of the intro start half a turn
// round, in front of the cook, 0.8 to the right of him, 3.2999 back and 0.8999 up, with the point looked at 0.6999 up. Once
// the cook is down for good (state 7) 30 more frames take the eye to 4.3799 up and 5.7599 back and the dolly fades (that its
// counter starts again is my reading). The shake moves the point looked at: always left and right, and up and down too while
// its amplitude is above 0.99. The look-ahead along the axis (two values the program keeps outside the overlay) is left out.
// While the cook is thrown off the table (state 5) the function leaves the camera alone and only sets the lights, which go
// down to 30 % once the game is over.
const CAM = { up: 2.4879, look: 0.9599, back: 6.3199, from: [0.8999, 0.6999, 3.2999], dead: [4.3799, 5.7599], fov: 54.42 };
const CAM_TITLE = { pos: [1.6, 1.6, 7.0], look: [-2.2, 0.75, 0], fov: 40 };   // (mine) the cook, facing the page, stands right of the title card
let camYaw = Math.PI, introFrame = 0, deadFrame = 0, shakeT = 0, shakeA = 0, lightK = 1;
G.camYaw = camYaw;                               // the cook's run direction is turned by it (fcn.08987608 -> player.js)
const F = new THREE.Vector3(), S = new THREE.Vector3(), T = new THREE.Vector3();
// The view widens by 3 degrees a step of `zoom`, and `zoom` goes by the clip being played (the actor's motion id): to 5 while one
// of the 21 swings of ZOOM5 plays -- from their 10th frame on, and it is kept 20 frames after the clip is over -- and to 4 while
// one of the 10 of ZOOM4 plays, at once and with nothing kept. A frame adds `zoomStep`, which grows 0.01 a frame up to 0.4 and is
// 0.1 again once the target is reached; afterwards 0.4 comes off a frame.
// The 54.42 is the horizontal angle: the engine's camera set-up (0x0885c654 of the executable) takes x = near * tan(angle / 2)
// and y = that times height / width, so the PSP's 480 x 272 screen sees 32.5 vertically. The page keeps the horizontal angle
// and lets the vertical one follow the window (render.js).
const ZOOM5 = new Set([5, 44, 20, 50, 21, 51, 31, 32, 11, 23, 12, 28, 29, 30, 53, 54, 55, 33, 34, 39, 40]);
const ZOOM4 = new Set([6, 9, 10, 25, 27, 8, 35, 36, 37, 38]);
let zoom = 0, zoomStep = 0.1, zoomWait = 0, zoomHold = 0;
function zoomTick(id) {
  let target = null, wait = 0;
  if (ZOOM5.has(id)) { target = 5; wait = 10; zoomHold = 20; }
  else if (ZOOM4.has(id)) { target = 4; zoomHold = 0; }
  if (target !== null) {
    if (zoomWait >= wait) {
      if (zoom < target) { zoom += zoomStep; if (zoomStep + 0.02 < 0.4) zoomStep += 0.01; else zoomStep = 0.4; }
      else { zoom = target; zoomStep = 0.1; zoomWait = -1; }
    }
    zoomWait++;
  } else if (zoom > 0) {
    if (zoomWait < zoomHold) zoomWait++;
    else if (zoom > 0.4) zoom -= 0.4;
    else { zoom = 0; zoomWait = 0; }
  }
}
function camTick() {
  const p = G.player;
  if (p.state === 5) {                            // thrown off the table: the camera stays where it was
    if (p.overAsked && lightK > 0.3) lightK = Math.max(0.3, lightK - 0.03);
    setLights(lightK);
    return;
  }
  if (p.state !== 7) {
    if (pad.now & BIT.r) camYaw -= 0.05;
    else if (pad.now & BIT.l) camYaw += 0.05;
  }
  G.camYaw = camYaw;
  const dead = p.state === 7, t = Math.min(1, introFrame / 30);
  if (dead) deadFrame++; else deadFrame = 0;
  const td = Math.min(1, deadFrame / 30), lerp = (a, b, k) => a + (b - a) * k;
  const up = dead ? lerp(CAM.up, CAM.dead[0], td) : lerp(CAM.from[0], CAM.up, t);
  const look = dead ? CAM.look : lerp(CAM.from[1], CAM.look, t);
  const back = dead ? lerp(CAM.back, CAM.dead[1], td) : lerp(CAM.from[2], CAM.back, t);
  const side = dead ? 0 : 0.8 * (1 - t);         // the intro: to the right of the cook, sliding to the middle
  const a = camYaw + (dead ? 0 : Math.PI * (1 - t));   // the view swings half a turn round from in front of the cook
  F.set(Math.sin(a), 0, Math.cos(a));            // the way the camera looks
  S.set(-F.z, 0, F.x);                           // the screen's right
  const bx = -F.x, bz = -F.z, d = p.pos.x * bx + p.pos.z * bz;   // back = -F; d = the cook's depth along it
  const k = (0.2 - 0.01 * d) * (dead ? 1 - td : 1);
  const dist = back + 0.8 - k * d;
  T.copy(p.pos).addScaledVector(S, side); T.y += look;
  cam.pos.copy(p.pos).addScaledVector(S, side); cam.pos.x += bx * dist; cam.pos.z += bz * dist; cam.pos.y += up;
  if (shakeT > 0) {                              // the shake: `shakeT` frames, the amplitude 0.02 less each frame
    shakeT--; T.x += (Math.random() * 2 - 1) * shakeA;
    if (shakeA > 0.99) T.y += (Math.random() * 2 - 1) * shakeA;
    shakeA = Math.max(0, shakeA - 0.02);
  }
  cam.look.copy(T);
  zoomTick(CLIP_ID[p.actor.current]);            // that the id of the moment is the clip the actor is on is my reading
  cam.fov = CAM.fov + 3.0 * zoom;                   // the code's angle is the horizontal one
}

// ---------- what the cook and the manager call ----------
let bannerT = 0, warnOn = false, tech = null, techFlash = 0, noticeT = 0, runTime = 0;
// the HUD's own banner (START / GAME OVER on the canvas) and its copy of the chain (chainHud)
let hudBanner = null, rollC = 0, lastCombo = 0, lastChain = 0, lastT = 0, bestChain = 0, updT = 0, pop = 99, sinceCut = 0, reachedT = 0, lvT = 999, lastBooked = 0;
const el = {};
function showNotice(t, frames) { el.notice.textContent = t; el.notice.style.display = 'block'; noticeT = frames; }
function hideNotice() { el.notice.style.display = 'none'; noticeT = 0; }
function showBanner(title, sub, frames) { el['banner-title'].textContent = title; el['banner-sub'].textContent = sub; el.banner.style.display = 'block'; bannerT = frames; }
// one trophy ceremony (30, 30, 5, 30, 90, 30 frames = 215) holds the spawning back; the manager calls this when one is over
function trophyNext() {
  const t = G.enemies.trophyQ.shift(); if (!t) return;
  G.enemies.hold = 215;
  showBanner('獎杯獲得！', `${KIND_TW[t[0]]}　${GRADE_TW[t[1]]}獎杯`, 215);   // (mine) the banner itself
}
G.game = {
  shake: (n, a) => { shakeT = Math.max(shakeT, n); shakeA = Math.max(shakeA, a); },
  techWin: (p, anti, s, e) => { tech = p ? { p, anti, s, e } : null; },
  techMark: () => { techFlash = 14; },
  // a kill of one type (the tail of 0x0896f2e0 -> 0x08990748): the saved kills and this run's together reach the next grade's row
  // -> a trophy, and its ceremony is queued (HUD + 0x948): two of them play one after another
  tally: (kind, total) => {
    const g = save.trophy[kind];
    if (g >= 3 || save.types[kind] + total < COL(223 + g)) return;
    save.trophy[kind] = g + 1; writeSave();
    G.enemies.trophies.push(kind);
    G.enemies.trophyQ.push([kind, g + 1]);
    if (G.enemies.hold < 1) trophyNext();
  },
  trophyNext,
  // the game is over (0x0898ce50; the cook's states 5 and 7 ask for it once their clip is over): the GAME OVER banner goes up
  // (HUD + 0x90) and the music is stopped; the scene then plays the banner's 61 frames and the ranking's intro
  over: () => { hideNotice(); if (state !== 'play') return; hudBanner = { kind: 'over', f: 0 }; sound.stop(BGM); setState('over'); },
  warn: on => { warnOn = on; },
  banner: kind => { if (kind === 0) showBanner('大量発生！', '蔬菜大量涌来：连段里登记了升级、或被打中时才会停', 150); else { el.banner.style.display = 'none'; bannerT = 0; } },
  focus: () => {},                              // (the giant's scripted camera turn, 0x08987630 / 0x08987668, is not built)
};

// ---------- scene actions ----------
function startRun() {
  if (!ready) return;
  wakeAudio();
  G.rng = new Rng(G.seed);
  G.enemies.reset(); G.enemies.on = true;
  const p = G.player;
  p.reset(); p.pos.set(0, 0, 6); p.yaw = Math.PI; p.obj.rotation.set(0, Math.PI, 0); p.active = true; p.play('mot_wait_00', 0);
  camYaw = Math.PI; introFrame = 0; deadFrame = 0; runTime = 0; shakeT = 0; shakeA = 0; tech = null;
  zoom = 0; zoomStep = 0.1; zoomWait = 0; zoomHold = 0; lightK = 1; setLights(1);
  rollC = 0; lastCombo = 0; lastChain = 0; lastT = 0; bestChain = 0; updT = 0; pop = 99; sinceCut = 0; reachedT = 0; lvT = 999; lastBooked = 0;
  hudBanner = null;
  paused = false; hitFlash = 0; warnOn = false; hideNotice(); el.banner.style.display = 'none'; bannerT = 0;
  shown = 0; fadeAlpha = 1; fadeStep = -1 / 10;   // (mine) a short fade, so the camera's swing round the cook can be seen
  setState('play');
  sound.play(BGM, { loop: true, volume: 0.55 });
}
function toTitle() {
  if (!ready) return;
  sound.stop(BGM);
  G.enemies.clear(); hideNotice(); hudBanner = null; el.banner.style.display = 'none'; bannerT = 0; warnOn = false;
  const p = G.player;
  p.active = false; p.invuln = 0; p.actor.obj.visible = true; p.pos.y = 0; p.play('mot_wait_00', 0);
  p.pos.set(0, 0, 0); p.yaw = 0; p.obj.rotation.set(0, 0, 0);
  cam.pos.set(...CAM_TITLE.pos); cam.look.set(...CAM_TITLE.look); cam.fov = CAM_TITLE.fov;
  lightK = 1; setLights(1);
  paused = false; fadeAlpha = 0; fadeStep = 0; hitFlash = 0;
  setState('title');
  syncControls();
}
function chooseResult(choice) {
  if (state !== 'result' || resChoice >= 0) return;
  wakeAudio(); resChoice = choice; resExit = 30; fadeStep = 1 / 30;
}

// ---------- scene FSM (60 Hz) ----------
function step() {
  if (!ready) return;
  if (!pad.manual) readPad();
  G.frame++;
  if (fadeStep !== 0) {
    fadeAlpha = clamp(fadeAlpha + fadeStep, 0, 1);
    if ((fadeStep < 0 && fadeAlpha <= 0) || (fadeStep > 0 && fadeAlpha >= 1)) fadeStep = 0;
  }
  if (hitFlash > 0) hitFlash--;
  if (noticeT > 0 && --noticeT === 0) el.notice.style.display = 'none';
  if (bannerT > 0 && --bannerT === 0) el.banner.style.display = 'none';
  if (techFlash > 0) techFlash--;
  const prev = state;
  if (state === 'title') stepTitle();
  else if (state === 'play') stepPlay();
  else if (state === 'over') stepOver();
  else if (state === 'result') stepResult();
  if (state === prev) stateFrame++;
  if (shown < G.enemies.kills) shown = Math.min(G.enemies.kills, shown + Math.max(1, Math.ceil((G.enemies.kills - shown) / 8)));   // the displayed count catches up (mine)
  if (pad.manual) pad.last = pad.now;
}
function stepTitle() { const p = G.player; p.actor.update(); p.followWeapon(); if (pad.hit(BIT.start) || pad.hit(BIT.cir)) startRun(); }
function stepPlay() {
  const p = G.player;
  introFrame++; runTime += DT;
  p.tick(); G.enemies.step(); camTick(); chainHud();
  // (fcn_0898ce00) START GAME goes up 30 frames into the play and stays 61 frames
  if (stateFrame === 30) hudBanner = { kind: 'start', f: 0 };
  if (hudBanner) { if (++hudBanner.f >= 61) hudBanner = null; }
  if (tech && tech.p.state !== 2) tech = null;
}
function stepOver() {                           // (0x08988358 while HUD + 0x90) the banner's 61 frames, then 30 and 60 frames of the ranking's intro
  G.player.tick(); G.enemies.step(); camTick(); chainHud();
  if (hudBanner) { if (++hudBanner.f >= 61) hudBanner = null; }
  if (stateFrame >= 150) setState('result');
}
// the chain as the HUD keeps it: HUD + 0x48 rolls toward the live count, + 0x4c holds the count of the chain that just ended
// (it stays if it reached 2 and fades), + 0x94 is the best one as of that end, + 0x54 counts the 60 frames of 目標達成！ after a
// level-up is booked. The rolling step and the clock the blink of the strip goes by are mine
function chainHud() {
  const p = G.player, e = G.enemies;
  if (e.combo !== lastCombo) { if (e.combo > lastCombo) pop = 0; else pop = 99; sinceCut = 0; lastCombo = e.combo; } else sinceCut++;
  if (pop < 99) pop++;
  if (p.booked !== lastBooked) { if (p.booked > lastBooked) { reachedT = 60; lvT = 0; } lastBooked = p.booked; }
  if (reachedT > 0) reachedT--;
  if (lvT < 999) lvT++;
  if (e.combo > 0) { lastT = 0; rollC = Math.min(e.combo, rollC + Math.max(1, Math.ceil((e.combo - rollC) / 4))); }
  else { if (rollC > 0) { lastChain = rollC; bestChain = Math.max(bestChain, lastChain); } rollC = 0; lastT++; }
  updT = rollC > bestChain ? updT + 1 : 0;
}
function stepResult() {
  if (stateFrame === 0) {
    G.player.active = false;
    G.enemies.typeKills.forEach((n, i) => { save.types[i] += n; });   // the run's kills of each type go into the saved data
    resNewIdx = insertScore(G.enemies.kills, bestChain, (G.data.levelup[G.player.level + G.player.booked]?.[1] ?? 999) + 3); writeSave();
    resChoice = -1; resExit = 0; fadeAlpha = 1; fadeStep = -1 / 15;
    fillResult();
  }
  if (resChoice < 0 && stateFrame >= 15) {
    if (pad.hit(BIT.cir) || pad.hit(BIT.start)) chooseResult(1);
    else if (pad.hit(BIT.cross)) chooseResult(0);
  } else if (resChoice >= 0 && --resExit <= 0) { fadeAlpha = 0; fadeStep = 0; if (resChoice === 1) startRun(); else toTitle(); }
}

// ---------- HUD & panels ----------
function cacheDom() {
  for (const id of ['boot', 'boothint', 'hud', 'hudc', 'extra', 'title-panel', 'result-panel', 'banner', 'banner-title', 'banner-sub', 'notice', 'fade', 'hitfx',
                    'debug', 'notes', 'start', 'pause', 'cam', 'mute', 'note', 'title-best', 'res-score', 'res-combo', 'res-trophy', 'res-time', 'res-board'])
    el[id] = $('#' + id);
}
function syncPanels() {
  const inPlay = state === 'play' || state === 'over';
  el.hud.classList.toggle('on', inPlay);
  fitHud();
  el['title-panel'].classList.toggle('on', state === 'title');
  el['result-panel'].classList.toggle('on', state === 'result');
  if (state === 'title') fillTitle();
}
function syncControls() {
  if (el.pause) el.pause.textContent = paused ? '继续（P）' : '暂停（P）';
  if (el.mute) el.mute.textContent = sound.on ? '声音：开（M）' : '声音：关（M）';
}
function fillTitle() {
  const b = save.board[0], cups = [1, 2, 3].map(g => save.trophy.filter(t => t === g).length);
  el['title-best'].innerHTML = `<div><b>最高纪录</b><span>${b ? `${b.kills} 击倒 · 最多连击 ${b.combo}` : '暂无记录'}</span></div>` +
    `<div><b>奖杯（每种蔬菜：銅 1000 / 銀 5000 / 金 10000）</b><span>銅 ${cups[0]} · 銀 ${cups[1]} · 金 ${cups[2]}</span></div>`;
}
function fillResult() {
  const k = G.enemies.kills;
  el['res-score'].textContent = String(k);
  el['res-combo'].textContent = String(bestChain);
  el['res-trophy'].textContent = G.enemies.trophies.length ? G.enemies.trophies.map(i => `${GRADE_TW[save.trophy[i]]}·${KIND_TW[i]}`).join('、') : '—';
  el['res-time'].textContent = fmtTime(runTime);
  el['res-board'].innerHTML = Array.from({ length: 5 }, (_, i) => {
    const e = save.board[i], cls = i === resNewIdx ? ' class="new"' : '';
    return e ? `<tr${cls}><td>#${i + 1}</td><td>${e.kills}</td><td>${e.combo}</td></tr>` : `<tr${cls}><td>#${i + 1}</td><td>—</td><td>—</td></tr>`;
  }).join('');
}
function syncHud() {
  el.fade.style.opacity = fadeAlpha > 0.002 ? fadeAlpha.toFixed(3) : '0';
  el.hitfx.style.opacity = warnOn && (G.frame >> 3) % 2 === 0 ? '0.55' : hitFlash > 0 ? Math.min(1, hitFlash / 16).toFixed(3) : '0';
  const inPlay = state === 'play' || state === 'over';
  if (!inPlay || !G.player) return;
  const p = G.player, e = G.enemies, next = G.data.levelup[p.level + p.booked];
  const boss = e.list.find(v => v.boss && !v.gone);
  // need = the hits the next (booked or not) level wants, as 指標 and the length of the level strip; the strip's mark = the applied level + 2
  drawHud({ dead: p.state === 5 || p.state === 6 || p.state === 7, banner: hudBanner,
            hearts: p.hearts, heartFlash: p.heartFlash, need: next ? next[1] : -1, levels: LEVELS, hits: e.combo, mark: p.level + 2,
            clock: G.frame, blinkAll: lvT > 24 && lvT < 90,
            warn: e.giantWarn, boss: boss ? Math.min(1, boss.gauge * 2) : -1,          // the gauge is the shown share: half the real one, and it trails
            mash: p.state === 4 ? p.wallGauge : null, mashFrame: p.sf,
            kills: shown, best: bestChain, updating: updT > 0, updT, record: save.board[0] ? save.board[0].combo : -1,
            combo: rollC, last: lastChain, lastT, pop, reached: reachedT, mass: e.mass,
            tech: tech ? { f: Math.floor(p.frame), anti: tech.anti, s: tech.s, e: tech.e, cut: p.cut, limit: p.limit, counter: p.counter } : null, flash: techFlash > 0 });
  el.extra.textContent = `击倒 ${e.kills} · 连击 ${e.combo}（最多 ${e.maxCombo}）· ${fmtTime(runTime)} · ${WEAPON_TW[p.weapon]} · 场上 ${e.list.length}${e.mass ? ' · 大量发生' : ''}`;
}
function debugText() {
  if (!debugOn) return;
  const p = G.player, e = G.enemies;
  el.debug.textContent = [
    `state=${state} p=${p.state}/${p.sf} f=${G.frame} id=${p.id} step=${p.step} ctr=${p.counter}/${p.limit} flags=${p.buf}${p.fin}${p.ok}${p.used}`,
    p ? `p=(${(-p.pos.x).toFixed(2)},${p.pos.y.toFixed(2)},${p.pos.z.toFixed(2)}) yaw=${(p.yaw * 180 / Math.PI).toFixed(0)} clip=${p.actor.current} t=${p.actor.time.toFixed(2)} weapon=${p.weapon}` : '',
    `kills=${e.kills} combo=${e.combo} mass=${e.mass ? 1 : 0} lv=${p.level}+${p.booked} veg=${e.list.length} cap=${e.P.cap} per=${e.P.period} att=${e.P.attackers.toFixed(1)} chasers=${e.chasers}`,
  ].filter(Boolean).join('\n');
}
function renderFrame() { cameraTick(); syncHud(); debugText(); renderer.render(scene, camera); }

// ---------- UI wiring ----------
function wireUi() {
  el.start.addEventListener('click', () => startRun());
  $('#title-go').addEventListener('click', () => startRun());
  $('#res-retry').addEventListener('click', () => chooseResult(1));
  $('#res-title').addEventListener('click', () => chooseResult(0));
  el.pause.addEventListener('click', () => { if (state === 'play') { paused = !paused; syncControls(); } });
  el.cam.addEventListener('click', () => { freeCam = !freeCam; setFree(freeCam); });
  el.mute.addEventListener('click', () => { wakeAudio(); sound.setOn(!sound.on); syncControls(); });
  el.note.addEventListener('click', () => el.notes.classList.toggle('on'));
  $('#notes-close').addEventListener('click', () => el.notes.classList.remove('on'));
  onKey.push(code => {
    wakeAudio();
    if (code === 'KeyP' && state === 'play') { paused = !paused; syncControls(); }
    else if (code === 'KeyC') { freeCam = !freeCam; setFree(freeCam); }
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
  G.seed = q.has('seed') ? Number(q.get('seed')) : ((Date.now() ^ (Math.random() * 0x7fffffff)) >>> 0);
  G.rng = new Rng(G.seed);
  status('加载数据表…');
  const res = await fetch('./data/slash.json');
  if (!res.ok) throw new Error('slash.json HTTP ' + res.status);
  G.data = await res.json();
  initRender(); initSound();
  G.frame = 0; G.time = 0; G.hud = {};
  LEVELS = G.data.levelup.filter(r => r[1] >= 0).length;   // the rows of the level table the strip has a cell for

  status('加载厨房、厨师与蔬菜…');
  const [cook, carrier, field] = await Promise.all([
    loadModel('pc02_model'), loadModel('enemy03_model_lv0'), loadModel('field_01'),
    preload().then(() => status('加载厨房、厨师与蔬菜…（HUD）')),
    initHud(el.hudc).then(() => status('加载厨房、厨师与蔬菜…（HUD）')),
  ]);
  tidy(field.scene); world.add(field.scene);
  G.field = field;
  G.player = new Player(cook); world.add(G.player.obj);
  await G.player.setWeapon(1);
  // the vegetable motions are carried by enemy03_model_lv0; mot_wait_00 and mot_run_00 only exist in the cook's file
  const own = n => c => c.name.split('/').pop() === n;
  const clips = [...carrier.animations, ...cook.animations.filter(c => own('mot_wait_00')(c) || own('mot_run_00')(c))];
  G.enemies = new EnemyMgr(clips);
  G.spawn = (kind, x, z, motion) => G.enemies.spawn(kind, x, z, motion);

  wireUi();
  ready = true;
  el.boot.style.display = 'none';
  toTitle();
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
  get ready() { return ready; }, get state() { return state; }, get stateFrame() { return stateFrame; }, get paused() { return paused; }, get frame() { return G.frame; },
  G, get player() { return G.player; }, get enemies() { return G.enemies; },
  cam, pad, bit: BIT, spawn: (kind, x, z, motion) => G.spawn(kind, x, z, motion),
  start: () => startRun(), retry: () => { if (state === 'result') chooseResult(1); else startRun(); }, toTitle,
  pause: v => { paused = v === undefined ? !paused : !!v; syncControls(); },
  setWeapon: id => G.player.setWeapon(id),
  play: (name, fade) => G.player.play(name, fade),
  game: G.game,
  hud: () => ({ combo: G.enemies.combo, maxCombo: G.enemies.maxCombo, shown }), step,
};
window.__view = {
  THREE, camera, scene, renderer, controls,
  tick: (n = 1) => { manual = true; for (let i = 0; i < n; i++) step(); renderFrame(); },
  pixel: (x, y) => {
    const c = renderer.domElement, s = document.createElement('canvas'); s.width = s.height = 1;
    s.getContext('2d').drawImage(c, Math.floor(x * c.width / innerWidth), Math.floor(y * c.height / innerHeight), 1, 1, 0, 0, 1, 1);
    return [...s.getContext('2d').getImageData(0, 0, 1, 1).data].slice(0, 3);
  },
  shot: (pos, target) => { freeCam = true; setFree(true); camera.position.set(...pos); controls.target.set(...target); controls.update(); renderFrame(); },
};

addEventListener('error', e => status('出错：' + e.message, true));
addEventListener('unhandledrejection', e => status('出错：' + (e.reason && e.reason.message || e.reason), true));
boot().catch(e => { console.error(e); status('出错：' + (e && e.message || e), true); });
requestAnimationFrame(loop);
