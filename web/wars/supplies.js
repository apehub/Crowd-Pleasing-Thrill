// Shared miniatures for the supply drops. None of these display meshes participates in pickup tests.
import * as T from 'three';
import { tailor, loft } from './scout.js';

const ink = 0x1f3247, mint = 0x48e3be, cream = 0xfff4d7, gold = 0xffb42a, orange = 0xff6539;
const paint = new T.MeshStandardMaterial({ vertexColors:true, roughness:.62 });
const cache = new Map();
function miniature(name, build) {
  if (!cache.has(name)) {
    const o = new T.Group(), kit = tailor(paint);
    o.name = name; build(o,kit); kit.finish(); cache.set(name,o);
  }
  return cache.get(name).clone();
}

export function signal(text, fill) {
  const c = document.createElement('canvas'); c.width = 256; c.height = 128;
  const ctx = c.getContext('2d');
  ctx.lineJoin = 'round'; ctx.lineWidth = 10; ctx.strokeStyle = '#13263d'; ctx.fillStyle = fill;
  ctx.beginPath();ctx.moveTo(20,10);ctx.lineTo(236,10);ctx.lineTo(223,89);ctx.lineTo(146,89);
  ctx.lineTo(128,118);ctx.lineTo(110,89);ctx.lineTo(8,89);ctx.closePath();ctx.fill();ctx.stroke();
  ctx.font = '900 59px "Microsoft YaHei", sans-serif'; ctx.textAlign = 'center';ctx.fillStyle = ctx.strokeStyle;
  ctx.fillText(text,125,70);
  const t = new T.CanvasTexture(c); t.flipY = false; t.colorSpace = T.SRGBColorSpace; return t;
}

// A flared rim and recessed stamped star on both sides of the token.
function token(o, {add}) {
  add(o,'rim',0xe68a21,new T.CylinderGeometry(.215,.215,.074,16),0,0,0,Math.PI/2);
  for (const s of [-1,1]) {
    add(o,'coin',gold,new T.CylinderGeometry(.187,.187,.014,16),0,0,.037*s,Math.PI/2);
    const star = new T.Shape();
    for (let i=0; i<10; i++) {
      const a = i*Math.PI/5, r = i%2 ? .069 : .153;
      if (!i) star.moveTo(0,r); else star.lineTo(Math.sin(a)*r,Math.cos(a)*r);
    }
    add(o,'star',cream,new T.ExtrudeGeometry(star,{depth:.01,bevelEnabled:false}),0,0,.044*s,0,s<0 ? Math.PI : 0);
  }
}
function box(o, {pad,add}, k) {
  const health = k < 5, color = [0x18ad95,0x13c2ad,0x57d680,0xff6272,gold,0x37b76e,0x459bf3,0xa877eb][k];
  pad(o,'lower shell',ink,0,-.022,0,.293,.167,.206);
  pad(o,'enamel',color,0,-.016,0,.304,.117,.213);
  pad(o,'lid',cream,0,.132,0,.313,.047,.224);
  pad(o,'lid insert',color,0,.176,0,.251,.011,.191);
  for (const s of [-1,1]) {
    pad(o,'clamp',ink,s*.211,.028,0,.025,.15,.222);
    pad(o,'catch',gold,s*.211,.09,.223,.038,.034,.013);
    pad(o,'label',ink,0,-.016,s*.212,.112,.105,.014);
    if (health) {
      pad(o,'cross',cream,0,-.016,s*.227,.028,.084,.01);
      pad(o,'cross',cream,0,-.016,s*.227,.084,.028,.011);
    } else for (let i=0;i<k-4;i++) {
      pad(o,'bars',cream,(i-(k-5)*.5)*.053,-.016,s*.229,.016,.069,.009,-.19);
    }
  }
  if (health) {
    pad(o,'plus',cream,0,.189,0,.033,.009,.132);
    pad(o,'plus',cream,0,.19,0,.132,.009,.033);
  } else {
    const n = k-5;
    add(o,'seal',cream,new T.CylinderGeometry(.143,.143,.014,n===0?8:n===1?4:3),0,.193,0);
    add(o,'seal core',ink,new T.CylinderGeometry(.072,.072,.016,n===0?8:n===1?4:3),0,.196,0);
  }
  if (k===3 || k===4) for(const s of [-1,1]) for(let i=0;i<3;i++) {
    pad(o,'wings',i===0 ? gold : cream,(.409-i*.034)*s,.12-i*.072,0,.137-i*.028,.03,.037,s*.43);
  }
}
export function dressItem(actor, kind, special) {
  const coin = kind === 8;
  const obj = miniature('drop-'+kind, (o, kit) => coin ? token(o,kit) : box(o,kit,kind));
  actor.obj.add(obj);
  const size = [ .8, 1, 1.17, 1, 1.16, 1, 1, 1, 1 ][kind];
  actor.paintTick = a => {
    const t = special && a.length ? Math.min(1,a.time/a.length) : 0;
    const crack = special && kind < 3;
    obj.position.y = (coin ? .21 : .09) + (crack ? .36*Math.sin(t*Math.PI) : t*(coin ? .92 : 1.6));
    obj.rotation.y = coin ? a.time*4 : 0;
    obj.rotation.x = crack ? t*4 : 0;
    obj.scale.setScalar(size*(1-Math.pow(t,3))*(1+.27*Math.sin(t*Math.PI)));
  };
  actor.paintTick(actor);
}

export function survivor() {
  const person = miniature('rescue', (o,{pad,oval,add}) => {
    const skin = 0xffbb85;
    for (const s of [-1,1]) {
      pad(o,'shoe',ink,s*.06,.063,.011,.04,.065,.054);
      const arm = new T.Group(); arm.name = 'salute'+s; arm.position.set(s*.092,.254,0);o.add(arm);
      oval(arm,'sleeve',mint,0,.055,0,.038,.079,.038);
      oval(arm,'mitten',cream,0,.132,0,.041,.047,.041);
    }
    add(o,'jacket',0x168980,loft([[.098,.086,.072],[.164,.094,.077],[.245,.113,.079],[.288,.072,.062]],.78,12));
    pad(o,'scarf',gold,0,.28,0,.096,.025,.086);
    oval(o,'face',skin,0,.375,0,.114,.115,.105);
    for (const s of [-1,1]) oval(o,'eyes',ink,s*.041,.364,.098,.011,.016,.008);
    oval(o,'cap',mint,0,.46,-.009,.133,.079,.126);
    oval(o,'peak',cream,0,.418,.048,.146,.019,.137);
    pad(o,'patch',orange,0,.46,.115,.029,.024,.007);
  });
  const arms = [-1,1].map(s => person.getObjectByName('salute'+s));
  person.wave = t => {
    const wave = Math.sin(t*.31);
    arms[0].rotation.z = .75+wave*.55; arms[1].rotation.z = -.75+wave*.55;
    person.rotation.x = -.21; person.rotation.y = .23*wave;
    person.position.y += .06*Math.abs(wave);
  };
  return person;
}

// Both toy props are authored along +Z and placed by the visual hand, not by the simulation.
export function prop(big) {
  const o = miniature(big?'comet':'skipper', (root,{pad,add,oval}) => {
    const shell = big ? orange : 0x299ba7;
    const tube = (color,z,r,d) => add(root,'band',color,new T.CylinderGeometry(r,r,d,10),0,0,z,Math.PI/2);
    pad(root,'shell',ink,0,0,.135,.062,.068,.229);
    pad(root,'panel',cream,0,.005,.163,.067,.065,.147);
    pad(root,'inlay',shell,0,.015,.141,.071,.041,.118);
    for (const s of [-1,1]) for(let i=0;i<3;i++) pad(root,'gill',ink,.071*s,.011,.104+i*.045,.004,.02,.01,0,0,-.18);
    pad(root,'saddle',ink,0,-.063,.006,.036,.064,.04);
    oval(root,'light',gold,0,.073,.09,.035,.021,.061);
    if (big) {
      tube(ink,-.142,.102,.22); tube(shell,-.168,.108,.134); tube(cream,-.244,.117,.03);
      tube(ink,.322,.106,.29); tube(shell,.36,.116,.178); tube(gold,.443,.119,.03);
    } else {
      tube(ink,.349,.047,.146); tube(shell,.415,.063,.087); tube(cream,.445,.065,.017);
    }
    tube(ink,.469,big?.117:.072,.039); tube(gold,.49,big?.081:.042,.015);
    tube(0xfff6bb,.5,big?.052:.025,.012);
  });
  // A single material per prop so that flashes don't tint the rest of the supplies.
  o.children[0].material = paint.clone();
  return o;
}

export function canopy() {
  const o = miniature('sunrise', (root,{add,seam}) => {
    const N = 12, angle = 2*Math.PI/N;
    for (let i=0;i<N;i++) {
      const a = i*angle;
      const g = new T.SphereGeometry(1,4,7,a,angle,.06,1.43).scale(1.19,.81,1.19);
      const p = g.attributes.position;
      for (let j=0;j<p.count;j++) {
        const k = Math.sin(j%5*Math.PI/4)*Math.pow(1-g.attributes.uv.getY(j),2);
        p.setXYZ(j,p.getX(j)*(1+.05*k),p.getY(j)-.11*k,p.getZ(j)*(1+.05*k));
      }
      g.computeVertexNormals();
      add(root,'silk',i%2 ? cream : i%4 ? orange : 0x1fada9,g,0,1.92,0);
      const x = -Math.cos(a), z = Math.sin(a);
      seam(root,'cord',ink,.007,[[x*1.19,1.985,z*1.19],[x*.69,1.43,z*.63],[x*.18,.8,z*.1]]);
    }
    add(root,'cap',gold,new T.CylinderGeometry(.09,.17,.076,12),0,2.73,0);
  });
  o.children[0].material = paint.clone(); o.children[0].material.side = T.DoubleSide;
  return o;
}
