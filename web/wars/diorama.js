// Three pocket landscapes. All positions below are in the renderer's (+Y up) frame.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const cream = 0xffedc6, orange = 0xff7336, gold = 0xffb441, ink = 0x283951, teal = 0x19858a;
const { sin, cos, abs, min, max, floor, PI } = Math;
const clamp = x => max(0, min(1, x));
const mix = (a, b, t) => a + (b - a) * t;
const themes = [
  { name:'松风谷', low:0x4fba91, high:0xc2dc71, shade:0x278f78, trail:0xdab977, road:0x527282,
    stone:0x827e76, rock:0xafa48b, bank:0x92614a, edge:0x29918a, desk:0x345961 },
  { name:'赤陶驿', low:0xe89057, high:0xffcf82, shade:0xcf7047, trail:0xfada9d, road:0xbd6845,
    stone:0x9b493c, rock:0xd37449, bank:0x854039, edge:0xbc5340, desk:0x554656 },
  { name:'星霜岭', low:0x7b8ed4, high:0xc5ebf4, shade:0x7662af, trail:0x9ccde9, road:0x435c9b,
    stone:0x655a91, rock:0x8c8cc3, bank:0x49456c, edge:0x6959a2, desk:0x363f64 },
];

// Read the cropped sample lattice directly: no re-sampling, no height queries outside it.
// Each map has a full rectangular apron of 23s, with a small 24 tab along the south.
function survey(t) {
  let l = Infinity, r = 0, u = Infinity, b = 0;
  for (let i = 0; i < t.attr.length; i++) if (t.attr[i]) {
    const c = floor(i / t.nr), row = i % t.nr;
    l = min(l, c); r = max(r, c); u = min(u, row); b = max(b, row);
  }
  const step = t.cell, x0 = -t.ox - (r + t.c0) * step, z0 = t.oz + (u + t.r0) * step;
  const w = r - l + 1, d = b - u + 1, h = new Float32Array(w * d), a = new Uint8Array(w * d);
  const X = c => x0 + c * step, Z = j => z0 + j * step;
  const col = x => (x - x0) / step, row = z => (z - z0) / step;
  const index = (x, z) => Math.round(col(x)) + w * Math.round(row(z));
  for (let j = 0; j < d; j++) for (let c = 0; c < w; c++) {
    const i = (r - c) * t.nr + u + j;
    h[j*w+c] = -t.h[i] / t.hs; a[j*w+c] = t.attr[i];
  }
  function height(x, z) {
    const p = col(x), q = row(z), i = floor(p) + floor(q) * w, s = p % 1, v = q % 1;
    return mix(mix(h[i],h[i+1],s),mix(h[i+w],h[i+w+1],s),v);
  }
  return { w,d,h,a,X,Z,col,row,step,index,height, cx:X((w-1)/2),cz:Z((d-1)/2) };
}

// Centre of the painted pass, smoothed over nine cross-sections of attribute 22.
// The caravan trail is the only one without a paved bed; route it below the two buttes.
function route(n, m) {
  if (n === 1) return x => 1.8 + .31*x - 2.4*sin(x*.19) + 1.2*sin(x*.35);
  const { w,a,X,Z,col,row } = m, line = [];
  for (let i = 0; i < a.length; i++) if (a[i] === 22) {
    const j = floor(i/w), c = i%w, k = n === 0 ? c : j;
    (line[k] ??= []).push(n === 0 ? Z(j) : X(c));
  }
  const points = line.map(v => (v[0] + v[v.length-1]) / 2);
  const filtered = points.map((v,i) => {
    let total = 0, weight = 0;
    for (let j = -4; j <= 4; j++) { total += (points[i+j] ?? v) * (5-abs(j)); weight += 5-abs(j); }
    return total / weight;
  });
  const first = line.findIndex(Boolean), last = line.length-1;
  return s => {
    const p = max(first,min(last-.0001,n === 0 ? col(s) : row(s)));
    return mix(filtered[floor(p)], filtered[floor(p)+1], p%1);
  };
}

// Bake short-range ambient occlusion and a penumbra from the key at (-3,6,3).
// These are colour factors on the relief itself, not translucent shadow planes.
function relief(m) {
  const { w,d,h,step } = m, shade = new Float32Array(h.length).fill(1);
  const dirs = [1,-1,w,-w,w+1,w-1,1-w,-1-w];
  for (let j=1;j<d-1;j++) for (let c=1;c<w-1;c++) {
    const i = j*w+c, y = h[i], reach = min(c,j,w-1-c,d-1-j);
    let occlusion = 0, shadow = 0;
    for (const dir of dirs) {
      let horizon = 0;
      for (let k=1;k<=min(reach,8);k*=2) horizon = max(horizon,(h[i+dir*k]-y)/(step*k));
      occlusion += clamp((horizon-.1)*.68);
    }
    for (let k=1;k<=min(c,d-1-j,10);k++) {
      const delta = h[i+(w-1)*k] - y - 2*k*step;
      shadow = max(shadow,clamp(.5 + delta / (.26 + .13*k)));
    }
    shade[i] = (1-occlusion*.067)*(1-shadow*.32);
  }
  return shade;
}

// The error along a chord of a bilinear patch peaks at the midpoint and
// scales with |dx*dz|. Bisect the worst chord, never the straight lattice
// edges. Reuse midpoint vertices on both sides of every internal edge.
function triangulate(m, xyz, rgb) {
  const {w,d,h,step} = m, faces = [], splits = new Map();
  const error = (a,b) => abs((xyz[a*3]-xyz[b*3])*(xyz[a*3+2]-xyz[b*3+2]));
  function split(a,b,c,scale) {
    const x=error(a,b), y=error(b,c), z=error(c,a);
    if (max(x,y,z)*scale<=.02) { faces.push(a,b,c); return; }
    if (y>=max(x,z)) [a,b,c]=[b,c,a];
    else if (z>=max(x,y)) [a,b,c]=[c,a,b];
    const key=min(a,b)*1000000+max(a,b);
    let id=splits.get(key);
    if (id===undefined) {
      id=xyz.length/3; splits.set(key,id);
      const x=(xyz[3*a]+xyz[3*b])*.5, z=(xyz[3*a+2]+xyz[3*b+2])*.5;
      xyz.push(x,m.height(x,z),z);
      for (let k=0;k<3;k++) rgb.push((rgb[3*a+k]+rgb[3*b+k])*.5);
    }
    split(a,id,c,scale); split(id,b,c,scale);
  }
  for (let j=0;j<d-1;j++) for (let c=0;c<w-1;c++) {
    const i=j*w+c, bend=abs(h[i]+h[i+w+1]-h[i+1]-h[i+w])*.25;
    if (bend<=.02) faces.push(i,i+w,i+1,i+1,i+w,i+w+1);
    else {
      split(i,i+w,i+1,bend/(step*step));
      split(i+1,i+w,i+w+1,bend/(step*step));
    }
  }
  return faces;
}

function landscape(n, m, p, path, shade) {
  const {w,d,X,Z,h,a} = m, xyz = [], rgb = [], color = new THREE.Color();
  const dye = Object.fromEntries(Object.entries(p).filter(([,v]) => typeof v === 'number').map(([k,v]) => [k,new THREE.Color(v)]));
  const ochre = new THREE.Color(0xe39d5c), frost = new THREE.Color(0xe4f5ff), apron = new THREE.Color(ink);
  for (let j=0;j<d;j++) for (let c=0;c<w;c++) {
    const i = j*w+c, x = X(c), z = Z(j), y = h[i];
    xyz.push(x,y,z);
    const wave = .48*sin(x*.61 + .83*sin(z*.46)) + .34*cos(z*.83-x*.31) + .18*sin(x*1.62+z*1.23);
    const wash = .5 + .28*cos(x*.38+z*.24) + .22*wave;
    const distance = n === 2 ? abs(x-path(z)) : abs(z-path(x));
    const trail = n === 0 ? abs(x-1.9*sin(z*.32)-.19*z) : n === 1 ? abs(x+6*sin(z*.17)+5) : abs(z-2.6*sin(x*.28)+.09*x);
    const rise = max(abs(h[i-1]-h[i+1]),abs(h[i-w]-h[i+w]));
    color.copy(dye.low).lerp(dye.high,clamp((y-.35)*.18 + .4*wave + .25*wash)).lerp(dye.shade,clamp(.7-wash)*.74);
    // Broad bands of meadow / ochre slip / windblown ice, with broken margins.
    if (n === 1) color.lerp(dye.high,.19*clamp(2*sin(.97*z+.5*cos(x*.74)+.33*x)));
    if (n === 2) color.lerp(frost,clamp((y-2.1)*.95 + .45*wave));
    color.lerp(dye.trail,.76*clamp(1.9-trail+.42*wave));
    if (a[i]===21) color.lerp(dye.rock,.6);
    const outcrop = a[i]===26 || a[i]===24;
    if (rise>.21 || outcrop) {
      const strata = .5+.28*sin(8*y+wave)+.21*wave;
      const blend = outcrop ? 1 : clamp((rise-.21)*2.8);
      color.lerp(dye.stone,blend).lerp(dye.rock,blend*strata);
      if (n===2 && outcrop && rise<.23) color.lerp(frost,.65);
    }
    if (n === 1 && (x+.03)**2 + (z+1.36)**2 < 1.75 && y>1.5) {
      color.copy(dye.stone).lerp(ochre,y>2.76 ? .92 : y>2.44 ? .33 : y>2.19 ? .71 : .12);
    }
    if (a[i]===22 || (distance<1.43 && !outcrop && rise<.45)) {
      color.lerp(dye.trail,clamp((1.43-distance)*3.8));
      color.lerp(dye.road,clamp((1.1-distance)*6)*(n===1 ? .83 : 1));
    }
    if (a[i]===23 || y<.15) color.copy(apron).lerp(dye.edge,clamp(.55+y*.65));
    color.multiplyScalar(shade[i]*(.97+.055*wave+.06*wash)).toArray(rgb,3*i);
  }
  const g = new THREE.BufferGeometry();
  g.setIndex(triangulate(m,xyz,rgb));
  g.setAttribute('position',new THREE.Float32BufferAttribute(xyz,3));
  g.setAttribute('color',new THREE.Float32BufferAttribute(rgb,3));
  g.computeVertexNormals();
  return g;
}

// A few shared moulds, written straight into one triangle stream. No per-tree meshes.
function workshop() {
  const xyz = [], rgb = [], colour = new THREE.Color(), v = new THREE.Vector3();
  const cube = new THREE.BoxGeometry().toNonIndexed(), pebble = new THREE.DodecahedronGeometry(1);
  const moulds = new Map();
  function point(x,y,z,light=1) {
    xyz.push(x,y,z); rgb.push(colour.r*light,colour.g*light,colour.b*light);
  }
  function stamp(g,c,x,y,z,w,h,d,angle=0,tilt=0) {
    colour.set(c);
    const vertices = g.attributes.position, ca = cos(angle), sa = sin(angle), ct = cos(tilt), st = sin(tilt);
    for (let i=0;i<vertices.count;i++) {
      v.fromBufferAttribute(vertices,i);
      const a = v.x*w, b = v.y*h*ct - v.z*d*st, e = v.z*d*ct + v.y*h*st;
      point(x+a*ca+e*sa,y+b,z+e*ca-a*sa,1-.18*clamp(.45-v.y));
    }
  }
  function box(...args) { stamp(cube,...args); }
  function stone(...args) { stamp(pebble,...args); }
  function lathe(c,x,y,z,bottom,top,height,sides=8,angle=0,tilt=0) {
    const ratio = top/bottom, key = sides+':'+ratio;
    if (!moulds.has(key)) moulds.set(key,new THREE.CylinderGeometry(ratio,1,1,sides).toNonIndexed());
    stamp(moulds.get(key),c,x,y,z,bottom,height,bottom,angle,tilt);
  }
  function geometry() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.Float32BufferAttribute(xyz,3));
    g.setAttribute('color',new THREE.Float32BufferAttribute(rgb,3));
    g.computeVertexNormals();
    return g;
  }
  return { point,colour,box,stone,lathe,geometry };
}

// Clip each piece of enamel to the actual triangular facets. No floating paint,
// even at the bends. Input is a convex footprint, in either winding order.
function markings(n, m, path, shade, kit) {
  const {w,X,Z,col,row,h,a} = m;
  function paint(c, polygon) {
    let x0=Infinity,x1=-Infinity,z0=Infinity,z1=-Infinity;
    for (const [x,z] of polygon) { x0=min(x,x0); x1=max(x,x1); z0=min(z,z0); z1=max(z,z1); }
    kit.colour.set(c);
    for (let j=floor(row(z0));j<=floor(row(z1));j++) for (let i=floor(col(x0));i<=floor(col(x1));i++) {
      const id = j*w+i;
      if (a[id]===23 || a[id]===24 || abs(h[id]+h[id+w+1]-h[id+1]-h[id+w])>.08) continue;
      const l=X(i), r=X(i+1), u=Z(j), b=Z(j+1);
      for (const sign of [1,-1]) {
        let poly = polygon;
        for (const dist of [([x])=>sign>0 ? x-l : r-x, ([,z])=>sign>0 ? z-u : b-z, ([x,z])=>sign*(r+u-x-z)]) {
          if (!poly.length) break;
          const next = [];
          let prev = poly[poly.length-1], dp = dist(prev);
          for (const pt of poly) {
            const dc = dist(pt);
            if ((dp<0)!==(dc<0)) {
              const t = dp/(dp-dc);
              next.push([mix(prev[0],pt[0],t),mix(prev[1],pt[1],t)]);
            }
            if (dc>=0) next.push(pt);
            prev=pt; dp=dc;
          }
          poly=next;
        }
        for (let k=2;k<poly.length;k++) {
          const [x,z]=poly[0], [s,t]=poly[k-1], [u,v]=poly[k];
          const area = (s-x)*(v-z)-(t-z)*(u-x);
          if (abs(area)<1e-9) continue;
          for (const [px,pz] of area<0 ? [poly[0],poly[k-1],poly[k]] : [poly[0],poly[k],poly[k-1]]) {
            const dx = col(px)-i, dz = row(pz)-j;
            const y = sign>0 ? h[id]*(1-dx-dz) + dx*h[id+1] + dz*h[id+w]
              : h[id+w+1]*(dx+dz-1) + (1-dx)*h[id+w] + (1-dz)*h[id+1];
            kit.point(px,y+.005,pz,shade[id]);
          }
        }
      }
    }
  }
  const alongX = n!==2, limit = alongX ? m.w : m.d;
  const start = (alongX ? X(7) : Z(6)), end = (alongX ? X(limit-8) : Z(limit-7));
  function strip(s,t,offset,width,c) {
    const pt = (u,v) => alongX ? [u,path(u)+v] : [path(u)+v,u];
    paint(c,[pt(s,offset),pt(t,offset),pt(t,offset+width),pt(s,offset+width)]);
  }
  for (let k=0;start+.4*k<end;k++) {
    const s=start+.4*k, t=min(s+.4,end);
    for (const side of [-1,1]) {
      strip(s,t,.78*side-.032,.064,n===1 ? 0xffce80 : cream);
      if (k%12<2) strip(s,t,side*1.07-.055,.11,k%12===0 ? orange : cream);
    }
    if (k%5<2) strip(s,t,-.044,.088,cream);
  }
  // Broken compass rose and local survey marks. Leave the centre free for the figure.
  function compass(x,z,r) {
    const pt = (angle,radius) => [x+r*radius*sin(angle),z-r*radius*cos(angle)];
    for (let i=0;i<64;i++) {
      const a=i*PI/32, b=(i+1)*PI/32;
      if (i%16>1 && i%16<14) paint(cream,[pt(a,.95),pt(a,1),pt(b,1),pt(b,.95)]);
      if (!(i%16)) {
        const c = i===0 ? orange : cream;
        paint(c,[pt(a-.112,.93),pt(a,1.21),pt(a+.112,.93),pt(a,.82)]);
        paint(c,[pt(a-.075,.74),pt(a,.49),pt(a+.075,.74)]);
      } else if (!(i%4)) paint(cream,[pt(a-.025,1.05),pt(a-.025,1.13),pt(a+.025,1.13),pt(a+.025,1.05)]);
    }
  }
  if (n===1) { compass(-3.15,-1.92,1.35); compass(11.5,-14.8,1.6); }
  else { compass(0,0,1.4); compass(...(n===0 ? [-17,-12,1.6] : [14,12,1.65])); }
}

function scenery(n,m,p,path,shade,kit) {
  const {box,stone,lathe} = kit, {height,index,X,Z,col,row,w,d,a,h} = m;
  let seed = 47021+n;
  const random = () => ((seed = (Math.imul(1664525,seed)+1013904223)>>>0) / 4294967296);
  function contact(x,z,r,strength=.42) {
    for (let j=max(0,floor(row(z-r)));j<=min(d-1,row(z+r));j++) {
      for (let c=max(0,floor(col(x-r)));c<=min(w-1,col(x+r));c++) {
        const q = clamp(1-((X(c)-x)**2+(Z(j)-z)**2)/(r*r));
        shade[c+j*w] *= 1-q*q*strength;
      }
    }
  }
  function pine(x,z,y,s) {
    const cold = n===2, turn = random();
    lathe(0x714437,x,y+.38*s,z,.19*s,.145*s,1.04*s,7);
    for (let k=0;k<3;k++) {
      const r=(.92-.16*k)*s, base=y+(.34+k*.48)*s, ht=(1.03-.06*k)*s;
      const c = (cold ? [0x374c82,0x347c9c,0x65b9ce] : [0x166c64,0x20987b,0x72be71])[k];
      lathe(c,x,base+ht/2,z,r,k===2 ? 0 : r*.17,ht,8,turn);
      if (cold) lathe(0xe3f7ff,x,base+ht*.69,z,r*.705,0,ht*.78,8,turn);
    }
    contact(x,z,s*1.22,.48); contact(x+.48*s,z-.48*s,s*1.36,.31);
  }
  function cactus(x,z,y,s) {
    lathe(0x398e78,x,y+.85*s,z,.24*s,.21*s,1.95*s,9);
    stone(0x67b97d,x,y+1.8*s,z,.225*s,.2*s,.225*s);
    for (const side of [-1,1]) {
      const v=y+(.9+side*.24)*s;
      lathe(0x358775,x+side*.24*s,v,z,.14*s,.14*s,.53*s,7,PI/2,side*1.3);
      lathe(0x53ac76,x+side*.47*s,v+.32*s,z,.15*s,.12*s,.66*s,7);
      stone(side>0 ? orange : 0x9bd376,x+side*.47*s,v+.64*s,z,.13*s,.105*s,.13*s);
    }
    contact(x,z,.85*s); contact(x+.42*s,z-.42*s,.94*s,.28);
  }
  // The large silhouettes sit on existing crests; their crowns replace, rather
  // than stack on top of, the conical heights in the lattice.
  const peaks = [
    [[-23.09,-22.63],[-21.09,-20.93],[-18.55,-19.63],[20.62,-20.39],[-13.91,-5.65],[-8.14,15.03],[20.83,15.73],[5.46,18.73]],
    [[-20.02,-22.03],[-17.24,11.24],[-21.03,22.13],[19.02,22.78]],
    [[-22.51,-21.18],[20.05,-21.4],[22.35,-18.17],[15.18,20.78],[22.91,20.99],[20.06,22.42],[21.76,23.43]],
  ][n];
  for (const [x,z] of peaks) {
    let base = Infinity, top = -Infinity;
    for (let i=0;i<12;i++) {
      const b=i*PI/6;
      base=min(base,height(x+.83*cos(b),z+.83*sin(b)));
      top=max(top,height(x+.16*cos(b),z+.16*sin(b)));
    }
    if (n===1) cactus(x,z,base,1.12);
    else pine(x,z,base,max(.78,min(1.2,(top-base+.48)/2.2)));
  }
  function flag(x,z,y,scale=1) {
    lathe(ink,x,y+.63*scale,z,.038,.032,1.4*scale,6);
    lathe(gold,x,y+1.36*scale,z,.068,.048,.105,7);
    box(orange,x+.314*scale,y+1.095*scale,z,.61*scale,.348*scale,.05);
    box(cream,x+.217*scale,y+1.095*scale,z,.084*scale,.35*scale,.058);
    box(orange,x+.65*scale,y+1.036*scale,z,.15*scale,.23*scale,.048);
  }
  // Two long, diagonal ranger greenhouses: wrap the measured ridges in folded
  // roofs, clerestories and bright copper seams, with a separate entrance bay.
  if (n===0) for (const [x,z,roof,colour] of [[6.19,-15.26,4.99,0x298a86],[13.56,-14.08,5.05,0xcb5637]]) {
    const angle=PI/4;
    function panel(c,u,y,v,l,h,b,r=0) {
      box(c,x+(u+v)*Math.SQRT1_2,y,z+(v-u)*Math.SQRT1_2,l,h,b,angle,r);
    }
    panel(0xf4cf98,0,3.34,0,6.9,1.43,4.26);
    panel(ink,0,2.86,0,6.99,.28,4.32);
    panel(ink,0,4.015,0,7.14,.15,4.52);
    for (const side of [-1,1]) {
      for (let k=-3;k<=3;k++) {
        panel(ink,k*.935,3.5,2.14*side,.76,.62,.055);
        panel(k===0 ? orange : 0x71cbca,k*.935,3.54,2.17*side,.63,.39,.025);
      }
      const slope=.365*side;
      panel(colour,0,roof-.42,1.1*side,7.24,.2,2.44,slope);
      for (let k=-3;k<=3;k++) panel(k===0 ? cream : ink,k*1.08,roof-.304,1.14*side,.055,.038,2.38,slope);
      panel(cream,0,roof-.8,2.26*side,7.3,.14,.12);
      panel(teal,3.49*side,3.28,0,.09,1.19,1.28);
      panel(gold,3.56*side,3.86,0,.18,.12,1.5);
    }
    panel(orange,0,roof+.082,0,7.32,.16,.26);
    panel(ink,1.78,roof+.06,-.37,.58,.62,.58);
    panel(cream,1.78,roof+.385,-.37,.7,.095,.7);
    flag(x-1.7,z+1.7,roof,.81);
  }
  if (n===1) {
    // Sun-baked cairns and a turquoise band around the two existing spires.
    for (const [x,z,y,r] of [[-6.81,-1.49,2.91,.43],[-.03,-1.36,3,.54],[16.36,-21.48,5.1,.51]]) {
      lathe(0xaa523c,x,y-.12,z,r*1.48,r,.41,7,.35);
      lathe(teal,x,y+.095,z,r*.97,r*.94,.07,7,.35);
      lathe(cream,x,y+.164,z,r*.92,r*.82,.07,7,.35);
      for (let k=0;k<3;k++) stone(k===2 ? gold : p.rock,x+.04*k,y+.254+k*.128,z,r*(.62-.13*k),.105,r*(.46-.09*k),k);
      contact(x,z,r*3);
    }
    flag(18.02,-21.57,3.76);
  }
  if (n===2) {
    // Observatory terraces and a smaller radio relay on the isolated eastern plinth.
    for (const [x,z,y,r] of [[-16.48,-18.28,6.48,.83],[-11.87,-17.75,4.96,1.0],[6.13,-6.84,2.98,.98]]) {
      lathe(ink,x,y+.02,z,r,r,.21,12);
      lathe(cream,x,y+.16,z,r,r*.94,.11,12);
      lathe(0x20608a,x,y+.36,z,r*.88,r*.88,.35,12);
      lathe(0x5abedf,x,y+.42,z,r*.892,r*.892,.09,12);
      lathe(orange,x,y+.54,z,r*.93,r*.93,.075,12);
      lathe(0xe4efff,x,y+.71,z,r*.94,r*.67,.29,12);
      lathe(0xbad9f7,x,y+.94,z,r*.67,r*.33,.18,12);
      lathe(ink,x,y+1.1,z,r*.32,r*.27,.17,10);
      lathe(gold,x,y+1.25,z,.11,.067,.2,8);
    }
    flag(-16.31,-16.6,4.96,.84);
  }

  // Small groups instead of white noise: tufts, flower heads, basalt chips or
  // three-point frost crystals. Only a few centimetres of relief on the paths.
  function scatter(x,z,s,flower) {
    const id=index(x,z), y=height(x,z);
    if (a[id]!==1 || abs(h[id-1]-h[id+1])+abs(h[id-w]-h[id+w])>.22) return;
    const dist=n===2 ? abs(x-path(z)) : abs(z-path(x));
    if (dist<1.4 || x*x+z*z<2.8) return;
    contact(x,z,.44*s,.33);
    const turns=random()*PI, c=(n===0 ? 0x248766 : n===1 ? 0xb85f43 : 0x6571ab);
    if (flower) {
      const tips=[0xbfe56a,0x65b280,0x89e1f2];
      for (let k=-1;k<=1;k++) {
        const radius=s*(k===0 ? .083 : .065), wide=s*(k===0 ? .235 : .17);
        lathe(k===0 ? tips[n] : (n===1 ? 0x418775 : c),x+sin(turns)*k*.09*s,y+wide*.33,z+cos(turns)*k*.09*s,radius,0,wide,4,turns,k*.68);
      }
      if (random()<.47) stone(random()<.57 ? cream : gold,x,y+.207*s,z,.062*s,.06*s,.062*s);
    } else {
      const r=s*.153;
      stone(random()<.32 ? c : p.rock,x,y,z,r*1.2,r*.73,r,turns);
      stone(n===2 ? 0xb1e2ef : p.stone,x+.21*s,y-.012,z+.06*s,r*.58,r*.51,r*.49,turns);
    }
  }
  for (let i=0;i<175;i++) {
    const x=m.cx+(random()-.5)*43, z=m.cz+(random()-.5)*43, herbs=random()<.59;
    const s=.74+random()*.58;
    scatter(x,z,s,herbs);
    for (let k=0;k<3;k++) scatter(x+random()*1.7-.85,z+random()-.5,s*(.33+random()*.51),herbs);
  }
  // Deliberate accents in the initial, much closer follow view.
  for (const [x,z] of [[-4.8,1.25],[4.4,2.95],[-2.82,3.5],[2.95,-3.75],[5.55,-.49],[-5.13,-3.5]]) {
    scatter(x,z,1.42,true); scatter(x+.36,z+.17,.94,false); scatter(x-.37,z-.068,.91,true);
  }
  // Low waystones on the small non-footing islands, never on clear ground.
  const posts = [[[-11.94,2.33],[21.03,-.77],[-9.94,15.23],[-6.01,16.93],[9.84,18.03]],
    [[-21.21,-12.08],[-16.37,-7.25],[3.71,-5.18],[5.68,-2.84],[22.24,14.93],[21.63,22.53]],
    [[-14.23,-7.46],[11.26,-6.5],[-20.99,22.53],[-2.25,11.07],[1.43,11.72]]][n];
  for (const [x,z] of posts) if (a[index(x,z)]===24) {
    const y=height(x,z);
    box(ink,x,y+.105,z,.19,.46,.19);
    box(orange,x,y+.345,z,.46,.18,.17);
    box(cream,x-.09,y+.35,z,.11,.187,.18);
    contact(x,z,.43);
  }
  return {pine,cactus,flag};
}

const tableY = -2.58;

// Sweep a stepped section around *every* perimeter sample. At the four corners
// the inner ring contracts to a single point and the remaining rings fan around it.
function plinth(n,m,p,kit,props) {
  const {w,d,h,X,Z,cx,cz} = m, {colour,point,box,lathe,stone} = kit;
  const rx=X(w-1)-cx, rz=Z(d-1)-cz;
  const rings = [[0,0,ink],[.19,-.55,p.edge],[.32,-.31,ink],[.46,-.21,p.edge],
    [1.72,-.21,cream],[1.81,-.21,cream],[1.98,-.34,p.edge],[2.03,-.48,ink],
    [2.03,-.69,p.edge],[2.03,-1.35,ink],[2.03,-1.48,cream],[1.96,-1.55,ink],
    [1.89,-1.59,ink],[1.89,-1.97,p.bank],[1.79,-2.14,ink],[1.57,-2.19,ink],[1.57,tableY,ink]];
  const outline=[];
  function sample(i,j,t) {
    const x=X(i),z=Z(j);
    outline.push(rings.map(([r,y]) => [x+r*sin(t),r ? y : h[j*w+i],z-r*cos(t)]));
  }
  for (let side=0;side<4;side++) {
    const len=(side%2 ? d : w)-1, angle=side*PI/2;
    for (let k=0;k<len+6;k++) {
      const l=min(k,len);
      sample([l,w-1,w-1-l,0][side],[0,l,d-1,d-1-l][side],angle+max(0,k-l)*PI/12);
    }
  }
  const emit=(v,s) => point(v[0],v[1],v[2],s);
  for (let k=0;k<outline.length;k++) {
    const a=outline[k], b=outline[(k+1)%outline.length];
    for (let i=0;i<rings.length-1;i++) {
      const lo=i===3 ? .6 : 1, hi=i===3 ? .96 : 1;
      colour.set(rings[i][2]);
      if (a[i][0]!==b[i][0] || a[i][2]!==b[i][2]) { emit(a[i],lo); emit(b[i],lo); emit(a[i+1],hi); }
      emit(b[i],lo); emit(b[i+1],hi); emit(a[i+1],hi);
    }
    colour.set(ink);
    emit(a.at(-1),1); emit(b.at(-1),1); point(cx,tableY,cz);
  }
  // Brass corner sockets with a slotted fastener and coloured enamel index.
  for (const sx of [-1,1]) for (const sz of [-1,1]) {
    const x=cx+sx*(rx+.78), z=cz+sz*(rz+.78);
    lathe(ink,x,-.167,z,.49,.46,.127,12);
    lathe(gold,x,-.092,z,.4,.36,.075,12);
    lathe(cream,x,-.041,z,.26,.241,.047,12);
    box(ink,x,-.015,z,.33,.021,.06,.78*sx*sz);
    for (const k of [1,2,3]) {
      box(k===1 ? cream : orange,x-sx*(k*.34+.95),-.207,z,.197,.027,.65,.27*sx*sz);
      box(k===1 ? cream : orange,x,-.207,z-sz*(k*.34+.95),.65,.027,.197,.27*sx*sz);
    }
  }
  for (const side of [-1,1]) {
    for (let i=-23;i<=23;i++) {
      const c=i%5===0 ? gold : cream, l=i%5===0 ? .37 : .16;
      box(c,cx+i,-.205,cz+side*(rz+1.57-l/2),.05,.021,l);
      box(c,cx+side*(rx+1.57-l/2),-.205,cz+i,l,.021,.05);
    }
    // Recessed numbered registration plaques: one to three notches per map.
    box(ink,cx,-.16,cz+side*(rz+1.13),4.9,.125,.97);
    for (let k=0;k<=n;k++) box(cream,cx+(k-n/2)*.42,-.084,cz+side*(rz+1.13),.19,.043,.57,-.32);
    for (const s of [-1,1]) box(orange,cx+s*1.85,-.085,cz+side*(rz+1.13),.63,.043,.17);
  }
  // Scenic clusters live on the shelf, off the playable lattice. Lower the
  // southern row so even a character at the front edge stays visible.
  const {pine,cactus,flag} = props;
  for (const side of [-1,1]) {
    for (const z of [-20,-13,-4,5,16]) {
      const x=cx+side*(rx+.92), zz=cz+z+side*1.28;
      (n===1 ? cactus : pine)(x,zz,-.21,.89+.2*sin(z));
      (n===1 ? cactus : pine)(x+.33,zz+1.24,-.21,.54);
      stone(p.rock,x-.2,-.15,zz-1.03,.42,.48,.61,.28);
    }
    for (const u of [6,12,19]) {
      const x=cx+side*u;
      for (let i=0;i<3;i++) {
        const z=cz-rz-.95+.26*cos(i*2);
        if (n!==1 || u!==12) (n===1 ? cactus : pine)(x+i*1.22,z,-.21,.75+.59*sin(i+u));
        stone(i===1 ? p.stone : p.rock,x+i*.69,-.18,cz+rz+.94,.52,.27+.17*i,.51,u+i);
      }
    }
  }
  if (n===1) for (const side of [-1,1]) {
    const x=cx+side*12+.95, z=cz-rz-.93;
    box(0xd98055,x,.76,z,3.95,1.97,1.46);
    box(cream,x,1.82,z,4.15,.21,1.58);
    box(0xce6948,x-side*1.13,2.26,z,1.47,.72,1.25);
    box(cream,x-side*1.13,2.65,z,1.61,.125,1.43);
    box(ink,x,.48,z+.742,.74,1.38,.055);
    for (const s of [-1,1]) box(teal,x+s*1.22,.76,z+.744,.56,.69,.06);
    for (let j=-4;j<=4;j++) box(j%2 ? cream : orange,x+j*.42,1.38,z+.984,.416,.12,.66,0,.28);
    flag(x+.43,z,1.93);
  }
}

// A cutting mat rather than a backdrop quad. A small mipmapped swatch keeps the
// drafting grid calm at grazing angles, and the rounded contact shadow is baked
// into the mat vertices. The last band extends past the camera's far plane.
function desk(m,p) {
  const size=256, pixels=new Uint8Array(size*size*4);
  for (let j=0;j<size;j++) for (let i=0;i<size;i++) {
    const x=min(i,size-i), z=min(j,size-j), id=(j*size+i)*4;
    const cross=(x<2 && z<9)||(z<2 && x<9);
    const tick=(x<4 && j%32===0)||(z<4 && i%32===0);
    const line=x===0 || z===0 ? .12 : i%64===0 || j%64===0 ? .05 : 0;
    const v=floor(157+(cross ? 86 : tick ? 57 : line*360)+2*sin(.38*i+.07*j));
    pixels[id]=pixels[id+1]=pixels[id+2]=v; pixels[id+3]=255;
  }
  const map=new THREE.DataTexture(pixels,size,size);
  map.wrapS=map.wrapT=THREE.RepeatWrapping; map.generateMipmaps=true;
  map.minFilter=THREE.LinearMipmapLinearFilter; map.magFilter=THREE.LinearFilter; map.needsUpdate=true;
  const xyz=[],rgb=[],uv=[],faces=[],color=new THREE.Color(p.desk);
  const rim = Array.from({length:17},(_,i) => 24+i*.5);
  const positions = [-400,...rim.map(x => -x).reverse(),0,...rim,400], w=positions.length;
  for (let j=0;j<w;j++) for (let i=0;i<w;i++) {
    const x=positions[i], z=positions[j], a=j*w+i;
    const dx=max(0,abs(x-.54)-(m.cx-m.X(0))), dz=max(0,abs(z+.54)-(m.cz-m.Z(0)));
    const q=clamp((Math.sqrt(dx*dx+dz*dz)-1.38)*.29), light=.4+q*q*(3-2*q)*1.21;
    xyz.push(x+m.cx,tableY+.001,z+m.cz); rgb.push(color.r*light,color.g*light,color.b*light);
    uv.push(x/8,z/8);
    if (i<w-1 && j<w-1) faces.push(a,a+w,a+1,a+1,a+w,a+w+1);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(xyz,3)); g.setIndex(faces);
  g.setAttribute('color',new THREE.Float32BufferAttribute(rgb,3));
  g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
  const mesh = new THREE.Mesh(g,new THREE.MeshBasicMaterial({map,vertexColors:true}));
  mesh.name='Drafting mat'; return mesh;
}

export function buildDiorama(n, terrain) {
  const root = new THREE.Group(), p = themes[n], m = survey(terrain);
  const path=route(n,m), shade=relief(m), kit=workshop();
  const props=scenery(n,m,p,path,shade,kit);
  const field=landscape(n,m,p,path,shade);
  markings(n,m,path,shade,kit);
  const frame=workshop();
  plinth(n,m,p,frame,props);
  const details=kit.geometry();
  const material=new THREE.MeshLambertMaterial({vertexColors:true,flatShading:true});
  root.name=p.name;
  const ground=new THREE.Mesh(field,material); ground.name='Relief'; ground.receiveShadow=true;
  const model=new THREE.Mesh(mergeGeometries([details,frame.geometry()]),material);
  model.name='Scenery and enamel plinth'; model.receiveShadow=true;
  root.add(ground,model,desk(m,p));
  return root;
}
