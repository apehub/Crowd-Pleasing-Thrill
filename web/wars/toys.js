// Little wind-up toys. Local +Z follows the flight path; dimensions below are
// for display only. No marker, animation or collision data comes from these meshes.
import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const ink = 0x20283b, navy = 0x354663, cream = 0xffedc9, gold = 0xffb744, orange = 0xf56532;
const pi = Math.PI, sides = [-1, 1];
const moulds = new Map();
let enamel;

function sculpt(name, foe) {
  const shell = foe ? 0xe63946 : 0x168186, rim = foe ? 0x941f40 : 0x12505d, light = foe ? 0xff8470 : 0x42d6c2;
  const pieces = [];
  function add(colour, geo, x=0, y=0, z=0, rx=0, ry=0, rz=0) {
    const part = geo.index ? geo.toNonIndexed() : geo;
    part.deleteAttribute('uv');
    part.rotateX(rx); part.rotateY(ry); part.rotateZ(rz); part.translate(x,y,z);
    const dye = new T.Color(colour), rgb = new Float32Array(3 * part.attributes.position.count);
    for (let i = 0; i < rgb.length; i += 3) dye.toArray(rgb, i);
    part.setAttribute('color', new T.BufferAttribute(rgb, 3));
    pieces.push(part);
  }
  function bead(colour, x,y,z, w,h,d, rz=0, ry=0, rx=0) {
    add(colour, new T.SphereGeometry(1,12,8).scale(w,h,d), x,y,z, rx,ry,rz);
  }
  function band(colour, z, r, length, top = r) {
    add(colour, new T.CylinderGeometry(top,r,length,16), 0,0,z, pi/2);
  }
  function disc(colour, y, r, length, top = r) {
    add(colour, new T.CylinderGeometry(top,r,length,20), 0,y,0);
  }
  function badge(colour, xy, depth, bevel, y, rx = 0) {
    const path = new T.Shape(); path.moveTo(xy[0],xy[1]);
    for (let i = 2; i < xy.length; i += 2) path.lineTo(xy[i],xy[i+1]);
    path.closePath();
    const g = new T.ExtrudeGeometry(path, { depth, bevelSegments:1, bevelSize:bevel, bevelThickness:bevel });
    add(colour, g.translate(0,0,-depth/2), 0,y,0,rx);
  }
  function star(y,r) {
    const xy = [];
    for (let i = 0; i < 10; i++) {
      const a = i*pi/5, k = (i%2 ? .5 : 1) * r;
      xy.push(k * Math.sin(a), k * Math.cos(a));
    }
    badge(cream, xy, .008, .003, y, -pi/2);
  }
  switch (name) {
    case 'grenade': // a striped rubber ball with a brass winding key
      bead(shell,0,0,0, .156,.15,.156);
      disc(ink,0,.161,.065); disc(cream,0,.163,.036);
      disc(rim,.128,.086,.045,.075); disc(gold,.161,.044,.031);
      for (const s of sides) add(gold, new T.TorusGeometry(.037,.013,6,12),s*.036,.205,0);
      for (const s of sides) bead(light,s*.075,.081,.096,.024,.018,.022);
      break;
    case 'landmine01': // flower-shaped floor button
      disc(ink,.031,.209,.06,.241); disc(shell,.074,.242,.037,.215);
      for (let i = 0; i < 8; i++) {
        const a = i*pi/4;
        bead(i%2 ? gold : cream, .19*Math.sin(a),.095,.19*Math.cos(a), .032,.017,.043,0,a);
      }
      disc(rim,.107,.155,.046,.144); disc(ink,.132,.139,.019);
      disc(orange,.15,.13,.03,.113); star(.169,.089);
      break;
    case 'bazooka_bullet': // a stubby racing fish with a split tail and wraparound visor
      bead(shell,0,0,0, .13,.134,.28);
      band(cream,-.052,.135,.057); band(ink,-.095,.13,.028);
      bead(ink,0,.035,.134, .125,.079,.093);
      for (const s of sides) {
        bead(cream,.11*s,.049,.155,.016,.033,.02);
        bead(light,.132*s,0,-.148,.13,.029,.068,0,.5*s);
        bead(gold,0,.081*s,-.228, .032,.103,.049, .0,.0,-.52*s);
      }
      bead(foe ? light : orange,0,0,.239, .078,.08,.066);
      break;
    case 'ufo_bullet': // saucer, gumdrop canopy, dotted marquee
      bead(ink,0,0,0, .302,.084,.218); bead(shell,0,.029,0, .288,.079,.211);
      bead(cream,0,.078,0, .163,.047,.156); bead(rim,0,.087,0, .144,.139,.138);
      bead(light,0,.115,0, .116,.112,.113); bead(cream,-.045,.197,.043,.039,.018,.026);
      for (let i = 0; i < 8; i++) bead(gold,.232*Math.sin(i*pi/4),.071,.17*Math.cos(i*pi/4),.022,.019,.022);
      break;
    case 'kaminari_bullet': { // chunky zigzag candy, tilted to read from above
      const bolt = [-.078,.299, -.153,-.035, -.023,-.011, .015,-.285, .155,.068, .027,.048, .07,.266];
      badge(rim,bolt,.081,.037,0,pi/2);
      badge(shell,bolt,.116,.026,0,pi/2);
      badge(gold,bolt,.164,.008,0,pi/2);
      badge(cream,bolt.map(v=>v*.74),.187,.003,0,pi/2);
      break;
    }
    case 'robot_missile': // winged courier with a pair of goggles and a striped scarf
      bead(shell,0,0,0, .127,.131,.336);
      band(rim,-.075,.134,.083); band(gold,-.075,.135,.047);
      band(cream,-.148,.12,.029); bead(ink,0,0,-.277,.093,.093,.091);
      bead(cream,0,0,.252, .095,.097,.096);
      for (const s of sides) {
        bead(ink,.062*s,.094,.11,.059,.051,.066);
        bead(light,.062*s,.126,.116,.047,.03,.048);
        bead(cream,.064*s,.149,.13,.017,.012,.018);
        bead(shell,.172*s,0,-.127,.16,.038,.08,0,.47*s);
        bead(gold,.277*s,0,-.179,.041,.039,.05,0,.47*s);
      }
      break;
    case 'robot_missile_ninjin': // orchard club: a rounded carrot with three mint leaves
      band(foe ? shell : orange,.042,.135,.43,.031);
      bead(foe ? shell : orange,0,0,-.153, .133,.133,.108);
      bead(gold,0,0,.247, .036,.036,.055);
      band(cream,-.107,.133,.042,.12); band(gold,.059,.087,.03,.079);
      for (const s of [-1,0,1]) bead(s ? light : shell, .07*s,0,-.284, .06,.043,.141,0,-s*.63);
      break;
  }
  return mergeGeometries(pieces);
}

// One draw per toy. Shared immutable geometry and material; keep only a bounded
// number of unused transforms. Recycled actors never hold game-object references.
export function borrowToy(name, scale, camp) {
  const key = name + (camp === 1 ? '-red' : '-mint');
  let mould = moulds.get(key);
  if (!mould) {
    mould = { geometry: sculpt(name, camp === 1), free: [] };
    moulds.set(key, mould);
  }
  if (!enamel) enamel = new T.MeshStandardMaterial({ vertexColors:true, roughness:.47, metalness:.03 });
  let toy = mould.free.pop();
  if (!toy) {
    const obj = new T.Group(), mesh = new T.Mesh(mould.geometry, enamel);
    obj.name = key; obj.add(mesh);
    toy = { obj, mesh, release() { if (mould.free.length < 12) mould.free.push(this); } };
  }
  const root = toy.obj;
  root.matrixAutoUpdate = true; root.position.set(0,0,0); root.quaternion.identity();
  // Preserve the existing owner scale and basis, including both sizes of carrot.
  root.scale.setScalar(scale); toy.mesh.scale.setScalar(1 / scale);
  return toy;
}
