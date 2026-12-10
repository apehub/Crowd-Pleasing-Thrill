// 爽快痛快！蔬菜斬呀斬 (slash) -- the 2D HUD: the game's own chips on a 480 x 272 canvas, where slash.ovl puts them.
// The sheets are the zh-TW archive's (assets_png/slash/12.xb10/data/slash/inpane/). The boxes are the game's chip table (entry i at
// 0x89a2180 + 0x14 * i = page, u, v, w, h; page 5 = inpane01.png, page 6 = inpane02.png); the places are the draw function 0x08989eb0
// and the helpers it calls (the layout for *0x89a8e10 != 1). What is the page's own is marked (mine).
import { G } from './common.js';
import { loadTex } from './render.js';

const DIR = 'assets_png/slash/12.xb10/data/slash/inpane/';
const W = 480, H = 272, K = 2;                 // the PSP screen, and the backing scale of the canvas
let ctx = null;
const tex = {};
const SHEETS = ['inpane01', 'inpane02', 'gamebanner01', 'renda01', 'renda02', 'renda_rd01', 'renda_rd02', 'eff_neardeath'];

export async function initHud(canvas) {
  canvas.width = W * K; canvas.height = H * K;
  ctx = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  // the canvas wants the image itself, not the texture three.js wraps it in
  await Promise.all(SHEETS.map(n => loadTex(DIR + n + '.png').then(t => { tex[n] = t.image || t; })));
  G.fitHud = fitHud;
  fitHud();
}
// the canvas keeps the PSP's shape between the two bars (44 px at the top, 30 at the bottom)
export function fitHud() {
  const c = ctx && ctx.canvas; if (!c) return;
  const s = Math.min(innerWidth / W, (innerHeight - 74) / H);
  c.style.width = (W * s).toFixed(2) + 'px'; c.style.height = (H * s).toFixed(2) + 'px';
  c.style.left = ((innerWidth - W * s) / 2).toFixed(2) + 'px'; c.style.top = ((innerHeight - 74 - H * s) / 2).toFixed(2) + 'px';
}

// ---------- chips (the chip table; the index of each entry is in the comment) ----------
const P5 = 'inpane01', P6 = 'inpane02';
const SP = {
  heartWhiteL:  { s: P5, x: 28, y: 0, w: 28, h: 26 },              // 0x32 the left half of a white heart
  heartFull:    { s: P5, x: 0, y: 30, w: 28, h: 26 },              // 0x34
  heartHalf:    { s: P5, x: 28, y: 30, w: 28, h: 26 },             // 0x35 the blue left half over an empty one
  heartEmpty:   { s: P5, x: 56, y: 30, w: 28, h: 26 },             // 0x36
  box:          { s: P5, x: 88, y: 0, w: 88, h: 40 },              // 0    指標 on its first line, 連撃 on its second
  lvBadge:      { s: P5, x: 88, y: 41, w: 18, h: 18 },             // 1    Lv
  bossIcon:     { s: P5, x: 186, y: 43, w: 35, h: 35 },            // 2    BOSS
  bossIcon2:    { s: P5, x: 221, y: 43, w: 35, h: 35 },            // 3
  bossFrame:    { s: P5, x: 188, y: 0, w: 59, h: 20 },             // 7    the giant's gauge
  lblRen:       { s: P6, x: 176, y: 56, w: 40, h: 20 },            // 0x4b 連撃
  lblMaxRen:    { s: P6, x: 179, y: 104, w: 77, h: 20 },           // 0x4a 最多連撃
  lblBest:      { s: P6, x: 206, y: 80, w: 46, h: 20 },            // 0x57 最佳
  lblReached:   { s: P6, x: 124, y: 80, w: 80, h: 20 },            // 0x58 目標達成！
  lblUpd:       { s: P6, x: 74, y: 80, w: 48, h: 20 },             // 0x59 更新！
  lblTotal:     { s: P6, x: 0, y: 80, w: 72, h: 20 },              // 0x6e 総計打倒
  minus:        { s: P6, x: 160, y: 104, w: 16, h: 16 },           // 0x79 the "-" cell of the record digits
  bannerStart:  { s: 'gamebanner01', x: 7, y: 8, w: 240, h: 33 },  // START GAME (measured)
  bannerOver:   { s: 'gamebanner01', x: 7, y: 54, w: 241, h: 34 }, // GAME OVER (measured)
  mashA:        { s: 'renda01', x: 0, y: 0, w: 64, h: 64 },
  mashB:        { s: 'renda02', x: 0, y: 0, w: 64, h: 64 },
};
// the digit strips: the cell of digit d is (x + pitch * d, y, w, h)
const FONT = {
  gbig:   { s: P6, x: 0, y: 0, w: 22, h: 24, pitch: 22 },          // 0x64.. the best chain
  wbig:   { s: P6, x: 0, y: 25, w: 23, h: 28, pitch: 23 },         // 0x5a.. the chain number
  blue02: { s: P6, x: 0, y: 60, w: 16, h: 16, pitch: 16 },         // 0x4c.. the total kills
  green02:{ s: P6, x: 0, y: 104, w: 16, h: 16, pitch: 16 },        // 0x6f.. the record and 指標
};

// raw(SP.heartFull, 4, 6): a chip at (x, y) in PSP pixels; o.colour tints it, o.scale / o.alpha are the page's knobs
const tintCache = new Map();
function tinted(sp, colour) {
  const key = sp.s + colour + [sp.x, sp.y, sp.w, sp.h].join(',');
  let c = tintCache.get(key);
  if (!c) {
    c = document.createElement('canvas'); c.width = sp.w; c.height = sp.h;
    const g = c.getContext('2d');
    g.drawImage(tex[sp.s], sp.x, sp.y, sp.w, sp.h, 0, 0, sp.w, sp.h);
    g.globalCompositeOperation = 'source-atop'; g.fillStyle = colour; g.fillRect(0, 0, sp.w, sp.h);
    tintCache.set(key, c);
  }
  return c;
}
export function raw(sp, x, y, o = {}) {
  const t = tex[sp.s]; if (!t) return;
  const k = (o.scale || 1) * K, w = sp.w * k, h = sp.h * k;
  const dx = (x + (o.right ? -sp.w : 0) + (o.centre ? -sp.w / 2 : 0)) * K, dy = y * K;
  if (o.alpha !== undefined) ctx.globalAlpha = o.alpha;
  ctx.drawImage(o.colour ? tinted(sp, o.colour) : t, sp.x, sp.y, sp.w, sp.h, dx, dy, w, h);
  ctx.globalAlpha = 1;
}
// number(FONT.green02, 10, 7, 40): a number in a digit strip, drawn from x to the right (the game's slots hold no leading zeros)
export function number(f, value, x, y, o = {}) {
  const s = String(Math.max(0, Math.round(value))), k = o.scale || 1;
  let cx = o.centre ? x - s.length * f.pitch * k / 2 : o.right ? x - s.length * f.pitch * k : x;
  for (const ch of s) {
    const d = Number(ch);
    raw({ s: f.s, x: f.x + f.pitch * d, y: f.y, w: f.w, h: f.h }, cx, y, o);
    cx += f.pitch * k;
  }
  return cx;
}
const text = (t, x, y, o = {}) => {        // (mine) a label in a system font, where the game has no chip for it
  ctx.font = `${o.bold ? '700 ' : ''}${Math.round((o.size || 12) * K)}px system-ui, "Microsoft YaHei", sans-serif`;
  ctx.textAlign = o.right ? 'right' : o.centre ? 'center' : 'left'; ctx.textBaseline = o.baseline || 'alphabetic';
  ctx.lineWidth = 3 * K; ctx.strokeStyle = 'rgba(0,0,0,.8)'; ctx.lineJoin = 'round';
  if (o.alpha !== undefined) ctx.globalAlpha = o.alpha;
  ctx.strokeText(t, x * K, y * K); ctx.fillStyle = o.colour || '#fff'; ctx.fillText(t, x * K, y * K);
  ctx.globalAlpha = 1;
};

// ---------- the screen ----------
// Where everything stands is the game's (see the header): hearts 0x0898cb60 at (4, 6); the 指標 box 0x0898ce98 at (3, 36) with its
// number at (7, 40); the boss icon 0x0898f690 at (128, 8); the level strip 0x0898fdd8 at (99, 252); the mash prompt 0x08990260 at
// (208, 40); the total kills 0x0898c8c8 (label (406, 90), five slots from (393, 111)); the best chain 0x0898bef0 (最多連撃 (395, 4),
// digits from x 385, 更新！ (347, 4), 最佳 (427, 52), the saved record from (409, 73), three "-" from x 425); the chain number
// 0x0898b2a0 / 0x0898b940 at (78, 118); the banners at (240, 104). The parts in play are skipped while the cook is in his states 5, 6, 7.
export function drawHud(h) {
  ctx.clearRect(0, 0, W * K, H * K);
  if (h.banner) drawBanner(h.banner);
  if (h.dead) return;
  // hearts: three slots 28 apart; hearts - 2 * i picks an empty, a half or a full one
  for (let i = 0; i < 3; i++) {
    const v = h.hearts - i * 2, x = 4 + 28 * i;
    raw(v < 1 ? SP.heartEmpty : v === 1 ? SP.heartHalf : SP.heartFull, x, 6);
    // the white blink over the half heart after a hit (the chips 0x31..0x33 while HUD + 0xd64 & 1); its rhythm is mine
    if (v === 1 && h.heartFlash > 0 && ((h.heartFlash >> 2) & 1) === 0) raw(SP.heartWhiteL, x, 6);
  }
  // 指標: the box at half alpha with the hits the next level wants; past 999 (the top level) the box is blanked.
  // The 連撃 line of the box gets no number from the function that draws it
  if (h.need >= 0 && h.need <= 999) { raw(SP.box, 3, 36, { alpha: 0x80 / 255 }); number(FONT.green02, h.need, 7, 40); }
  // the giant's warning: the icon blinks, 15 frames of each 30, while HUD + 0x51c counts down from 60
  if (h.warn > 0) raw(h.warn % 30 < 15 ? SP.bossIcon : SP.bossIcon2, 128, 8);
  // the giant's gauge while one is up: the game's frame chip; where it stands is mine (its draw call was not found)
  if (h.boss >= 0) {
    ctx.fillStyle = '#0c2a0c'; ctx.fillRect(193 * K, 5 * K, 49 * K, 10 * K);
    ctx.fillStyle = '#d0281c'; ctx.fillRect(193 * K, 5 * K, Math.max(0, Math.min(1, h.boss)) * 49 * K, 10 * K);
    raw(SP.bossFrame, 171, 15);
  }
  // the level strip: the Lv badge, then cells 10 x 16 from x 117 -- three and one for every hit the level wants, up to 53, while
  // the level table has a row for the cell. The chain's hits fill them, the goal cell (the last one) blinks when the clock is past
  // 2 of each 6 frames, and so do all of them (mine: what starts that, HUD + 0x53c, was not read). A cell marks the applied
  // level + 2. The cells' own chips (0xb6.., a texture page that is not among the sheets) and their digit overlays are not drawn:
  // the look here is mine
  raw(SP.lvBadge, 99, 252, { alpha: 0x80 / 255 });
  const total = Math.min(53, 3 + h.levels), live = h.need >= 0 && h.need <= 999 ? Math.min(total, h.need + 3) : 0, onPhase = h.clock % 6 > 2;
  for (let i = 0; i < total; i++) {
    const x = 117 + i * 10;
    let fill = i === h.mark ? '#4f8fd6' : '#2a221c';
    if (i < live) {
      const goal = i + 1 === live;
      fill = i < 4 ? '#6b5a44' : '#3a3028';
      if (i < h.hits) fill = '#f4c542';
      if ((goal || h.blinkAll) && onPhase) fill = goal && i >= h.hits ? '#fff3c0' : '#ffffff';
    }
    ctx.fillStyle = fill;
    ctx.fillRect((x + 1) * K, 252 * K, 8 * K, 16 * K);
  }
  // the mash prompt while the cook is pinned to the edge: the two button frames change every 2 frames (HUD + 0x544 & 3 < 2);
  // the dial's needle turns by the gauge in degrees; where the dial stands is mine
  if (h.mash !== null) {
    raw((h.mashFrame & 3) < 2 ? SP.mashA : SP.mashB, 208, 40);
    ctx.save(); ctx.translate(240 * K, 140 * K); ctx.rotate(h.mash * Math.PI / 180);
    ctx.drawImage(tex.renda_rd01, 0, 0, 64, 64, -32 * K, -32 * K, 64 * K, 64 * K);
    ctx.restore();
  }
  // the right column
  raw(SP.lblTotal, 406, 90); number(FONT.blue02, h.kills, 393, 111);
  raw(SP.lblMaxRen, 395, 4); number(FONT.gbig, h.best, 385, 26);       // (mine) the digits' y: 2 under the label's line
  if (h.updating && ((h.updT / 12) | 0) % 2 === 0) raw(SP.lblUpd, 347, 4);   // 更新！ while the live chain is past the best
  raw(SP.lblBest, 427, 52);
  if (h.record < 0) { raw(SP.minus, 425, 73); raw(SP.minus, 441, 73); raw(SP.minus, 457, 73); }
  else number(FONT.green02, h.record, 409, 73);
  // the chain number: four slots of 23 with the count at their right end, 連撃 after them at half alpha. After the chain ended
  // the count stays if it reached 2 and fades 8 / 255 a frame from its 60th frame. The pop of the digits, the 連撃 label's y and
  // where 目標達成！ stands are mine
  const now = h.combo > 0, v = now ? h.combo : h.last;
  if (v >= (now ? 1 : 2)) {
    const a = now || h.lastT < 60 ? 1 : Math.max(0, 1 - (h.lastT - 60) * 8 / 255), pop = now ? 1 + 0.25 * Math.max(0, 1 - h.pop / 6) : 1;
    number(FONT.wbig, v, 170 - String(v).length * 23 * pop, 118 - (pop - 1) * 28, { alpha: a, scale: pop });
    raw(SP.lblRen, 170, 122, { alpha: a * 0x7f / 255 });
  }
  if (h.reached > 0) raw(SP.lblReached, 78, 148);                      // 目標達成！ for 60 frames after a level-up is booked
  // (mine) the technical window of the swing (rows 58-67) as a bar over the level strip: lit from the 暴発防止 frame to the
  // window's end; the game has no such bar
  if (h.tech) {
    const t = h.tech, w = 88, x = 99, y = 240;
    ctx.fillStyle = 'rgba(0,0,0,.55)'; ctx.fillRect(x * K, y * K, w * K, 6 * K);
    ctx.fillStyle = h.flash ? '#ffffff' : '#ffb347';
    const span = Math.max(1, t.e - t.anti), upTo = Math.min(Math.max(t.f, t.anti), t.e);
    ctx.fillRect(x * K, y * K, Math.max(0, w * (upTo - t.anti) / span) * K, 6 * K);
    ctx.fillStyle = t.f >= t.s && t.f <= t.e ? '#7cf07c' : 'rgba(124,240,124,.4)';
    ctx.fillRect((x + w * Math.max(0, t.s - t.anti) / span) * K, y * K, Math.max(1, w * (t.e - t.s) / span) * K, 6 * K);
  }
  if (h.mass) text('大量発生', W / 2, 150, { centre: true, size: 16, bold: true, colour: '#ffd27c' });
}
// the banners at (240, 104): START (0x0898f300) opens at twice its size and is down to 1 by its 15th frame; GAME OVER (0x0898f450)
// holds its size for 40 frames and grows to twice by its 60th; each is up for 61 frames. Scaling about the middle is mine
function drawBanner(b) {
  const start = b.kind === 'start', sp = start ? SP.bannerStart : SP.bannerOver, f = Math.max(0, b.f);
  const s = start ? Math.max(1, (30 - 2 * Math.min(f, 15)) / 30 + 1) : Math.max(1, (2 * f - 80) / 40 + 1);
  raw(sp, 240 - sp.w * s / 2, 104 - sp.h * s / 2, { scale: s });
}
