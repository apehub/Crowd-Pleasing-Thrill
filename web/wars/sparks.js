// Illustrated FX. The atlas is painted once, in sRGB; no texture URLs or random state.
import * as T from 'three';

const ink = '#28344d', honey = '#ffb43b', lemon = '#ffe568', cream = '#fff5d4', hot = '#ff6a30';
const circle = Math.PI * 2;
function paper(w, h) {
  const canvas = document.createElement('canvas');
  canvas.width = w; canvas.height = h;
  return canvas.getContext('2d');
}
function texture(c) {
  const t = new T.CanvasTexture(c.canvas);
  t.colorSpace = T.SRGBColorSpace;
  return t;
}
function polygon(c, colour, points, outline, width) {
  c.beginPath();
  for (let i = 0; i < points.length; i += 2) c.lineTo(points[i], points[i + 1]);
  c.closePath();
  if (outline) { c.strokeStyle = outline; c.lineWidth = width; c.stroke(); }
  c.fillStyle = colour; c.fill();
}
function dot(c, colour, x, y, r) {
  c.fillStyle = colour; c.beginPath(); c.arc(x, y, r, 0, circle); c.fill();
}
function glint(c, x, y, r, fill = lemon, edge = honey) {
  c.save(); c.translate(x, y); c.scale(r, r);
  polygon(c, fill, [0,-1, .18,-.2, .81,0, .18,.18, 0,1, -.17,.19, -.8,0, -.17,-.2], edge, .115);
  polygon(c, '#fff', [0,-.67, .085,-.1, .52,0, .08,.09, 0,.67, -.09,.09, -.52,0, -.09,-.1]);
  c.restore();
}
function burst(c, teeth, size, inner, colour, edge, width) {
  const pts = [];
  for (let i = 0; i < teeth * 2; i++) {
    const a = i * Math.PI / teeth, r = i % 2 ? inner : size * (1 - .28 * Math.sin(i * 7.4) ** 2);
    pts.push(Math.cos(a) * r, Math.sin(a) * r);
  }
  polygon(c, colour, pts, edge, width);
}
function scatter(c, n, start, width, fill, edge) {
  c.save();
  for (let k = 0; k < n; k++) {
    c.rotate(circle / n);
    const y = start + 6 * Math.sin(k * 1.8), end = 80 + 8 * Math.cos(k * 3.5);
    polygon(c, fill, [0,y, width,end-12, width-3,end, -width,end-13], edge, 3);
  }
  c.restore();
}
function arcs(c, colour, r, weight, n) {
  c.save(); c.strokeStyle = colour; c.lineCap = 'round';
  for (let i = 0; i < n; i++) {
    c.rotate(circle / n); c.lineWidth = weight * (i % 2 ? .52 : 1);
    c.beginPath(); c.arc(0, 0, r + 3 * Math.sin(i * 7), 0, circle * .77 / n); c.stroke();
  }
  c.restore();
}
function flare(c, phase) {
  c.rotate(phase * .27);
  if (phase < 3) {
    burst(c, 9, 83, 28 - phase * 5, hot, '#b64432', 4);
    burst(c, 9, 74, 23 - phase * 5, lemon);
    c.rotate(.25); burst(c, 6, 58, 15 - phase * 4, '#fffef1');
  }
  if (phase > 0) scatter(c, 7, 25 + phase * 10, 7 - phase, cream, honey);
}
function streak(c, ally) {
  const colour = ally ? '#20d7c8' : '#ff4646', edge = ally ? '#095775' : '#962746';
  polygon(c, colour, [-88,0, 41,-30, 69,-28, 86,-8, 86,8, 69,28, 41,30], edge, 7);
  polygon(c, ally ? lemon : '#ffab47', [-63,0, 46,-19, 66,-17, 78,0, 66,17, 46,19]);
  polygon(c, '#fffdf1', [-28,0, 51,-11, 66,-8, 71,0, 65,8, 51,11]);
  for (const s of [-1,1]) polygon(c, colour, [-80,27*s, -5,27*s, -20,36*s]);
}

// Cells 0–7: stars, chips, rings and embers; 8–11: flash; 12–13: tracers;
// 14: the air burst; 15: its broken wave travelling along the ground.
let atlas;
function sheet() {
  if (atlas) return atlas;
  const c = paper(768, 768);
  for (let i = 0; i < 16; i++) {
    c.save(); c.translate(96 + i % 4 * 192, 96 + Math.floor(i / 4) * 192);
    c.lineJoin = 'round';
    switch (i) {
      case 0: glint(c, 0, 0, 84); glint(c, 42,-43, 16, cream); break;
      case 1: scatter(c, 6, 45, 9, lemon, hot); break;
      case 2: burst(c, 7, 87, 25, honey, ink, 5); burst(c, 7, 72, 20, cream); glint(c, 0,0, 40); break;
      case 3: glint(c,-27,15,47); glint(c,26,-36,32, cream); dot(c, hot, 36,27,8); break;
      case 4: polygon(c, hot, [-31,25, -8,-61, 9,-40, 25,-75, 37,19, 18,48, -11,55]); glint(c,3,10,42); break;
      case 5: arcs(c,honey,75,8,4); arcs(c,cream,69,4,3); break;
      case 6: arcs(c,'#26c4ba',73,8,6); glint(c,50,-46,29,cream,'#4cebdf'); break;
      case 7: scatter(c, 10, 58, 5, cream, '#df8539'); break;
      case 8: case 9: case 10: case 11: flare(c, i - 8); break;
      case 12: case 13: streak(c, i === 12); break;
      case 14:
        burst(c, 11, 87, 36, hot, ink, 5); burst(c, 11, 78, 30, honey);
        c.rotate(.18); burst(c, 8, 62, 27, lemon); burst(c, 8, 50, 19, '#fffde6');
        glint(c, 41,-51,24, cream); glint(c,-53,26,16); break;
      case 15: arcs(c,hot,80,5,6); arcs(c,lemon,76,6,5); arcs(c,cream,71,3,3); break;
    }
    c.restore();
  }
  atlas = texture(c);
  return atlas;
}

// A single convex-ish puffy shell instead of layers of translucent spheres.
// Pinch the silhouette in five places; the front cap is warm, the underside slate.
function cloud() {
  const geo = new T.IcosahedronGeometry(.5, 3), p = geo.attributes.position;
  const rgb = [], col = new T.Color(), low = new T.Color(0x7889a4), high = new T.Color(0xfff4d9);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i), a = Math.atan2(y, x);
    const k = 1 + (.125 * Math.sin(5*a) + .07 * Math.sin(3*a+1)) * (1 - 4*z*z);
    p.setXYZ(i, x*k, y*k, z*.64);
    const light = T.MathUtils.clamp(.37 + y - .5*x + .65*z, 0, 1);
    col.copy(low).lerp(high, Math.round(light * 5) / 5).toArray(rgb, i * 3);
  }
  geo.setAttribute('color', new T.Float32BufferAttribute(rgb, 3));
  return geo;
}

// One draw per layer. Opacity and UV offset belong to the instance, not the
// material or a geometry shared across different pools. CanvasTexture flips Y.
export class PaintBatch {
  constructor(scene, capacity, order, smoke = false) {
    const geo = smoke ? cloud() : new T.PlaneGeometry(1, 1);
    const mat = new T.MeshBasicMaterial({ map: smoke ? null : sheet(), vertexColors: smoke, transparent: true, depthWrite: false });
    mat.customProgramCacheKey = () => smoke ? 'cloud-cap' : 'paint-cells';
    mat.onBeforeCompile = shader => {
      const varying = 'varying float vPaintAlpha;\n';
      const cell = smoke ? 'vPaintAlpha = paint.z * smoothstep(0.0, 0.16, position.z);'
        : 'vPaintAlpha = paint.z; vMapUv = (vMapUv + paint.xy) * 0.25;';
      shader.vertexShader = varying + 'attribute vec3 paint;\n' + shader.vertexShader.replace('#include <uv_vertex>', '#include <uv_vertex>\n' + cell);
      shader.fragmentShader = varying + shader.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n diffuseColor.a *= vPaintAlpha;');
    };
    this.paint = new T.InstancedBufferAttribute(new Float32Array(capacity * 3), 3).setUsage(T.DynamicDrawUsage);
    geo.setAttribute('paint', this.paint);
    const mesh = this.mesh = new T.InstancedMesh(geo, mat, capacity);
    mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
    mesh.frustumCulled = false; mesh.renderOrder = order; mesh.count = 0;
    scene.add(mesh);
  }
  put(matrix, cell, opacity) {
    const i = this.mesh.count++;
    this.mesh.setMatrixAt(i, matrix);
    this.paint.setXYZ(i, cell % 4, 3 - Math.floor(cell / 4), opacity);
  }
  finish() {
    const count = this.mesh.count;
    if (!count) return;
    for (const attr of [this.mesh.instanceMatrix, this.paint]) {
      attr.clearUpdateRanges(); attr.addUpdateRange(0, count * attr.itemSize); attr.needsUpdate = true;
    }
  }
}

// Scuffed ink stamps: offset scalloped crater, broken teeth, screen-tone dots.
export function printMark(type) {
  const c = paper(256,256);
  c.translate(128,128); c.rotate(type * .86); c.lineJoin = 'round';
  c.globalAlpha = .32; burst(c, 13 + type, 118, 46, '#503748');
  c.globalAlpha = .55; burst(c, 13 + type, 87, 35, ink);
  c.globalAlpha = .4; arcs(c, '#ffe3a6', 46, 3, 5);
  c.globalAlpha = .65; arcs(c, ink, 68, 4, 7);
  for (let i = 0; i < 16; i++) {
    c.rotate(2.4); const x = 85 + i % 4 * 8;
    dot(c, ink, x, 0, 2 + i % 4); dot(c, ink, x+7, 6, 1.6);
  }
  return texture(c);
}

export function scoreCard(c, text, tint) {
  c.clearRect(0,0,384,96); c.save(); c.translate(192,48); c.transform(1,0,-.14,1,0,0);
  c.font = '1000 72px "Arial Black", system-ui, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle';
  const label = /^\d+$/.test(text) ? '+' + text : text, w = c.measureText(label).width;
  c.scale(Math.min(1, 294 / w), 1);
  c.strokeStyle = ink; c.lineJoin = 'round'; c.lineWidth = 14; c.strokeText(label,0,4); c.strokeText(label,0,-1);
  const fill = c.createLinearGradient(0,-30,0,25);
  fill.addColorStop(0,'#fffbed'); fill.addColorStop(.48,tint); fill.addColorStop(1,tint);
  c.fillStyle = fill; c.fillText(label,0,-1);
  glint(c, w/2+20, -20, 18, lemon, ink); glint(c, -w/2-14, 21, 10, cream, ink);
  c.restore();
}
