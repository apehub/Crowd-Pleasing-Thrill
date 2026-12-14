// 立體模型大作戰 (wars) -- the 2D HUD: the game's own menu chips (the zh-TW archive, 012_game.xb10) on a 480 x 272 canvas.
// Where a chip sits was measured on the emulator's frames (PSP pixels, the chips drawn 1:1). What was never seen on the
// PSP (Thank you!!, the battery bar, the pulsing pill ...) is placed by me and listed under 我补的规则.
import { clamp, url, illustrated } from './common.js';
import * as art from './illustrated-hud.js';

const DIR = 'assets_png/wars/012_game.xb10/data/wars/menu/';
const CHIP = { 0: 'menuchip00', 1: 'menuchip01', 2: 'menuchip02', 3: 'menuchip03', 5: 'menuchip05', 7: 'menuchip07', 8: 'menuchip08',
               6: 'menuchip06', 9: 'menuchip09', 10: 'menuchip10', 11: 'menuchip11', 16: 'menuchip16', 17: 'menuchip17', 18: 'menuchip18',
               19: 'menuchip19', up: 'update' };
const W = 480, H = 272, K = 2;               // PSP pixels, two backing pixels each (960 x 544, the emulator window's size)
const img = {}, tints = new Map();
let canvas, ctx;

// [chip, x, y, w, h] in chip pixels
const SPR = {
  heart: [0, 0, 1, 28, 24], hpFrame: [0, 28, 1, 99, 24], hpWhite: [0, 25, 28, 98, 6], hpFill: [3, 1, 5, 126, 3],
  thank: [16, 0, 18, 94, 14],
  updating: ['up', 8, 0, 56, 16], score: [17, 210, 2, 43, 18], best: [17, 151, 2, 48, 18], star: [5, 1, 6, 15, 22],
  rankUp: [7, 30, 488, 70, 20], battery: [9, 1, 1, 234, 14], batteryFill: [9, 71, 20, 160, 5],
  gun: [2, 0, 0, 63, 31], mine: [2, 0, 33, 63, 30], bom: [2, 0, 65, 63, 30], baz: [2, 0, 96, 63, 31],
  punch: [19, 0, 0, 64, 32], missile: [10, 0, 0, 64, 31], baz6: [10, 0, 32, 64, 32],   // the robot's tabs: ○ PUNCH, ○ MISSILE, ○ BAZ × 6
};
export const RETICLE = illustrated ? art.RETICLE : url(DIR + 'menuchip06.png');            // the lock-on marker (the page's CSS sizes it)
const TAB_Y = { gun: 0, mine: 33, bom: 65, baz: 96 };            // menuchip02: a title line (y + 3..9) over an icon line (y + 13..26)
const TINT = { gun: '#e25a74', mine: '#5cb8dc', bom: '#4cc44c', baz: '#d080f0' };   // the PSP shows the titles pink / cyan / green; BAZ was never seen
const WHITE = [1, 0, 2, 10, 13], ORANGE = [17, 0, 2, 15, 18];    // a digit cell of menuchip01 / menuchip17
const INFINITY = [1, 110, 2, 17, 13];

export function initHud(el) {
  if (illustrated) return art.initHud(el);
  canvas = el; ctx = canvas.getContext('2d');
  canvas.width = W * K; canvas.height = H * K;
  ctx.setTransform(K, 0, 0, K, 0, 0);
  ctx.imageSmoothingEnabled = false;
  fitHud();
  return Promise.all(Object.entries(CHIP).map(([k, n]) => new Promise((ok, no) => {
    const im = new Image(); img[k] = im; im.onload = ok; im.onerror = () => no(new Error('HUD chip ' + n)); im.src = url(DIR + n + '.png');
  })));
}

export function fitHud() {                    // between the two bars, in the PSP's shape, centred
  if (illustrated) return art.fitHud();
  if (!canvas) return;
  const box = canvas.parentElement.getBoundingClientRect(), s = Math.max(0.01, Math.min(box.width / W, box.height / H));
  const w = W * s, h = H * s;
  Object.assign(canvas.style, { width: w + 'px', height: h + 'px', left: (box.width - w) / 2 + 'px', top: (box.height - h) / 2 + 'px' });
}

// a sprite at integer PSP pixels. colour: its light pixels take that colour, outline and alpha kept
// (multiply, then the sprite's own alpha again). filter: a canvas filter for that sprite only.
function raw(s, x, y, o = {}) {
  const [n, sx, sy, w, h] = s, a = o.alpha === undefined ? 1 : o.alpha;
  if (o.colour) {
    const key = n + '|' + sx + ',' + sy + ',' + w + ',' + h + '|' + o.colour;
    let c = tints.get(key);
    if (!c) {
      c = document.createElement('canvas'); c.width = w * K; c.height = h * K;
      const t = c.getContext('2d'); t.imageSmoothingEnabled = false;
      t.drawImage(img[n], sx, sy, w, h, 0, 0, w * K, h * K);
      t.globalCompositeOperation = 'multiply'; t.fillStyle = o.colour; t.fillRect(0, 0, c.width, c.height);
      t.globalCompositeOperation = 'destination-in'; t.drawImage(img[n], sx, sy, w, h, 0, 0, w * K, h * K);
      tints.set(key, c);
    }
    if (a !== 1) ctx.globalAlpha = a;
    ctx.drawImage(c, x, y, o.dw || w, h);
  } else {
    if (o.filter) ctx.filter = o.filter;
    if (a !== 1) ctx.globalAlpha = a;
    ctx.drawImage(img[n], sx, sy, w, h, x, y, o.dw || w, o.dh || h);
    if (o.filter) ctx.filter = 'none';
  }
  if (a !== 1) ctx.globalAlpha = 1;
}

function number(font, value, x, y, o = {}) {  // left-aligned at x, or right-aligned to end at x
  const s = String(value);
  let px = o.right ? x - font[3] * s.length : x;
  for (const ch of s) {
    const d = ch.charCodeAt(0) - 48;
    if (d >= 0 && d <= 9) raw([font[0], font[1] + font[3] * d, font[2], font[3], font[4]], px, y, o);
    px += font[3];
  }
}
function ammo(n, x, y, colour, o = {}) {     // a weapon's rounds: the count, or the infinite sign
  if (n === Infinity || n < 0) { raw(INFINITY, x + (o.right ? -18 : 0), y, { colour }); return; }
  number(WHITE, Math.min(n, 99), x, y, Object.assign({ colour }, o));
}

// menuchip07: nineteen ranks, 20 pixels a row -- the insignia (x 1..25), then its name from x 30.
// Row 0 二等兵 is two white stripes on green, row 1 一等兵 one: that is what the PSP shows for Lv. 1 and Lv. 2.
const rankRow = r => [7, 0, 1 + 20 * clamp(r | 0, 0, 18), 72, 18];
const rankBadge = r => [7, 0, 1 + 20 * clamp(r | 0, 0, 18), 27, 18];
const unlockLine = l => [8, 40, 3 + 20 * l, 176, 18];                // menuchip08: twelve unlock notices
const dirLine = l => l === 8 ? [11, 2, 161, 149, 18] : [11, 1, 1 + 20 * l, 128, 18];   // menuchip11: eight directions, then "stronger"

const PILL_X = 1, PILL_Y = 30, PLAIN = [30, 1, 1, 17], END = [107, 1, 14, 17];   // a plain column of the pill, and its rounded right end
function tab(which, x, y) {                 // a weapon tab with its title (and GUN's ∞) in the colour the PSP shows
  raw(SPR[which], x, y);                   // the tab is its row of menuchip02, so the title sits 2 pixels down inside it
  raw([2, 15, TAB_Y[which] + 2, 32, 9], x + 15, y + 2, { colour: TINT[which] });
  if (which === 'gun') raw([2, 38, 15, 20, 12], x + 38, y + 15, { colour: TINT.gun });
}

function pill(white) {                       // at (1, 30): end, soldier, [the gauge] / [the need], 獲救！, end
  if (white) {                               // the flash: the white pill of menuchip18 stretched to the same width, the figures in dark
    raw([18, 0, 1, 121, 17], PILL_X, PILL_Y, { dw: 135 });
    raw([18, 2, 19, 9, 13], PILL_X + 13, PILL_Y + 2, { colour: '#202830' });   // its white soldier would vanish on the white pill
    return;
  }
  const x = PILL_X, y = PILL_Y;
  raw([16, 0, 1, 12, 17], x, y);
  raw([16, 12, 1, 11, 17], x + 12, y);
  raw([16, ...PLAIN], x + 23, y, { dw: 27 });
  raw([16, 51, 1, 8, 17], x + 49, y);
  raw([16, ...PLAIN], x + 57, y, { dw: 4 });
  raw([16, 66, 1, 42, 17], x + 79, y);
  raw([16, ...END], x + 120, y);
}

// v: { p, frame, score, best, rank, level, need, thank, hiBlink, danger, rankBanner, chipNotice, ride }
export function drawHud(v) {
  if (illustrated) return art.drawHud(v);
  ctx.clearRect(0, 0, W, H);
  const p = v.p;
  if (!p) return;

  // ---- life: the heart, the frame, the white bar and the orange fill (menuchip00 / 03)
  raw(SPR.hpFrame, 33, 4);
  raw(SPR.heart, 5, 4, { filter: 'hue-rotate(115deg)' });            // blue in the chip, red on the PSP
  const low = p.life > 0 && p.life <= v.danger, ratio = clamp(p.life / Math.max(1, p.maxLife), 0, 1);
  const bx = 35, by = 13, bw = 98;
  raw(SPR.hpWhite, bx, by);
  ctx.save();
  ctx.beginPath(); ctx.rect(bx, by, Math.round(bw * ratio), 6); ctx.clip();
  raw(SPR.hpFill, bx, by + 1, { colour: low ? null : '#f4501c', dw: bw });   // yellow when it is dangerous, red-orange otherwise
  ctx.fillStyle = 'rgba(0,0,0,.5)';
  if (p.maxLife <= 40) for (let i = 1; i < p.maxLife; i++) ctx.fillRect(bx + Math.round(bw * i / p.maxLife), by + 1, 1, 3);
  ctx.restore();

  // ---- the rescued soldiers: the green pill of menuchip16 stretched around its two numbers (the stretch is mine),
  //      pickup flash (menuchip18) and the separate full-gauge bubble (08991a30)
  const pows = v.pows, pulse = pows > 0 ? 0.75 + 0.25 * (0.5 + 0.5 * Math.sin(v.frame * 0.35)) : 1;   // mine: it pulses while some wait on the field
  const white = v.rescueFlash > 0;
  ctx.globalAlpha = pulse;
  pill(white);
  const ink = white ? { colour: '#202830' } : {};
  number(WHITE, p.powGauge, 48, 32, Object.assign({ right: true }, ink)); number(WHITE, v.need, 61, 32, ink);
  ctx.globalAlpha = 1;
  if (v.thankScale > 0) raw(SPR.thank, 1, 49, { dw: SPR.thank[3] * v.thankScale });
  if (p.riding) {                                                   // the robot's battery (menuchip09): mine, the game was never seen riding
    const t = clamp(p.rideTimer / v.ride, 0, 1);                    // under Thank you!! and the notices, so it never covers either
    raw(SPR.battery, 1, 92);
    ctx.save(); ctx.beginPath(); ctx.rect(72, 96, Math.round(157 * t), 9); ctx.clip();
    raw(SPR.batteryFill, 72, 96, { dw: 157, dh: 9 }); ctx.restore();
  }

  // ---- score, best and rank, top right (menuchip17 / 05 / 07)
  raw(SPR.updating, 255, 5);                                       // always there on the PSP
  raw(SPR.score, 318, 4, { colour: '#ffa040' });
  number(ORANGE, v.score, 466, 4, { right: true });
  raw(SPR.star, 467, 3, { filter: 'hue-rotate(-150deg) saturate(1.5)' });
  raw(SPR.best, 316, 28, { colour: '#f0c848' });
  if (!(v.hiBlink > 0 && ((v.hiBlink / 12) | 0) % 2 === 1)) number(ORANGE, v.best, 466, 28, { right: true, colour: '#f0c848' });
  raw(SPR.star, 467, 27, { filter: 'hue-rotate(-130deg) saturate(1.2)' });
  raw(rankBadge(v.rank), 392, 52);                                   // the insignia alone: on the PSP the name is not shown here
  ctx.font = 'bold 11px system-ui, "Microsoft YaHei", sans-serif';   // Lv. n = the rank's level: the PSP shows it, but its own glyphs were not found
  ctx.textBaseline = 'top'; ctx.lineJoin = 'round'; ctx.lineWidth = 2;
  ctx.strokeStyle = 'rgba(20,24,30,.9)'; ctx.fillStyle = '#fff';
  ctx.strokeText('Lv.', 429, 56); ctx.fillText('Lv.', 429, 56);
  number(WHITE, v.level, 429 + Math.ceil(ctx.measureText('Lv.').width) + 3, 54);

  // ---- the weapons, bottom right (menuchip02), only the ones in use; their counts in the tab's own colour
  if (p.riding) {
    const k = p.robotKind;
    if (k === 4) raw(SPR.punch, 417, 216);
    else if (k === 0 || k === 3) raw(SPR.missile, 417, 217);
    else raw(SPR.baz6, 417, 216);
  } else {
    // BOM / GUN / MINE are where the PSP has them; where BAZ would go is my guess. A count ends 52 pixels into its tab
    if (p.lv.grenade > 0) { tab('bom', 395, 188); ammo(p.infinite ? Infinity : p.ammo.grenade, 447, 199, TINT.bom, { right: true }); }
    tab('gun', 417, 217);
    if (p.lv.mine > 0) { tab('mine', 368, 239); ammo(p.infinite ? Infinity : p.ammo.mine, 420, 250, TINT.mine, { right: true }); }
    if (p.lv.bazooka > 0) { tab('baz', 346, 210); ammo(p.infinite ? Infinity : p.ammo.bazooka, 398, 221, TINT.baz, { right: true }); }
  }

  // ---- notices
  if (v.chipNotice) {                                              // enemy reinforcements (menuchip11): the place is mine
    const s = dirLine(v.chipNotice.line);
    raw(s, Math.round(240 - s[3] / 2), 62, { alpha: Math.min(1, v.chipNotice.timer / 15) });
  }
  const b = v.rankBanner;
  if (b) {                                                         // rank up: 階級晉升！! is a chip, the name is the rank's own row
    const a = Math.min(1, b.timer / 10, (b.max - b.timer + 1) / 10);
    const lift = Math.min(150, Math.max(0, b.lines.length - 2) * 20);   // mine: a third unlock line or more lifts the whole banner (never seen on the PSP)
    raw(SPR.rankUp, 177, 207 - lift, { alpha: a });
    raw(rankRow(b.rank), 257, 208 - lift, { alpha: a });
    b.lines.forEach((l, i) => raw(unlockLine(l), 165, 233 + 20 * i - lift, { alpha: a }));
  }
}
