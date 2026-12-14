// 立體模型大作戰 (wars) -- renderer, the PSP's vertex lighting, model loading, the follow camera and sound
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { DT, FPS, G, row, url, clamp, illustrated } from './common.js';

export const CAM = {};                                   // camera.csv, read by initRender
export const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = illustrated ? THREE.SRGBColorSpace : THREE.LinearSRGBColorSpace;
renderer.domElement.id = 'view';
document.getElementById('view').replaceWith(renderer.domElement);
export const scene = new THREE.Scene();
scene.background = new THREE.Color().setRGB(0x1c / 255, 0x21 / 255, 0x28 / 255);
export const camera = new THREE.PerspectiveCamera(23, innerWidth / innerHeight || 16/9, 5, 300);

// A background preview tab can start at 0 × 0 and miss its first resize.
function fitView() {
  if (!innerWidth || !innerHeight) return;
  renderer.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}

let LIT = null;
// fcn.088910bc / fcn.08890ed8 at the start hour, in the game's axes: ordinary radians (fcn.08826ec4 multiplies by 2/pi only for VFPU vrot.q
// quarter-turns). a = azimuth (30 deg), b = latitude (60 deg), c = (hour - 12) / 12 * pi / (1 + horizon) (16.67 deg at 14:00); the light travels
// along the reversed third row of Ry(c) * Rx(b) * Ry(a): (−0.4879, +0.8296, −0.2714) -> toward the sun in web (-x,-y,z): (−0.4879, +0.8296, +0.2714)
export function initRender() {
  const c = t => row('camera', t), l = t => row('light', t);
  Object.assign(CAM, { y: c('カメラ座標Y')[0], z: c('カメラ座標Z')[0], fov: c('横画角')[0], wide: c('広い版横画角')[0], narrow: c('狭い版横画角')[0],
                       near: c('ニアクリップ')[0], far: c('ファークリップ')[0], slack: c('遊び領域の割合')[0] });
  camera.near = CAM.near; camera.far = CAM.far;
  if (illustrated) {
    scene.background.set(0xc6e7eb);
    scene.fog = new THREE.Fog(0xc6e7eb, 49, 128);
    const key = new THREE.DirectionalLight(0xffeedc, 2.1);
    key.position.set(-3, 6, 3);
    const rim = new THREE.DirectionalLight(0xc0e6ff, 0.67);
    rim.position.set(4, 3, -5);
    scene.add(new THREE.HemisphereLight(0xf5faff, 0xffdac0, 1.65), key, rim);
  }
  const a = l('正午の太陽方角')[0] * DEG, b = l('緯度')[0] * DEG, hour = row('game', '開始時刻')[0], h = ((hour - 12) / 12 * Math.PI) / (1 + l('地平線率')[0]);
  const sun = new THREE.Vector3(-(Math.sin(h) * Math.cos(a) + Math.cos(h) * Math.cos(b) * Math.sin(a)), Math.cos(h) * Math.sin(b),
                                Math.sin(h) * Math.sin(a) - Math.cos(h) * Math.cos(b) * Math.cos(a)).negate();   // turned around: this points at the sun
  sun.set(-sun.x, -sun.y, sun.z);                        // to the page's frame (+Y up, X mirrored)
  const amb = l('環境光昼')[0];
  LIT = { uAmbient: { value: new THREE.Color().setRGB(amb, amb, amb) }, uSunDir: { value: sun.normalize() }, uSunColor: { value: new THREE.Color(...l('平行０昼')) } };
  fitView();
  addEventListener('resize', fitView);
  addEventListener('visibilitychange', fitView);
}
const DEG = Math.PI / 180;

// The PSP's GPU lights a model at its vertices only and knows no gamma: a texture is used exactly as stored, multiplied by
// ambient + directional * max(n . l, 0) and cut off at 1.0 (light.csv at 14:00). three.js lights per pixel and in linear space, so every
// material on this page is unlit and does that product itself, at the vertices (lightHere).
export function lightHere(m) {
  m.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, LIT);
    sh.vertexShader = 'uniform vec3 uAmbient, uSunDir, uSunColor;\nvarying vec3 vLight;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      vec3 litN = normal;
      #ifdef USE_SKINNING
        litN = mat3(bindMatrixInverse * (boneMatX * skinWeight.x + boneMatY * skinWeight.y + boneMatZ * skinWeight.z + boneMatW * skinWeight.w) * bindMatrix) * litN;
      #endif
      vLight = min(uAmbient + uSunColor * max(dot(normalize(mat3(modelMatrix) * litN), uSunDir), 0.0), vec3(1.0));`);
    sh.fragmentShader = 'varying vec3 vLight;\n' + sh.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\n\tdiffuseColor.rgb *= vLight;');
  };
  m.customProgramCacheKey = () => 'psp-lit';
  return m;
}
export function makeMat(src) {                // a glTF material -> the page's material for it; the alpha reference of the material's name becomes alphaTest
  if (src.map) src.map.colorSpace = THREE.NoColorSpace;
  const n = /aref([0-9a-f]+)/i.exec(src.name || ''), aref = n && parseInt(n[1], 16) > 0 ? parseInt(n[1], 16) / 65535 : src.alphaTest;
  return lightHere(new THREE.MeshBasicMaterial({ name: src.name, map: src.map, color: src.color, vertexColors: src.vertexColors, transparent: src.transparent,
                                                 opacity: src.opacity, alphaTest: aref, side: src.side, depthWrite: src.depthWrite }));
}
export function tidy(root) {                  // every mesh gets its own PSP-lit material (instances tint and flash on their own)
  root.traverse(o => {
    if (!o.isMesh) return;
    o.frustumCulled = false;
    o.material = Array.isArray(o.material) ? o.material.map(makeMat) : makeMat(o.material);
  });
}
export const texLoader = new THREE.TextureLoader(), texCache = new Map();
export const loadTex = path => {              // a PNG of assets_png, as stored (no colour space conversion)
  if (!texCache.has(path)) texCache.set(path, texLoader.loadAsync(url(path)).then(t => { t.colorSpace = THREE.NoColorSpace; t.flipY = false; return t; }));
  return texCache.get(path);
};
export const PNG = 'assets_png/wars/010_game.xb/data/wars/';
export const PNG10 = 'assets_png/wars/012_game.xb10/data/wars/';   // zh-TW localized archive (pow / menu sprites)
const loader = new GLTFLoader(), glbCache = new Map();
// Only the logical rig is used in the illustrated edition. Keep transforms, clip lengths and
// the original inverse bind matrices (the player reads them), without decoding old art.
if (illustrated) loader.register(parser => ({
  name: 'WarsMotionOnly',
  createNodeMesh(index) {
    const node = parser.json.nodes[index];
    if (node.mesh === undefined) return null;
    if (node.skin === undefined) return Promise.resolve(new THREE.Object3D());
    const carrier = new THREE.SkinnedMesh();
    carrier.visible = false;
    return Promise.resolve(carrier);
  },
}));
export const loadGLB = path => {              // web/data/models/*.glb; every copy is built from one loaded file
  if (!glbCache.has(path)) glbCache.set(path, loader.loadAsync(url(path)));
  return glbCache.get(path);
};

const short = c => c.name.split('/').pop();                // the clip names in the exported files carry their motion path
// three r170 hands a cloned skinned mesh the source's skeleton, so its skin would follow the original file's bones and never this copy's
// animation: bind it to the copy's own bones (SkeletonUtils does the same with uuid maps)
export function cloneRigged(gltf) {
  const obj = gltf.scene.clone(true), src = [], dst = [];
  gltf.scene.traverse(o => src.push(o)); obj.traverse(o => dst.push(o));
  const own = new Map(src.map((o, i) => [o, dst[i]]));
  obj.traverse(o => {
    if (!o.isSkinnedMesh) return;
    const s = o.skeleton;
    o.bind(new THREE.Skeleton(s.bones.map(b => own.get(b)), s.boneInverses.map(m => m.clone())), o.bindMatrix);
  });
  return obj;
}
// one placed model with its clips; `once` names the clips that play a single time and hold their last pose
export class Actor {
  constructor(gltf, { once = [] } = {}) {
    this.obj = cloneRigged(gltf); tidy(this.obj);
    this.skin = null;
    this.obj.traverse(o => { if (o.isSkinnedMesh) this.skin = o; });     // its skeleton holds the bind-pose matrices
    this.mixer = new THREE.AnimationMixer(this.obj);
    this.actions = {};
    for (const c of gltf.animations) {
      const a = this.mixer.clipAction(c, this.obj);
      if (once.includes(short(c))) { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = true; }
      this.actions[short(c)] = a;
    }
    this.current = null; this.rate = 1; this.mats = [];
    this.obj.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) { m.userData.base = m.color.clone(); this.mats.push(m); } });
    this.tint = new THREE.Color(1, 1, 1);
  }
  play(name, fade = 4 * DT) {
    const next = this.actions[name];
    if (!next || this.current === name) return;
    if (fade > 0 && this.current) {
      next.reset().fadeIn(fade).play(); this.actions[this.current].fadeOut(fade);
    } else {
      if (this.current) this.actions[this.current].stop();
      next.reset().play();
    }
    this.current = name;
  }
  get action() { return this.current ? this.actions[this.current] : null; }
  get time() { const a = this.action; return a ? a.time : 0; }                 // seconds
  get frame() { return this.time * FPS; }
  get length() { const a = this.action; return a ? a.getClip().duration : 0; }
  get ended() { const a = this.action; return !a || a.loop === THREE.LoopOnce && a.time >= a.getClip().duration - 1e-4; }
  update() { this.mixer.update(DT * this.rate); this.paintTick?.(this); }
  setTint(c) { this.tint.copy(c); for (const m of this.mats) m.color.copy(m.userData.base).multiply(c); }
}

// ---------- camera (fcn.08975db0 / fcn.089757d8, in the page's frame: the game's (0, -15, 15) offset is (0, 15, 15) here) ----------
const V1 = new THREE.Vector3(), V2 = new THREE.Vector3();
export class Camwork {
  constructor() { this.pos = new THREE.Vector3(); this.look = new THREE.Vector3(); this.target = null; this.step = 0; this.stepTarget = 0; this.destFov = 40; this.fov = 40; }
  reset(t) { this.target = t; this.pos.copy(t).add(V2.set(0, -CAM.y, CAM.z)); this.look.copy(t); this.step = this.stepTarget = 0; this.fov = CAM.fov; }
  narrow() { this.stepTarget = 30; this.destFov = CAM.narrow; }        // fcn.08975660: the stage intro
  wide() { this.stepTarget = 30; this.destFov = CAM.wide; }            // fcn.08975658: riding the robot
  normal() { this.stepTarget = 0; }                                     // fcn.08975668
  update() {
    if (this.target) {
      const len = this.pos.distanceTo(this.look), vfov = 2 * Math.atan(Math.tan(this.fov * Math.PI / 360) * 0.5625);   // the PSP screen is 480 x 272
      const hw = len * Math.tan(this.fov * Math.PI / 360) * CAM.slack, hh = len * Math.tan(vfov / 2) * CAM.slack * Math.SQRT2;
      const d = V1.copy(this.target).sub(this.look);
      const ox = d.x < -hw ? d.x + hw : d.x > hw ? d.x - hw : 0, oy = d.y < -hh ? d.y + hh : d.y > hh ? d.y - hh : 0;
      this.pos.add(V2.set(ox, oy, d.z)); this.look.add(V2);             // a pure translation: the view direction never changes
    }
    if (this.step !== this.stepTarget) { this.step += Math.sign(this.stepTarget - this.step); this.fov = CAM.fov + this.step / 30 * (this.destFov - CAM.fov); }
  }
}
export const cam = new Camwork();
let free = false;
export const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true; controls.enabled = false;
export function setCamera(v) {
  free = v; controls.enabled = v;
  camera.near = v ? 0.3 : CAM.near; camera.updateProjectionMatrix();
  const b = document.getElementById('cam'); if (b) b.textContent = v ? '镜头：自由（C）' : '镜头：跟随（C）';
  if (v) { controls.target.copy(cam.look); camera.position.copy(cam.pos); controls.update(); }
}
export function cameraTick() {
  if (free) { controls.update(); return; }
  camera.position.copy(cam.pos); camera.lookAt(cam.look);
  camera.updateMatrixWorld();
  const vfov = 2 * Math.atan(Math.tan(cam.fov * Math.PI / 360) / camera.aspect) * 180 / Math.PI;    // 横画角: the horizontal angle stays, the vertical one follows the window
  if (Math.abs(vfov - camera.fov) > 1e-4) { camera.fov = vfov; camera.updateProjectionMatrix(); }
}

// ---------- sound: the table at 0x089b21e8 of wars.ovl, resolved to audio/ by tools/wars_data.py ----------
export const sound = {
  ctx: null, on: true, buffers: new Map(), loops: new Map(),
  wake() {
    if (!this.ctx) {
      this.ctx = new (window.AudioContext || window.webkitAudioContext)();
      this.master = this.ctx.createGain(); this.master.gain.value = 0.8; this.master.connect(this.ctx.destination);
    }
    if (this.ctx.state === 'suspended') this.ctx.resume();
  },
  setOn(v) {
    this.on = v;
    if (this.master) this.master.gain.value = v ? 0.8 : 0;
    if (!v) for (const f of [...this.loops.keys()]) this.stop(f);
  },
  play(file, { loop = false, volume = 1 } = {}) {
    if (!this.on || !this.ctx || !file) return;
    if (!this.buffers.has(file)) this.buffers.set(file, fetch(url(file)).then(r => r.arrayBuffer()).then(b => this.ctx.decodeAudioData(b)));
    this.buffers.get(file).then(buf => {
      const src = this.ctx.createBufferSource(), gain = this.ctx.createGain();
      src.buffer = buf; src.loop = loop; gain.gain.value = volume;
      src.connect(gain).connect(this.master); src.start();
      if (loop) { this.stop(file); this.loops.set(file, { src, gain }); }
    }).catch(e => console.warn(file, e));
  },
  stop(file) {
    const l = this.loops.get(file);
    if (!l) return;
    this.loops.delete(file);
    l.gain.gain.setTargetAtTime(0, this.ctx.currentTime, 0.05); l.src.stop(this.ctx.currentTime + 0.3);
  },
};
export const se = (id, volume = 1) => { const e = G.data && G.data.audio.table[id]; if (e && e.file) sound.play(e.file, { volume, loop: !!e.loop }); };
export const stopSe = id => { const e = G.data && G.data.audio.table[id]; if (e && e.file) sound.stop(e.file); };
