// 爽快痛快！蔬菜斬呀斬 (slash) -- renderer, the PSP's vertex lighting, model loading, the camera and sound
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { FPS, DT, G, url } from './common.js';

export const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.LinearSRGBColorSpace;       // nothing is converted on the way out, as on the PSP
renderer.domElement.id = 'view';
document.getElementById('view').replaceWith(renderer.domElement);
export const scene = new THREE.Scene();
export const camera = new THREE.PerspectiveCamera(40, innerWidth / innerHeight, 0.5, 200);

// The PSP's GPU lights a model at its vertices only and knows no gamma: a texture is used exactly as stored, multiplied by
// ambient + directional * max(n . l, 0) and cut off at 1.0. three.js lights per pixel and in linear space, so every material
// on this page is unlit and does that product itself, at the vertices (lightHere).
// The lights are the ones slash's camera function sets every frame (fcn.08986248): ambient 0.7, light 0 of colour (1, 0.9, 1)
// shining along the engine's (0.5, 1, 1), light 1 white along (1, 1, -8) -- a y-down world, so both come from above. The setter
// (0x0885d224) stores the vector negated: reading it as the way the light shines, and the colour's fourth component (0.7 and
// 1.0) as the light's strength, is mine. setLights(k) is the same function's dimming once a thrown-off cook's game is over.
const L0 = new THREE.Vector3(1 / 3, 2 / 3, -2 / 3), L1 = new THREE.Vector3(1, 1, 8).normalize();   // toward the lights, in the page's frame
let LIT = null;
export function initRender() {
  LIT = { uAmbient: { value: new THREE.Color() }, uL0: { value: L0 }, uC0: { value: new THREE.Color() }, uL1: { value: L1 }, uC1: { value: new THREE.Color() } };
  setLights(1);
  addEventListener('resize', () => { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); fitHud(); });
}
export function setLights(k) {
  if (!LIT) return;
  LIT.uAmbient.value.setRGB(0.7 * k, 0.7 * k, 0.7 * k);
  LIT.uC0.value.setRGB(0.7 * k, 0.63 * k, 0.7 * k);
  LIT.uC1.value.setRGB(k, k, k);
}

export function lightHere(m) {
  m.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, LIT);
    sh.vertexShader = 'uniform vec3 uAmbient, uL0, uC0, uL1, uC1;\nvarying vec3 vLight;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      vec3 litN = normal;
      #ifdef USE_SKINNING
        litN = mat3(bindMatrixInverse * (boneMatX * skinWeight.x + boneMatY * skinWeight.y + boneMatZ * skinWeight.z + boneMatW * skinWeight.w) * bindMatrix) * litN;
      #endif
      vec3 litD = normalize(mat3(modelMatrix) * litN);
      vLight = min(uAmbient + uC0 * max(dot(litD, uL0), 0.0) + uC1 * max(dot(litD, uL1), 0.0), vec3(1.0));`);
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
const loader = new GLTFLoader(), glbCache = new Map();
export const loadGLB = path => {              // web/data/models/*.glb; every copy is built from one loaded file
  if (!glbCache.has(path)) glbCache.set(path, loader.loadAsync(url(path)));
  return glbCache.get(path);
};
export const loadModel = name => loadGLB(modelFile(name));
export const modelFile = name => G.data.models[name].file;

// three hands a cloned skinned mesh the source's skeleton, so its skin would follow the original file's bones and never this copy's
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
const short = c => c.name.split('/').pop();
// the clips a model can really play: three.js binds a track to the node of the same name, so a clip may come from another file
// (the vegetable motions are carried by enemy03_model_lv0); tracks for nodes this model does not have are dropped
export function clipsFor(root, clips) {
  const names = new Set(); root.traverse(o => names.add(o.name));
  return clips.map(c => {
    const keep = c.tracks.filter(t => names.has(t.name.slice(0, t.name.lastIndexOf('.'))));
    return keep.length === c.tracks.length ? c : new THREE.AnimationClip(c.name, c.duration, keep);
  });
}
// one placed model with its clips; `once` names the clips that play a single time and hold their last pose,
// `clips` plays clips of another file on this model (see clipsFor)
export class Actor {
  constructor(gltf, { once = [], clips = null } = {}) {
    this.obj = cloneRigged(gltf); tidy(this.obj);
    this.obj.traverse(o => { if (o.isSkinnedMesh) this.skin = o; });     // its skeleton holds the bind-pose matrices
    this.mixer = new THREE.AnimationMixer(this.obj);
    this.actions = {};
    for (const c of clipsFor(this.obj, clips || gltf.animations)) {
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
  restart(name, fade = 0) {                  // the same clip again from its first frame (a combo that comes round)
    const a = this.actions[name];
    if (!a) return;
    if (this.current && this.current !== name) this.actions[this.current].stop();
    a.reset().play(); this.current = name;
  }
  get action() { return this.current ? this.actions[this.current] : null; }
  get time() { const a = this.action; return a ? a.time : 0; }                 // seconds
  get frame() { return this.time * FPS; }
  get length() { const a = this.action; return a ? a.getClip().duration : 0; }
  get ended() { const a = this.action; return !a || a.loop === THREE.LoopOnce && a.time >= a.getClip().duration - 1e-4; }
  update() { this.mixer.update(DT * this.rate); }
  sync(other, offset = 0) {                  // a second mixer (the cook's weapon) to the same clip time as this one
    other.setTime(this.time + offset);
  }
  setTint(c) { this.tint.copy(c); for (const m of this.mats) m.color.copy(m.userData.base).multiply(c); }
}

// ---------- camera: the table at 0x089a5a58 of slash.ovl (read by main.js), a fixed place with a horizontal angle ----------
export const cam = { pos: new THREE.Vector3(), look: new THREE.Vector3(), fov: 40, shake: 0, seed: 1 };
export function setCamera(entry) {            // one entry of the camera table, in the page's frame
  cam.pos.set(-entry.pos[0], entry.pos[1], entry.pos[2]);
  cam.look.set(-entry.look[0], entry.look[1], entry.look[2]);
  cam.fov = entry.fov;
}
let free = false;
export const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true; controls.enabled = false;
export function setFree(v) {
  free = v; controls.enabled = v;
  camera.near = v ? 0.1 : 0.5; camera.updateProjectionMatrix();
  const b = document.getElementById('cam'); if (b) b.textContent = v ? '镜头：自由（C）' : '镜头：跟随（C）';
  if (v) { controls.target.copy(cam.look); camera.position.copy(cam.pos); controls.update(); }
}
const SHAKE = new THREE.Vector3();
export function cameraTick() {
  if (free) { controls.update(); return; }
  camera.position.copy(cam.pos); camera.lookAt(cam.look);
  if (cam.shake > 0) {                        // (mine) a short shake on a big hit: the table's own camera never moves
    SHAKE.set(Math.sin(G.frame * 7.1) + Math.sin(G.frame * 3.3), Math.sin(G.frame * 5.7), 0).multiplyScalar(0.03 * cam.shake);
    camera.position.add(SHAKE.applyAxisAngle(new THREE.Vector3(0, 1, 0), Math.atan2(cam.look.x - cam.pos.x, cam.look.z - cam.pos.z)));
  }
  camera.updateMatrixWorld();
  // 横画角: the horizontal angle stays, the vertical one follows the window (the PSP screen is 480 x 272)
  const vfov = 2 * Math.atan(Math.tan(cam.fov * Math.PI / 360) / camera.aspect) * 180 / Math.PI;
  if (Math.abs(vfov - camera.fov) > 1e-4) { camera.fov = vfov; camera.updateProjectionMatrix(); }
}

// ---------- sound: the name wrappers of slash.ovl, resolved to audio/ by tools/slash_data.py ----------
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
// se('sword_s'): the sound a wrapper of the overlay plays, by the name it passes to the engine
export function initSound() { G.se = {}; for (const w of G.data.audio.wrappers) if (!G.se[w.name]) G.se[w.name] = w.file; }
export const se = (name, volume = 1) => { const f = G.se && G.se[name]; if (f) sound.play(f, { volume }); };
export const stopSe = name => { const f = G.se && G.se[name]; if (f) sound.stop(f); };
export const fitHud = () => { if (G.fitHud) G.fitHud(); };
