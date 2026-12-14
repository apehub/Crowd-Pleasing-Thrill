import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { createScout } from './scout.js';

const $ = selector => document.querySelector(selector);
const { clamp, degToRad, radToDeg } = THREE.MathUtils;
const viewport = $('#viewport');
const scene = new THREE.Scene();
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.05, 30);
const renderer = new THREE.WebGLRenderer({ canvas: $('canvas'), antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const looks = [createScout()];
let scout = looks[0];
scene.add(scout);

// Soft sky fill, warm key, cold separation along the jacket and hair.
const key = new THREE.DirectionalLight(0xffe6ce, 2.05);
key.position.set(-3, 5.5, 4);
key.target.position.y = 0.9;
key.castShadow = true;
key.shadow.mapSize.set(1024, 1024);
Object.assign(key.shadow.camera, { left: -2, right: 2, top: 2, bottom: -2, near: 1, far: 12 });
key.shadow.normalBias = 0.008;
const rim = new THREE.DirectionalLight(0xb4dcff, 1.85);
rim.position.set(2.5, 2, -3.5);
scene.add(new THREE.HemisphereLight(0xf2f7ff, 0xc7bcb4, 1.56), key, key.target, rim);

// Transparent shadow catcher keeps the studio backdrop continuous to the horizon.
const floor = new THREE.Mesh(new THREE.PlaneGeometry(12, 12),
  new THREE.ShadowMaterial({ color: 0x102338, opacity: 0.32, depthWrite: false }));
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.006;
floor.receiveShadow = true;
scene.add(floor);
const pad = document.createElement('canvas');
pad.width = pad.height = 256;
const ctx = pad.getContext('2d');
const shade = ctx.createRadialGradient(128, 128, 0, 128, 128, 128);
shade.addColorStop(0, 'rgba(10,25,41,.53)');
shade.addColorStop(0.56, 'rgba(10,25,41,.22)');
shade.addColorStop(1, 'rgba(10,25,41,0)');
ctx.fillStyle = shade;
ctx.fillRect(0, 0, 256, 256);
const contact = new THREE.Mesh(new THREE.PlaneGeometry(1.24, 0.92),
  new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(pad), transparent: true, depthWrite: false }));
contact.rotation.x = -Math.PI / 2;
contact.position.y = -0.003;
scene.add(contact);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enablePan = false;
controls.minPolarAngle = Math.PI / 2 - 0.58;
controls.maxPolarAngle = Math.PI / 2 - 0.035;
controls.minZoom = 0.68;
controls.maxZoom = 3.5;
controls.rotateSpeed = 0.65;
const views = [...document.querySelectorAll('[data-angle]')];
const frames = [...document.querySelectorAll('[data-zoom]')];
const poses = [...document.querySelectorAll('[data-pose]')];
function select(buttons, active) {
  for (const button of buttons) button.setAttribute('aria-pressed', button === active);
}

let pose = 'idle', time = 0, paused = false, last = performance.now();
function draw() {
  scout.pose(pose, time);
  renderer.render(scene, camera);
}
function resize() {
  const w = viewport.clientWidth, h = viewport.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  const y = Math.max(1.1, 0.66 * h / w), x = y * w / h;
  Object.assign(camera, { left: -x, right: x, top: y, bottom: -y });
  camera.updateProjectionMatrix();
  draw();
}
new ResizeObserver(resize).observe(viewport);
resize();

function syncCamera() {
  // Zoom towards the face rather than cropping the head above the frame.
  const center = 0.93 + Math.max(0, 1 - 1 / camera.zoom) * 1.05;
  camera.position.y += center - controls.target.y;
  controls.target.y = center;
  const angle = radToDeg(controls.getAzimuthalAngle());
  select(views, views.find(b => Math.abs((angle - b.dataset.angle + 540) % 360 - 180) < 1));
  select(frames, frames.find(b => Math.abs(camera.zoom - b.dataset.zoom) < 0.01));
  draw();
}
controls.addEventListener('change', syncCamera);
function setView(angle) {
  const a = degToRad(angle);
  camera.position.set(5 * Math.sin(a), controls.target.y + 0.66, 5 * Math.cos(a));
  controls.update();
}
for (const b of views) b.onclick = () => setView(+b.dataset.angle);
for (const b of frames) b.onclick = () => {
  camera.zoom = +b.dataset.zoom;
  camera.updateProjectionMatrix();
  syncCamera();
};
setView(32);

for (const b of poses) b.onclick = () => {
  pose = b.dataset.pose;
  select(poses, b);
  time = 0;
  draw();
};
const play = $('#play');
play.onclick = () => {
  paused = !paused;
  play.title = paused ? '播放' : '暂停';
  play.setAttribute('aria-label', play.title);
  play.querySelector('path').setAttribute('d', paused ? 'M7 4 20 12 7 20Z' : 'M6 4h4v16H6zm8 0h4v16h-4z');
};
window.addEventListener('keydown', e => {
  if (e.code !== 'Space' || e.target !== document.body || e.altKey || e.ctrlKey || e.metaKey) return;
  e.preventDefault();
  if (!e.repeat) play.click();
});
renderer.setAnimationLoop(now => {
  if (!paused) time += clamp((now - last) / 1000, 0, 0.05);
  last = now;
  if (!paused) draw();
});
const costumes = ['侦察员','领航员','山地队长','疾风队长','极光飞行员','金翼指挥官'];
const swatches = [...document.querySelectorAll('#looks button')];
function wear(id) {
  scene.remove(scout);
  scout = looks[id] ??= createScout(id);
  scene.add(scout);
  $('#issue-no').textContent = String(id+1).padStart(2, '0');
  $('#look-name').textContent = costumes[id];
  select(swatches,swatches[id]);
  draw();
}
swatches.forEach((b,i) => {
  b.title = costumes[i]; b.setAttribute('aria-label',costumes[i]);
  b.onclick = () => wear(i);
});
window.__studio = { scene, camera, renderer, get scout() { return scout; }, controls,
  get pose() { return pose; }, get time() { return time; }, get paused() { return paused; } };

// Reference images stay in memory. Ignore stale decodes after replacement or removal.
const reference = $('#reference'), photo = $('#photo'), file = $('#file');
const notice = $('#notice'), drop = $('#drop');
let loadId = 0, noticeTimer;
async function showImage(blob) {
  const id = ++loadId;
  const url = URL.createObjectURL(blob);
  try {
    const bytes = new Uint8Array(await blob.slice(0, 3).arrayBuffer());
    if (bytes[0] !== 255 || bytes[1] !== 216 || bytes[2] !== 255) throw new Error('Not JPEG');
    const img = new Image();
    img.alt = '本地对照图';
    img.src = url;
    await img.decode();
    if (id !== loadId) return;
    notice.hidden = true;
    photo.replaceChildren(img);
    reference.hidden = false;
    resetImage();
  } catch {
    if (id !== loadId) return;
    notice.textContent = '请选择可读取的 JPG 图片';
    notice.hidden = false;
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(() => { notice.hidden = true; }, 3000);
  } finally {
    URL.revokeObjectURL(url);
  }
}
$('#import').onclick = () => file.click();
file.onchange = () => {
  if (file.files.length) showImage(file.files[0]);
  file.value = '';
};
$('#remove').onclick = () => {
  loadId++;
  reference.hidden = true;
  photo.replaceChildren();
  $('#import').focus();
};
window.addEventListener('dragover', e => {
  if (!e.dataTransfer.types.includes('Files')) return;
  e.preventDefault();
  e.dataTransfer.dropEffect = 'copy';
  drop.hidden = false;
});
window.addEventListener('dragleave', e => { if (!e.relatedTarget) drop.hidden = true; });
window.addEventListener('drop', e => {
  e.preventDefault();
  drop.hidden = true;
  if (e.dataTransfer.files.length) showImage(e.dataTransfer.files[0]);
});

let scale = 1, x = 0, y = 0, drag;
function transform() {
  const img = photo.firstElementChild;
  if (!img) return;
  const w = photo.clientWidth, h = photo.clientHeight;
  const fit = Math.min(w / img.naturalWidth, h / img.naturalHeight) * scale;
  const dx = Math.max(0, (img.naturalWidth * fit - w) / 2);
  const dy = Math.max(0, (img.naturalHeight * fit - h) / 2);
  x = clamp(x, -dx, dx);
  y = clamp(y, -dy, dy);
  img.style.transform = `translate(${x}px,${y}px) scale(${scale})`;
  $('#reset').textContent = `${Math.round(scale * 100)}%`;
}
function resetImage() {
  scale = 1;
  x = y = 0;
  transform();
}
function zoom(factor, px = 0, py = 0) {
  const next = clamp(scale * factor, 1, 8);
  x = px + (x - px) * next / scale;
  y = py + (y - py) * next / scale;
  scale = next;
  transform();
}
new ResizeObserver(transform).observe(photo);
$('#plus').onclick = () => zoom(1.25);
$('#minus').onclick = () => zoom(0.8);
$('#reset').onclick = photo.ondblclick = resetImage;
photo.addEventListener('wheel', e => {
  e.preventDefault();
  zoom(Math.exp(-e.deltaY * 0.002), e.offsetX - photo.clientWidth / 2, e.offsetY - photo.clientHeight / 2);
}, { passive: false });
photo.onpointerdown = e => {
  if (e.button !== 0 || !e.isPrimary) return;
  photo.setPointerCapture(e.pointerId);
  drag = { x: e.clientX - x, y: e.clientY - y };
};
photo.onpointermove = e => {
  if (!drag || !photo.hasPointerCapture(e.pointerId)) return;
  x = e.clientX - drag.x;
  y = e.clientY - drag.y;
  transform();
};
photo.onlostpointercapture = () => { drag = null; };
