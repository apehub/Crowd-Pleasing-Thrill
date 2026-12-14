// Die-cast toy kit. Build in a single +Z-facing design space, then bake the fit to
// the indexed bounds into each piece *before* rotation, so swivels stay circular.
import * as T from 'three';

export const ink = 0x20283b, navy = 0x334360, steel = 0x607793, glass = 0x194960, sky = 0x84e4e4;
export const cream = 0xffefcf, gold = 0xffbb39, orange = 0xff6b2d, teal = 0x168186, sea = 0x39bfaf, deep = 0x12505d;
export const sides = [-1, 1], pi = Math.PI;
const forms = new Map(), castings = new Map();
const v = new T.Vector3(), q = new T.Quaternion(), e = new T.Euler(), color = new T.Color();

// Soft shoulders on an eight-sided shell. Split caps keep the broad faces flat.
function shell() {
  const points = [], normals = [], index = [];
  const corners = [[.74,1],[1,.74],[1,-.74],[.74,-1],[-.74,-1],[-1,-.74],[-1,.74],[-.74,1]];
  for (const [y, radius, ny] of [[-1,.84,-1],[-.7,1,-.18],[.7,1,.18],[1,.84,1]]) {
    for (const [x,z] of corners) {
      points.push(x*radius, y, z*radius);
      const a = Math.abs(y) === 1 ? .36 : 1;
      v.set(x**7*a, ny, z**7*a).normalize().toArray(normals, normals.length);
    }
  }
  for (let j = 0; j < 24; j++) {
    const k = j%8 === 7 ? j-7 : j+1;
    index.push(j,k,k+8,j,k+8,j+8);
  }
  for (let j = 1; j < 7; j++) index.push(0,j+1,j,24,24+j,25+j);
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(points,3));
  g.setAttribute('normal', new T.Float32BufferAttribute(normals,3)); g.setIndex(index);
  return g;
}

function form(type) {
  if (!forms.has(type)) {
    const g = type === 'pad' ? shell() : type === 'box' ? new T.BoxGeometry(2,2,2)
      : type === 'oval' ? new T.SphereGeometry(1,12,8) : type === 'bead' ? new T.IcosahedronGeometry(1,0)
      : new T.CylinderGeometry(type === 'cone' ? .17 : type === 'cap' ? .72 : 1,1,2,12);
    forms.set(type,g);
  }
  return forms.get(type);
}

// The builder only runs on a cache miss. Per-instance cost: one material and
// one mesh per independently moving assembly, not one per pinstripe or bolt.
function mold(bounds, build) {
  const parts = new Map(), box = new T.Box3();
  function part(id, x = 0, y = 0, z = 0, parent) {
    const piece = { id, pivot:new T.Vector3(x,y,z), parent, pos:[], norm:[], rgb:[], idx:[] };
    parts.set(id,piece); return piece;
  }
  function stamp(type, o, c, x,y,z, w,h,d, rx=0,ry=0,rz=0) {
    const g = form(type), first = o.pos.length/3;
    q.setFromEuler(e.set(rx,ry,rz,'YXZ')); color.setHex(c);
    for (let i = 0; i < g.attributes.position.count; i++) {
      v.fromBufferAttribute(g.attributes.position,i).set(v.x*w/2,v.y*h/2,v.z*d/2).applyQuaternion(q);
      v.x+=x; v.y+=y; v.z+=z; box.expandByPoint(v); v.toArray(o.pos,o.pos.length);
      v.fromBufferAttribute(g.attributes.normal,i).set(v.x/w,v.y/h,v.z/d).normalize().applyQuaternion(q).toArray(o.norm,o.norm.length);
      color.toArray(o.rgb,o.rgb.length);
    }
    if (g.index) for (const i of g.index.array) o.idx.push(first+i);
    else for (let i=0; i<g.attributes.position.count; i++) o.idx.push(first+i);
  }
  const tools = { part };
  for (const type of ['pad','box','oval','bead','drum','cone','cap']) tools[type] = stamp.bind(null,type);
  build(tools);
  const min = new T.Vector3(...bounds[0]), scale = new T.Vector3(...bounds[1]).sub(min).divide(box.getSize(v));
  const result = [];
  for (const { id, pivot, parent, pos, norm, rgb, idx } of parts.values()) {
    const geo = new T.BufferGeometry();
    geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));
    geo.setAttribute('normal',new T.Float32BufferAttribute(norm,3));
    geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3)); geo.setIndex(idx);
    geo.translate(-pivot.x,-pivot.y,-pivot.z).scale(scale.x,scale.y,scale.z);
    const offset = pivot.clone().sub(parent ? parts.get(parent).pivot : box.min).multiply(scale);
    if (!parent) offset.add(min);
    result.push({ id, geo, parent, offset });
  }
  return result;
}

export function cast(actor, key, bounds, build) {
  actor.obj.traverse(o => { if (o.isMesh) o.visible = false; });
  const cacheKey = key + ':' + bounds;
  if (!castings.has(cacheKey)) castings.set(cacheKey,mold(bounds,build));
  const root = new T.Group(), nodes = { root };
  root.name = 'Fleet'; actor.obj.add(root);
  const m = new T.MeshStandardMaterial({ vertexColors:true, roughness:.62, metalness:.04 });
  m.userData.base = m.color.clone(); actor.mats.push(m);
  if (actor.tint) m.color.copy(actor.tint);
  for (const {id, geo, parent, offset} of castings.get(cacheKey)) {
    const mesh = new T.Mesh(geo,m); mesh.name = 'Fleet-'+id;
    mesh.position.copy(offset); (nodes[parent] || root).add(mesh); nodes[id] = mesh;
  }
  return nodes;
}

// Screen-printed seven-segment numerals on the +Z face or on the roof.
const digits = [63,6,91,79,102,109,125,7,127,111];
export function number({box},o,c,n,x,y,z,h,roof=false) {
  const segments = [[0,.44],[.25,.22],[.25,-.22],[0,-.44],[-.25,-.22],[-.25,.22],[0,0]];
  for (const [i,[dx,dy]] of segments.entries()) if (digits[n] & (1<<i)) {
    const w = h*(dx ? .14 : .55), d = h*(dx ? .46 : .13);
    if (roof) box(o,c,x+dx*h,y,z-dy*h,w,.009,d);
    else box(o,c,x+dx*h,y+dy*h,z,w,d,.009);
  }
}

export function visor({ pad, box },o,x,y,z,w,h,broken=false,friendly=false) {
  pad(o,ink,x,y,z,w,h,.12);
  pad(o,glass,x,y,z+.029,w*.91,h*.81,.087);
  box(o,sky,x-w*.27,y+h*.29,z+.075,w*.21,h*.063,.012);
  for (const s of sides) {
    if (broken) {
      for (const t of sides) box(o,cream,x+s*w*.21,y,z+.08,w*.05,h*.57,.022,0,0,t*.79);
    } else {
      const dx = x+s*w*.2;
      pad(o,friendly?sky:gold,dx,y-.02*h,z+.08,w*.135,h*.52,.042,0,0,s*(friendly?-.13:-.43));
      box(o,cream,dx-.019*w,y+.09*h,z+.102,w*.058,h*.18,.012);
    }
  }
}

export function wheel({drum, box},o,s,x,y,z,r,width,hub) {
  const edge = s*(x+width*.5);
  drum(o,ink,s*x,y,z,r*2,width,r*2,0,0,pi/2);
  drum(o,steel,edge,y,z,r*1.53,.034,r*1.53,0,0,pi/2);
  drum(o,navy,edge+s*.018,y,z,r*1.16,.034,r*1.16,0,0,pi/2);
  drum(o,hub,edge+s*.04,y,z,r*.67,.035,r*.67,0,0,pi/2);
  box(o,cream,edge+s*.059,y+r*.17,z,.012,.08*r,.21*r);
}
