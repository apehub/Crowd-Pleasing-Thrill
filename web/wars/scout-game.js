// The animation mixer, hand locators and all gameplay bounds stay on the soldier.
import * as THREE from 'three';
import { createScout } from './scout.js';
import { prop, canopy } from './supplies.js';

const down = new THREE.Vector3(0,-1,0);
const dir = new THREE.Vector3(), pole = new THREE.Vector3(), upper = new THREE.Vector3();
const start = new THREE.Vector3(), target = new THREE.Vector3(), inverse = new THREE.Quaternion();

// Solve in the jacket frame. The old hand is a point to reach, never a child of this new rig.
function reach(limb, hand, coat) {
  const { shoulder, elbow, wrist, s } = limb;
  coat.worldToLocal(hand.getWorldPosition(target));
  start.copy(shoulder.position);
  dir.subVectors(target, start);
  const dist = THREE.MathUtils.clamp(dir.length(), .09, .594);
  dir.normalize();
  pole.set(s*.52, -.74, -.95);
  pole.addScaledVector(dir, -pole.dot(dir)).normalize();
  const a = -elbow.position.y, b = -wrist.position.y + .06;
  const along = (dist*dist+a*a-b*b)/(2*dist);
  upper.copy(dir).multiplyScalar(along).addScaledVector(pole, Math.sqrt(Math.max(0,a*a-along*along)));
  dir.multiplyScalar(dist).sub(upper).normalize();
  shoulder.quaternion.setFromUnitVectors(down,upper.normalize());
  inverse.copy(shoulder.quaternion).invert();
  elbow.quaternion.setFromUnitVectors(down,dir.applyQuaternion(inverse));
  wrist.rotation.set(0,0,0);
}

const forward = new THREE.Vector3(0,0,1);
const pom = new THREE.Vector3(), tip = new THREE.Vector3();
function equip(tool, slot, actor, wrist) {
  tool.visible = slot.root.visible;
  if (!tool.visible) return;
  wrist.localToWorld(pom.set(0,-.053,0));
  actor.obj.worldToLocal(pom);
  actor.obj.worldToLocal(slot.muzzle.getWorldPosition(tip));
  tip.sub(pom);
  tool.position.copy(pom);
  tool.scale.z = tip.length() * 2;
  tool.quaternion.setFromUnitVectors(forward,tip.normalize());
  tool.children[0].material.color.copy(actor.tint);
}

// A split enamel ring at the feet keeps the scout legible on all three terrain palettes.
function trailMarker(shadow) {
  const dial = new THREE.Group(); shadow.add(dial);
  shadow.material.color.set(0x132e48);
  for (const [r0,r1,color] of [[.345,.408,0x143348],[.358,.394,0x7cffdb]]) {
    const g = new THREE.RingGeometry(r0,r1,40,1,Math.PI*.66,Math.PI*1.68).rotateX(Math.PI/2);
    const m = new THREE.Mesh(g,new THREE.MeshBasicMaterial({color,side:THREE.DoubleSide}));
    m.position.y = r0-.326; dial.add(m);
  }
  const arrow = new THREE.Shape();
  arrow.moveTo(-.121,.337); arrow.lineTo(0,.532); arrow.lineTo(.121,.337); arrow.lineTo(0,.376);
  const tip = new THREE.Mesh(new THREE.ShapeGeometry(arrow).rotateX(Math.PI/2),new THREE.MeshBasicMaterial({color:0xffe173,side:THREE.DoubleSide}));
  tip.position.y=.041; dial.add(tip);
  return dial;
}

export function scoutCostume(para, shadow) {
  const dial = trailMarker(shadow);
  const looks = [], small = prop(false), big = prop(true), chute = canopy();
  para.obj.add(chute);
  let left, model;
  return {
    attach({actor, pcid}) {
      left = actor.obj.getObjectByName('Bip01LHand');
      model = looks[pcid] ??= createScout(pcid);
      model.scale.setScalar(.55);
      actor.obj.add(model, small, big);
    },
    update(p) {
      const { joints: { body, waist }, limbs, fabric } = model.userData.sculptRuntime;
      const a = p.actor, t = a.time, phase = a.length ? t/a.length * 2*Math.PI : 0;
      if (para.obj.visible) {
        const open = p.paraMode === 'open', f = Math.min(1, para.time / (para.length || 1));
        const k = open ? Math.sin(f*Math.PI/2) : p.paraMode === 'close' ? 1-f : 0;
        chute.scale.set(.09+.91*k, .18+.82*k, .09+.91*k);
        chute.position.set(0,open ? (1-k)*.56 : .56*(1-f),open ? 0 : -.76*f);
      }
      const hit = p.state === 4, drop = p.state === 1;
      dial.rotation.y = p.yaw;
      dial.visible = !drop && p.life > 0;
      const clip = a.current || '';
      const mode = p.riding ? 'ride' : drop ? 'drop' : hit ? 'hit' : clip.startsWith('PC_run') ? 'run' : clip.startsWith('PC_walk') ? 'walk' : 'idle';
      model.pose(mode, t, phase);
      waist.rotation.x = 0;
      fabric.color.copy(a.tint);
      model.position.y = p.riding ? -.55*.775 : 0;
      if (p.riding || drop) { small.visible = big.visible = false; return; }
      if (hit && (p.life <= 0 || p.knock)) {
        const fall = Math.min(1,t*2.8);
        waist.rotation.x = -fall*1.47;
        waist.position.y -= .56*fall;
      }
      if (p.bazooka.root.visible || p.rifle.root.visible || p.action === 7 || p.action === 8) reach(limbs[0],p.hand,body);
      if (left && (p.fire || p.bazooka.root.visible || p.action === 5)) reach(limbs[1],left,body);
      equip(small, p.rifle, a, limbs[0].wrist);
      equip(big, p.bazooka, a, limbs[0].wrist);
    },
  };
}
