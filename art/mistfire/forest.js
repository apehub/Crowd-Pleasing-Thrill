const $=id=>document.getElementById(id), scene=new T.Scene(),camera=new T.PerspectiveCamera(48,1,.09,150),renderer=new T.WebGLRenderer({canvas:$('field'),antialias:true});
scene.background=new T.Color(0xffdbac);scene.fog=new T.FogExp2(0xadcac1,.032);
const sun=new T.DirectionalLight(0xffdfaa,2.14);sun.position.set(-9,15,7);scene.add(sun,new T.HemisphereLight(0xc8efff,0xd4ac90,1.72));
const hero=new T.Group();scene.add(hero);hero.add(figures[0]);figures[0].scale.setScalar(.018);mats.Homespun.color.setRGB(.61,.64,.54);mats.Brass.color.setHex(0xd8a458);
let seed=702;const rand=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296),tau=2*PI;
const geo={rock:new T.DodecahedronGeometry(1),gem:new T.OctahedronGeometry(1),box:new T.BoxGeometry(),pole:new T.CylinderGeometry(1,1,1,10),cone:new T.ConeGeometry(1,1,8),disc:new T.CylinderGeometry(1,1,1,80),ring:new T.RingGeometry(.965,1,80).rotateX(-PI/2),ball:new T.SphereGeometry(1,14,10)};
const materials=new Map();function paint(c){if(!materials.has(c))materials.set(c,typeof c==='string'?new T.MeshBasicMaterial({color:c}):new T.MeshStandardMaterial({color:c,flatShading:true}));return materials.get(c)}
function obj(group,k,c,x,y,z,w,h,d){let m=new T.Mesh(geo[k],paint(c));group.add(m);m.position.set(x,y,z);m.scale.set(w,h,d);return m}
const batches={};function prop(k,c,x,y,z,w,h,d,turn=0,lean=0){let a=batches[k]??=[];a.push([new T.Matrix4().compose(V(x,y,z),new T.Quaternion().setFromEuler(new T.Euler(0,turn,lean,'YXZ')),V(w,h,d)),new T.Color(c)])}
function radial(a,r){return [sin(a)*r,cos(a)*r]}
const floor=new T.PlaneGeometry(200,200,200,200).rotateX(-PI/2),pos=floor.attributes.position,colors=[];
for(let i=0;i<pos.count;i++){
 const x=pos.getX(i),z=pos.getZ(i),r=Math.hypot(x,z),f=sin(.7*x+sin(z))*.2+cos(z*.45)*.18+rand()*.32;
 pos.setY(i,r<17?-.06:r<21?-.75:max(-.35,(r-23)*.08*(1+sin(.16*x)*cos(.22*z))+f));
 colors.push(...new T.Color(0x48765b).lerp(new T.Color(0xc6a472),T.MathUtils.clamp(f+.32+(abs(sin(3*Math.atan2(x,z)))<.15?.4:0),0,1)).toArray())
}floor.setAttribute('color',new T.Float32BufferAttribute(colors,3));floor.computeVertexNormals();scene.add(new T.Mesh(floor,new T.MeshStandardMaterial({vertexColors:true,flatShading:true})));
obj(scene,'disc',0x40989b,0,-.21,0,21.5,.05,21.5);
for(let i=0;i<360;i++){let a=tau*rand(),[x,z]=radial(a,17.5+rand()*3.3);prop('box',0xaff7db,x,-.17,z,.15+rand(),.012,.045,a)}
for(let i=0;i<550;i++){
 let a=rand()*tau,r=27+rand()*63,[x,z]=radial(a,r),h=5+rand()*13;
 if(i<36)prop('cone',0x38515b,x,5,z,13,17+rand()*33,14,a);
 prop('pole',0x503d32,x,h*.28,z,h*.036,h*.7,h*.036);
 for(let j=0;j<3;j++)prop('cone',[0x133f40,0x21584d,0x387464][j],x,h*(.42+j*.2),z,h*(.27-j*.047),h*.58,h*(.27-j*.047),a)
}
for(let i=0;i<2100;i++){
 let a=tau*rand(),r=rand()<.72?14.8+rand()*2:5+rand()*10,[x,z]=radial(a,r),s=.06+rand()*.27;
 if(i%5===0)prop('rock',r>16?0x576457:0x877458,x,-.065,z,s*1.45,s*(r>16?1.8:.36),s,a);
 else prop('cone',i%7?0x699345:0xe4be65,x,0,z,.055,s*1.6,.08,a,rand()-.5)
}
prop('disc',0x545755,0,-.078,0,5,.18,5);
for(let r of [1.2,3.6,4.72,16])obj(scene,'ring',r===16?0xd6bd76:0xc69d58,0,r===16?-.036:.024,0,r,1,r);
const flames=[];
for(let i=0;i<12;i++){
 let a=i*tau/12,[x,z]=radial(a,4.16);prop('gem',0xffcf73,x,.033,z,.21,.03,.41,a);
 [x,z]=radial(a,17.1);const post=(k,c,y,w,h,d,dx=0,dz=0,l=0)=>prop(k,c,x+dx*cos(a)-dz*sin(a),y,z-dx*sin(a)-dz*cos(a),w,h,d,a,l);
 post('pole',0x653927,1.48,.34,3.5,.34);for(let y of [.2,1.43,2.88])post('pole',0xd39742,y,.39,.14,.39);
 post('box',0x9d492e,2.2,.8,.94,.77);for(let side of [-1,1])post('box',0xffc054,2.29,.28,.1,.08,.2*side,.41,side*.3);
 post('box',0x512e23,2.85,2.35,.14,.16);post('box',0xb53127,1.99,.53,1.7,.07,.82);post('gem',0xffc165,1.94,.2,.33,.04,.82,.05);
 post('rock',0x302f31,3.21,.59,.31,.59);flames.push(obj(scene,'gem','#ff842e',x,3.83,z,.35,.8,.35));obj(scene,'gem','#ffec82',x,3.65,z,.4,.42,.4);
 if(i%2===0){a+=.19;[x,z]=radial(a,24);post('pole',0x955938,1.58,2.6,3.7,2.6);post('cone',0xb37b3b,4.38,3.7,2.7,3.7);post('cone',0xe0a84a,5.3,2.5,2.6,2.5);post('box',0x31221d,1.34,1.28,2.7,.36,0,2.55);for(let s of [-1,1])post('box',0xffbc51,2.05,.69,.76,.5,s*1.57,2.07)}
}
for(const [k,items] of Object.entries(batches)){let mesh=new T.InstancedMesh(geo[k],paint(0xffffff),items.length);items.forEach(([m,c],i)=>{mesh.setMatrixAt(i,m);mesh.setColorAt(i,c)});scene.add(mesh)}
const motes=new T.Points(new T.BufferGeometry().setFromPoints(Array.from({length:430},()=>V(rand()*44-22,rand()*6,rand()*44-22))),new T.PointsMaterial({color:0xffdf87,size:.064}));scene.add(motes);
const shade=new T.MeshBasicMaterial({color:0x132629,transparent:true,opacity:.46,depthWrite:false});function shadow(size){let o=obj(scene,'disc',0,0,.07,0,size,.008,size*.76);o.material=shade;return o}const heroShade=shadow(.72);
function demon(king){let g=new T.Group(),feet=[],dark=0x292337,bone=0xe4c594;
 const put=(...a)=>obj(g,...a);put('rock',dark,0,.48,0,.39,.43,.32);put('rock',king?0x662e68:0xb43028,0,.69,0,.53,.21,.46);put('rock',dark,0,1,0,.53,.46,.46);put('rock',bone,0,1,.27,.51,.41,.26);put('gem','#ff6836',0,1.23,.513,.074,.135,.06);
 for(let s of [-1,1]){
 feet.push(put('rock',dark,s*.21,.17,0,.18,.19,.23));put('rock',dark,s*.43,.46,.09,.17,.25,.21);
 put('rock',0x2b1823,s*.205,1,.477,.188,.124,.07).rotation.z=s*.36;put('gem','#ff5626',s*.205,1,.55,.106,.067,.032).rotation.z=s*.36;
 put('cone',king?0x682f21:bone,s*.42,1.41,0,.14,king?.91:.51,.14).rotation.z=-s*.45;
 if(king){put('cone',bone,s*.66,1.65,0,.115,.59,.115).rotation.z=-s*.94;put('rock',0xb47530,s*.49,.71,0,.29,.25,.36)}
 }if(king)for(let i=-1;i<=1;i++)put('cone',0xffb739,.19*i,1.42,.32,.136,i?.35:.52,.13);
 scene.add(g);g.scale.setScalar(king?1.85:.91);return {g,feet,king,shade:shadow(king?1.22:.56)}
}