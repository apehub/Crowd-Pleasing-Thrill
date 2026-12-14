// Floating enamel gauges. Logical units scale with the short side; corners anchor to the viewport,
// not a letterboxed PSP rectangle. No image loads, including the lock marker used by main.js.
import { clamp } from './common.js';

export const RETICLE = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <defs><path id="ticks" d="M13 21v-8h8m22 0h8v8m0 22v8h-8m-22 0h-8v-8M32 6v10m0 32v10M6 32h10m32 0h10"/></defs>
  <g stroke-linecap="round" stroke-linejoin="round" fill="none">
    <use href="#ticks" stroke="#102c43" stroke-width="6"/><use href="#ticks" stroke="#ffca38" stroke-width="3"/>
    <circle cx="32" cy="32" r="2.6" fill="#fff8dd" stroke="#102c43" stroke-width="1.6"/>
  </g></svg>`);

const ink = '#102c43', cream = '#fff9e4', mint = '#70f6cd', gold = '#ffca38', red = '#ff6258';
const ranks = ['二等兵','一等兵','上等兵','下士','中士','上士','少尉','中尉','上尉','少校','中校','上校','少將','中將','上將','元帥','粗魯暴漢','傳說男子漢','破壞神'];
const unlocks = ['手榴弹 Lv.1','地雷 Lv.1','火箭筒 Lv.1','机枪 Lv.2','手榴弹 Lv.2','地雷 Lv.2','火箭筒 Lv.2','弹药无限','攻击力提升','弹药无限','生命上限 +1','生命上限 +3'];
// Spawner.refill buckets are N, E, W, S, NE, NW, SE, SW (not clockwise).
const bearings = [0, 2, -2, 4, 1, -1, 3, -3];
const paths = new Map();
let canvas, ctx, width, height, observer;

export async function initHud(el) {
  canvas = el;
  ctx = el.getContext('2d');
  observer?.disconnect();
  observer = new ResizeObserver(fitHud);
  observer.observe(el.parentElement);
  addEventListener('resize', fitHud); // also catches DPR changes without a change in CSS dimensions
  fitHud();
}

export function fitHud() {
  if (!canvas) return;
  const {width:w, height:h} = canvas.parentElement.getBoundingClientRect();
  if (!w || !h) return; // display:none until syncPanels enters intro
  const scale = Math.min(w / 499, Math.max(.55, h / 420), clamp(Math.min(w / 1150, h / 655), .78, 1.85));
  const dpr = Math.min(devicePixelRatio || 1, 2, 2880 / w, 1800 / h);
  width = w / scale;
  height = h / scale;
  const px = Math.round(w * dpr), py = Math.round(h * dpr);
  if (px !== canvas.width || py !== canvas.height) {
    canvas.width = px;
    canvas.height = py;
  }
  ctx.setTransform(px / width, 0, 0, py / height, 0, 0);
  ctx.lineCap = ctx.lineJoin = 'round';
  ctx.textBaseline = 'middle';
}

function shape(path, fill, outline, weight = 2.5) {
  if (fill) { ctx.fillStyle = fill; ctx.fill(path); }
  if (outline) { ctx.strokeStyle = outline; ctx.lineWidth = weight; ctx.stroke(path); }
}
function inked(d, fill, outline, weight) {
  if (!paths.has(d)) paths.set(d, new Path2D(d));
  shape(paths.get(d), fill, outline, weight);
}
function pill(x, y, w, h, r, color, outline, weight) {
  const p = new Path2D();
  p.roundRect(x,y,w,h,r);
  shape(p, color, outline, weight);
}
function dot(x, y, r, color, outline, weight) {
  const p = new Path2D();
  p.arc(x,y,r,0,Math.PI * 2);
  shape(p, color, outline, weight);
}
function print(value, x, y, size, color = cream, align = 'left', limit = 400) {
  ctx.font = `900 ${size}px "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif`;
  ctx.textAlign = align;
  ctx.fillStyle = color;
  ctx.fillText(value, x, y, limit);
}
function star(x, y, s, color = gold) {
  ctx.save(); ctx.translate(x,y); ctx.scale(s,s);
  inked('M0-13 4-5 14-4 7 3 9 12 0 8-9 12-7 3-14-4-4-5Z',color,ink,2);
  inked('M0-10 0 0-9-3-3-4Z',cream);
  ctx.restore();
}
function meter(x, y, length, amount, color, count) {
  ctx.save(); ctx.translate(x,y); ctx.transform(1,0,-.15,1,0,0);
  pill(0,0,length,15,3,'#37536b');
  const fill = length * clamp(amount,0,1);
  if (fill > 0) {
    pill(0,0,fill,15,3,color);
    pill(0,1,fill,4,2,'#fff7');
  }
  ctx.fillStyle = '#0b304688';
  for (let i=1; i<count; i++) ctx.fillRect(length*i/count,0,1.25,15);
  ctx.restore();
}

function vitalSigns(v) {
  const p = v.p, danger = p.life > 0 && p.life <= v.danger, flash = v.rescueFlash > 0;
  ctx.save(); ctx.translate(15,14);
  inked('M25 3H224Q232 3 230 11L223 49Q222 55 216 55H21Z',ink,ink,4);
  inked('M22 0H223Q232 0 230 8L224 45Q223 52 215 52H20Z',ink,cream,2);
  print(danger ? '危 险' : '生命  HP',59,15,14,danger ? red : mint);
  print(`${p.life} / ${p.maxLife}`,216,15,18,cream,'right',90);
  meter(58,29,154,p.life/Math.max(p.maxLife,1),danger ? red : mint,Math.min(p.maxLife,40));
  const pulse = .5 + .5*Math.sin(v.frame * .35);
  dot(25,29,29,ink,ink,3);
  dot(25,26,27,danger ? '#ffcc65' : cream,ink,3);
  ctx.save(); ctx.translate(25,27);
  if (danger) ctx.scale(1 + .16*pulse, 1 + .16*pulse);
  inked('M0 16C-4 13-17 4-17-5C-17-15-5-18 0-10C7-19 18-15 18-5Q18 4 0 16Z',red,ink,3);
  inked('M-13-5Q-13-10-9-10',null,cream,3);
  ctx.restore();

  // Helmet and a two-eyed visor mark the rescue counter.
  ctx.translate(5,63);
  const tone = flash ? ink : cream;
  pill(0,0,156,32,15,flash ? cream : ink,ink,3);
  dot(15,16,15,mint,ink,2);
  inked('M5 17Q5 6 15 6T25 17L27 19H3Z',gold,ink,2);
  pill(7,17,16,9,4,ink);
  dot(12,21,1.65,mint); dot(18,21,1.65,mint);
  print('救援',36,15,14,tone);
  print(`${p.powGauge} / ${v.need}`,131,15,17,tone,'right',58);
  dot(144,16,4,v.pows && pulse > .42 ? gold : '#52807f');
  if (v.pows) {
    ctx.save(); ctx.globalAlpha = pulse;
    dot(144,16,7,null,gold,1.4); ctx.restore();
  }
  if (v.thank > 0) {
    ctx.save(); ctx.translate(16,38); ctx.rotate(-.05);
    ctx.scale(v.thankScale, 1);
    inked('M0 0H14L19-7 29 0H119L113 25H-5Z',gold,ink,2);
    print('谢谢你！',57,13,16,ink,'center'); ctx.restore();
  }
  if (p.riding) {
    const ratio = p.rideTimer / Math.max(v.ride,1);
    ctx.translate(0,v.thank ? 70 : 40);
    pill(0,0,200,30,9,ink,cream,1.6);
    inked('M15 3 5 17H13L11 27 24 12H16L19 3Z',gold);
    print('电量',27,15,13);
    meter(62,8,128,ratio,ratio < .2 ? red : gold,10);
  }
  ctx.restore();
}

function scoreboard(v) {
  ctx.save(); ctx.translate(width-225,14);
  inked('M15 1H204Q213 1 211 12L204 64Q203 72 195 72H5Q-3 72-1 63L6 10Q7 1 15 1Z',ink,ink,5);
  inked('M15 0H204Q213 0 211 10L208 40H2L6 9Q7 0 15 0Z',gold,ink,2);
  inked('M14 4H198',null,'#ffe892',3);
  star(23,21,.92);
  print('得分',41,22,15,ink);
  print(v.score.toLocaleString(),196,20,28,ink,'right',116);
  const beat = v.hiBlink > 0 && Math.floor(v.hiBlink/12)%2;
  print('最高',15,56,14,mint);
  print(v.best.toLocaleString(),192,55,19,beat ? gold : cream,'right',101);
  if (beat) print('NEW!',56,55,14,gold);
  else {
    print('更新中',50,56,11,'#bfd7dc');
    ctx.save(); ctx.translate(86 + (v.frame % 24 < 12 ? 0 : 2),56);
    inked('M0-4 6 0 0 4Z',mint); ctx.restore();
  }
  ctx.translate(53,81);
  pill(10,0,138,32,9,cream,ink,3);
  print('Lv.' + v.level,30,15,15,ink,'left',43);
  print(ranks[v.rank],138,15,14,ink,'right',63);
  const badge = [mint,'#7fd8fe','#aab9ff','#fb9580',gold,cream,'#ff91d7'][Math.floor(v.rank/3)];
  inked('M-6-2 11-6 28-2 25 23 11 35-4 23Z',ink,cream,2);
  star(11,7,.62,badge);
  for (let i=0; i<=v.rank%3; i++) {
    ctx.translate(0,4.5);
    inked('M3 10 11 14 19 10',null,badge,2.6);
  }
  ctx.restore();
}

// Equipment stamps are abstract silhouettes; each is paired with a keyboard cap and a count.
const gear = {
  gun: ['J','机枪',red,'M-10-7H5L12-5V1H0L-3 9H-10L-7 1H-11Z'],
  grenade: ['U','手榴弹',mint,'M-3-7V-11H5L9-7M-7-6Q0-9 6-6L9 3 5 10H-5L-9 3Z'],
  mine: ['I','地雷','#7cdaff','M-11 5-9 0-4-3V-6H4V-3L10 0 12 5 8 9H-8Z'],
  bazooka: ['K','火箭筒','#d4b6ff','M-12-8-8-5H7L12-8V6L7 3H-2L-4 9H-8L-7 3-12 6Z'],
  robot: ['J','机器人',gold,'M-3-7 0-12 3-7 9-5 11 6 6 10H-6L-11 6-9-5Z'],
};
function stamp(kind, x, y, count, name) {
  const [key,label,color,d] = gear[kind];
  ctx.save(); ctx.translate(x,y);
  inked('M-2 3Q-1-3 6-3H112Q120-3 119 5L114 44Q113 50 107 50H0Q-8 50-7 42Z',ink,cream,2);
  inked('M1 3H31L25 44H-4Z',color);
  print(key,13,23,23,ink,'center');
  print(name || label,38,11,14,color,'left',72);
  print(count,105,33,count === '∞' ? 30 : 22,count === 0 ? red : cream,'right',40);
  ctx.translate(47,32); ctx.rotate(-.2);
  inked(d,color,ink,1.8);
  if (kind === 'robot') pill(-7,-3,14,6,3,ink);
  else if (kind === 'grenade') inked('M-7 1H7M0-6V9',null,ink,1.6);
  else inked('M-6-2H1',null,cream,2);
  ctx.restore();
}
function equipment(p) {
  const x = width - 135, y = height - 66;
  if (p.riding) {
    const label = ['追踪导弹','六连发','六连发','追踪导弹','铁拳'][p.robotKind];
    stamp('robot',x,y,'∞',label);
    return;
  }
  stamp('gun',x,y,'∞');
  for (const kind of ['grenade','mine','bazooka']) {
    if (!(p.lv[kind] > 0)) continue;
    const n = p.ammo[kind];
    stamp(kind,x - (kind === 'grenade' ? 0 : 134),y - (kind === 'bazooka' ? 0 : 60),p.infinite || n < 0 || n === Infinity ? '∞' : Math.min(n,99));
  }
}

function reinforcement(n) {
  const stronger = n.line === 8;
  ctx.save(); ctx.globalAlpha = Math.min(1,n.timer / 15);
  ctx.translate(width/2, width < 670 ? 152 : 116);
  pill(-88,-15,176,30,12,ink,gold,2);
  print(stronger ? '敌军增援变强了！' : '敌军增援抵达',13,0,16,cream,'center');
  ctx.translate(-69,0);
  dot(0,0,12,gold);
  if (stronger) print('!',0,-1,20,ink,'center');
  else {
    ctx.rotate(bearings[n.line]*Math.PI/4);
    inked('M0-9 8 6 0 3-8 6Z', ink);
  }
  ctx.restore();
}
function promotion(b) {
  const a = Math.min(1,b.timer/10,(b.max-b.timer+1)/10);
  const small = width < 860;
  const cols = b.lines.length > 1 ? 2 : 1, rows = Math.ceil(b.lines.length / cols);
  ctx.save(); ctx.globalAlpha = a;
  // Stack all the unlocks in the same ribbon; don't move a long list through the centre of play.
  const s = small ? Math.min(.88,(width-298)/274) : 1;
  ctx.translate(small ? 145*s : width/2, height - (small ? 88 : 53) - s*rows*24 + 12*(1-a));
  ctx.scale(s,s);
  if (rows) pill(-127,5,254,rows*24+15,10,ink);
  inked('M-125-18H136L123 16H-136Z',gold,ink,3);
  star(-110,-3,1.3);
  print('军衔晋升',-84,-1,19,ink);
  print(ranks[b.rank],111,-1,20,ink,'right',105);
  b.lines.forEach((l,i) => print(unlocks[l], cols === 1 ? 0 : (i%2 ? 62 : -62),30+24*Math.floor(i/cols),15,mint,'center',116));
  ctx.restore();
}

export function drawHud(v) {
  if (!width || !height) return;
  ctx.clearRect(0,0,width,height);
  if (!v.p) return;
  vitalSigns(v);
  scoreboard(v);
  equipment(v.p);
  if (v.chipNotice) reinforcement(v.chipNotice);
  if (v.rankBanner) promotion(v.rankBanner);
}
