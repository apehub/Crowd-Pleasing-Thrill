// Display-only rigs. No gameplay transforms, locators, clocks or random streams are written here.
import { cast, pi, sides } from './fleet-kit.js';
import { enemyToy } from './fleet-enemy.js';
import { planeToy, robotToy } from './fleet-rescue.js';

const phase = a => a.length ? a.time/a.length : 0;
const tau = 2*pi;

// These drivers are direct children of the identity ROOTNODE. Transfer their
// change from bind pose, not the local rotation itself (the bee starts inverted).
function follow(root, driver) {
  const origin = driver.position.clone(), inverse = driver.quaternion.clone().invert();
  return () => {
    root.quaternion.copy(driver.quaternion).multiply(inverse);
    root.position.copy(origin).applyQuaternion(root.quaternion).negate().add(driver.position);
  };
}

function wreck(actor, nodes, kind, level, bounds) {
  const { root, face, snout, rotor } = nodes;
  const get = name => actor.obj.getObjectByName(name);
  const driver = get(['polySurface15',level?'pCube1':'polySurface1',level?'dai':'dai2','pCube1',
    'polySurface97','heli','polySurface45','pCylinder1','kumo','pCylinder1','pCube1'][kind]);
  const flying = kind===5 || kind===7 || kind===8;
  const move = driver && (flying || kind===4) ? follow(root,driver) : null;
  const rest = driver?.position.clone(), height = face?.position.y;
  // The four airborne clips have different endings: touchdown, skid, a
  // vertical exit for the storm cloud, and a shrinking shower of bee parts.
  actor.paintTick = a => {
    const t = phase(a);
    if (move) {
      move();
      if (rotor) rotor.rotation.y = -tau*(2*t-t*t);
      return;
    }
    if (!face) return;
    if (kind===10 && driver) {
      root.position.copy(driver.position);
      root.quaternion.copy(driver.quaternion);
      root.scale.setScalar(driver.scale.x/2.45);
      // The bee debris pivot is above the model centre. Rebase its height on
      // the animated shard, settling the crushed shell just above the floor.
      root.position.y = Math.max(0,driver.position.y - (rest.y-bounds[0][1])*(1-t)) - bounds[0][1]*root.scale.y;
      for (const s of sides) nodes['wing'+s].rotation.z = s*(.6+1.42*t);
      return;
    }
    const drop = Math.min(1,t*2.4);
    const lift = driver ? Math.max(0,driver.position.y-rest.y) : Math.sin(t*pi);
    face.position.y = height + lift - drop*(kind===9 ? .29 : .085);
    face.rotation.set(.17*drop, .39*drop, (kind===3?-.21:.37)*drop + .25*lift);
    if (snout) snout.rotation.x = .27*drop;
    for (const s of sides) {
      const feet = nodes['feet'+s];
      if (feet) feet.rotation.z = s*.27*drop;
    }
  };
}

export function dressEnemy(actor,kind,level,color,dead,bounds) {
  const key = dead ? `wreck:${kind}:${level}` : `enemy:${kind}:${level}:${color}`;
  const nodes = cast(actor,key,bounds,k => enemyToy(k,kind,level,color,dead));
  if (dead) { wreck(actor,nodes,kind,level,bounds); return; }
  const { root, face, rotor, snout } = nodes;
  const get = name => actor.obj.getObjectByName(name);
  const driver = get(kind===8?'kumo':'pCylinder1');
  const move = driver && (kind===7 || kind===8 || kind===10) ? follow(root,driver) : null;
  const rest = face?.position.clone(), slide = get('polySurface43');
  const grounded = kind===1 || kind===3;
  const footY = nodes.feet1?.position.y, noseZ = snout?.position.z;
  let roll = 0;
  actor.paintTick = a => {
    const t = tau*phase(a);
    if (move) move();
    if (rotor) rotor.rotation.y = -(level===2 ? 1 : 4)*t;
    if (kind===10) {
      for (const s of sides) nodes['wing'+s].rotation.z = s*(.17+.59*Math.sin(4*t));
    } else if (kind===9) {
      const walking = a.current?.endsWith('_walk') || a.current?.endsWith('_run');
      face.position.y = rest.y + (driver?.position.y || 0)*.61;
      for (const s of sides) {
        const stride = Math.sin(t)*s, leg = nodes['feet'+s];
        leg.rotation.y = walking ? stride*.205 : .043*stride;
        leg.position.y = footY - bounds[0][1] + (walking ? Math.max(0,stride)*.141 : 0);
      }
    } else if (kind===0 || kind===6) {
      const start = a.current?.endsWith('_start');
      face.position.y = rest.y + (start ? (driver?.position.y || 0)*.4 : 0);
      face.rotation.x = start ? -.43*Math.sin(t*.5) : 0;
      face.position.z = rest.z + (slide?.position.z || 0);
    }
  };
  // Several vehicles have no clips at all. Use the already computed frame's
  // motion and aim, after syncVisual has applied yaw to the original actor.
  if (grounded || snout || kind===5) actor.paintMotion = enemy => {
    const firing = enemy.mode>=4 && enemy.mode<=6;
    const kick = firing ? (enemy.mode===4 ? .5+.5*Math.cos(enemy.timer*2) : Math.max(0,1-(enemy.duration-enemy.timer)/7)) : 0;
    if (snout) {
      face.rotation.y = enemy.turretYaw-enemy.yaw;
      snout.rotation.x = -enemy.turretPitch;
      snout.position.z = noseZ - kick*.105;
    } else if (grounded) {
      const speed = Math.hypot(enemy.vel.x,enemy.vel.z);
      roll += speed*8;
      face.position.y = rest.y + Math.sin(roll)*Math.min(.023,speed*.3);
      face.rotation.x = -.054*kick + .36*Math.min(.1,speed);
    } else face.rotation.x = -.074*kick;
  };
}

export function dressRobot(actor,kind,bounds) {
  const n = cast(actor,'rescue:'+kind,bounds,k => robotToy(k,kind));
  const seat = actor.obj.getObjectByName('pc_position');
  const driver = actor.obj.getObjectByName(kind===4?'pCube1':'core');
  // pc_position lives under identity body nodes, except for the two tracked
  // rigs. Keep the treads planted while their carrying frame rocks underneath.
  const home = n.body.position.clone();
  const stride = sides.map(s => {
    const arm=n['arm'+s], leg=n['boot'+s] || n['track'+s];
    return {s, arm, leg, rest:leg.position.clone(), hand:arm.position.clone()};
  });
  actor.paintTick = a => {
    const run = a.current?.endsWith('_run'), attack = a.current?.endsWith('_attack');
    const t=phase(a)*tau, cycle = t*(kind===4?3:1);
    n.body.position.copy(seat ? seat.position : home);
    if (driver) {
      n.body.quaternion.copy(driver.quaternion);
      n.body.position.applyQuaternion(driver.quaternion).add(driver.position);
    }
    for (const {s,arm,leg,rest,hand} of stride) {
      const step=run ? s*Math.sin(cycle) : 0;
      const strike=attack ? Math.max(0,Math.sin(t*s))**3 : 0;
      arm.position.copy(hand);
      arm.rotation.x=.044*Math.sin(t)+step*.201;
      arm.rotation.z=s*(.048+.048*Math.cos(t));
      if (kind===4) {
        leg.position.y=rest.y-bounds[0][1];
        arm.position.z+=strike*.644;
        arm.position.y+=strike*.135;
        arm.rotation.x-=strike*.234;
      } else if (kind===1) {
        arm.position.z-=strike*.183;
        arm.rotation.x-=strike*.192;
      } else {
        leg.position.copy(rest);
        leg.position.z+=step*.28;
        leg.position.y+=run ? Math.max(0,Math.cos(cycle)*s)*.178 : 0;
        leg.rotation.x=-.204*step;
      }
    }
  };
}

export function dressPlane(actor,bounds) {
  const n=cast(actor,'courier',bounds,planeToy);
  const prop=actor.obj.getObjectByName('pCube2');
  actor.paintTick = a => {
    for (const s of sides) {
      const rotor=n['rotor'+s];
      if (prop) rotor.quaternion.copy(prop.quaternion);
      else rotor.rotation.z=-phase(a)*tau;
    }
  };
}
