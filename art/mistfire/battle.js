const P=hero.position,keys=new Set(),cd=[0,0,0,0,0],labels=['J','K','U','Shift','空格'],stick=V(),dash=V(),up=V(0,1,0);
let state='intro',clock=0,hp=100,yaw=0,tilt=.57,dist=9,wave=0,foes=[],fx=[],gap=0,notice=0,vy=0,immune=0,burst=0,cast=0,shake=0,red=0,audio;
const flat=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z),clamp=T.MathUtils.clamp;
function sound(f,end,len){if(!audio)return;let t=audio.currentTime,o=audio.createOscillator(),g=audio.createGain();o.type='triangle';o.frequency.setValueAtTime(f,t);o.frequency.exponentialRampToValueAtTime(end,t+len);g.gain.setValueAtTime(.12,t);g.gain.exponentialRampToValueAtTime(.001,t+len);o.connect(g);g.connect(audio.destination);o.start(t);o.stop(t+len)}
function effect(k,c,p,size,life,fn){let o=obj(scene,k,c,p.x,p.y,p.z,size,size,size);fx.push({o,life,left:life,fn});return o}
function sparks(p,c,n=10){for(let i=0;i<n;i++){let dir=V(rand()-.5,rand(),rand()-.5).multiplyScalar(2.4);effect('gem',c,p,.1,.45,(o,u)=>{o.position.copy(p).addScaledVector(dir,u);o.position.y-=u*u;o.scale.setScalar(.13*(1-u))})}}
function ripple(p,c,r){effect('ring',c,V(p.x,.12,p.z),.2,.36,(o,u)=>o.scale.setScalar(r*u))}
function beam(a,b,c,w){let o=effect('pole',c,a.clone().lerp(b,.5),w,.17,(o,u)=>{o.scale.x=o.scale.z=w*(1-u)});o.scale.y=a.distanceTo(b);o.quaternion.setFromUnitVectors(up,b.clone().sub(a).normalize())}
function zap(a,b){let prev=a;for(let i=1;i<=9;i++){let p=a.clone().lerp(b,i/9);if(i<9)p.add(V(rand()-.5,rand()-.5,rand()-.5).multiplyScalar(.8));beam(prev,p,'#ffba32',.084);beam(prev,p,'#fffbc3',.048);prev=p}}
function hit(e,dmg){if(e.hp<=0)return;e.hp-=dmg;e.flash=.18;sparks(e.g.position.clone().add(V(0,1,0)),'#ffe085',e.hp<=0?18:5);if(e.hp<=0)remove(e)}
function remove(e){scene.remove(e.g,e.shade,e.warn,e.charge,e.bar)}
function spawn(){wave++;notice=2;gap=0;let count=[0,6,10,11][wave];$('note').textContent=['','壹　灰烬来袭','贰　林间伏击','叁　枯枝王现身'][wave];
 for(let i=0;i<count;i++){
  let king=wave===3&&!i,e=demon(king),a=PI+yaw+(i%2?-1:1)*Math.ceil(i/2)*tau/count,[x,z]=radial(a,12+rand()*2);
  if(flat(P,V(x,0,z))<6){x*=.55;z*=.55}e.g.position.set(x,0,z);e.phase=i*7;e.hp=e.max=king?550:46+wave*10;e.speed=king?2.55:1.55+wave*.26+rand()*.87;e.range=king?4.2:1.95;e.flash=e.wind=e.wait=0;
  e.warn=obj(scene,'ring','#ff3726',0,.085,0,e.range,1,e.range);e.charge=obj(scene,'ring','#ff8658',0,.09,0,1,1,1);e.warn.visible=e.charge.visible=false;
  e.bar=obj(scene,'box',king?'#ffc940':'#fa5242',0,0,0,1,.066,.04);foes.push(e)
 }
}
function moveDir(){let k=s=>+keys.has(s);return V(k('KeyD')-k('KeyA')+stick.x,0,k('KeyS')-k('KeyW')+stick.z).clampLength(0,1).applyAxisAngle(up,yaw)}
function action(i){if(state!=='play'||cd[i]>0)return;
 if(i===3){dash.copy(moveDir());if(!dash.lengthSq())dash.set(-sin(yaw),0,-cos(yaw));dash.normalize();burst=.21;immune=.39;cd[i]=1.15;sound(390,64,.21);return}
 if(i===4){if(P.y<.001){vy=7.4;cd[i]=.75;sound(210,630,.16)}return}
 let list=foes.filter(e=>e.hp>0).sort((a,b)=>flat(P,a.g.position)-flat(P,b.g.position)),target=list[0];if(!target&&i!==2)return;
 if(target)hero.rotation.y=Math.atan2(target.g.position.x-P.x,target.g.position.z-P.z);
 cd[i]=[.36,4,7][i];cast=.35;
 let from=figures[0].getObjectByName('Totem skull');let p=new T.Box3().setFromObject(from).getCenter(V());
 if(!i){sound(720,140,.19);effect('ball','#59ffdf',p,.16,1.8,(o,u,dt)=>{if(target.hp<=0)return true;let goal=target.g.position.clone().add(V(0,target.king?1.65:.84,0)),d=goal.distanceTo(o.position);if(d<dt*28+.19){hit(target,22);return true}let old=o.position.clone();o.position.lerp(goal,dt*28/d);beam(old,o.position,'#94ffed',.044)})}
 if(i===1){sound(1400,48,.47);shake=.12;for(let j=0;j<5&&list.length;j++){list.sort((a,b)=>flat(a.g.position,p)-flat(b.g.position,p));let e=list.shift(),q=e.g.position.clone().add(V(0,1,0));zap(p,q);hit(e,48);p=q}}
 if(i===2){sound(180,30,.65);shake=.22;hp=min(100,hp+16);ripple(P,'#39ffdf',7);ripple(P,'#dcffe8',6.4);sparks(P.clone(),'#67ffce',30);for(let e of list)if(flat(P,e.g.position)<=7){hit(e,74);if(!e.king){e.wind=0;e.wait=1;e.g.position.addScaledVector(e.g.position.clone().sub(P).setY(0).normalize(),2).clampLength(0,15)}}}
}
function enemy(e,dt){const p=e.g.position,dir=P.clone().sub(p).setY(0),d=dir.length(),cycle=clock*10+e.phase;
 e.wait-=dt;e.flash=max(0,e.flash-dt);e.g.rotation.y=Math.atan2(dir.x,dir.z);e.g.rotation.x=e.flash*1.6;
 if(e.wind>0){e.wind-=dt;e.charge.scale.setScalar(e.range*(1-max(0,e.wind)/e.delay));if(e.wind<=0){e.wait=e.king?.95:1.24;ripple(p,'#ff5326',e.range);if(flat(P,p)<e.range&&immune<=0&&P.y<.72){hp=max(0,hp-(e.king?25:11));red=.4;shake=.2;immune=.56;sound(143,43,.23)}}}
 else if(d<e.range*.79&&e.wait<=0){e.wind=e.delay=e.king?1.1:.72;e.charge.position.set(p.x,.105,p.z);e.warn.position.set(p.x,.1,p.z);e.charge.scale.setScalar(.01)}
 else if(d>e.range*.62){p.addScaledVector(dir.normalize(),dt*e.speed);for(let other of foes)if(other!==e&&other.hp>0){let v=p.clone().sub(other.g.position).setY(0),r=(other.king||e.king)?1.6:.96;if(v.length()<r)p.addScaledVector(v.normalize(),dt*3)}p.clampLength(0,15.7)}
 e.warn.visible=e.charge.visible=e.wind>0;e.g.scale.y=e.g.scale.x*(e.wind>0?.81:1+.04*sin(cycle));e.feet.forEach((o,i)=>o.position.z=.14*sin(cycle+i*PI));e.shade.position.set(p.x,.05,p.z);e.bar.position.set(p.x,e.king?4:1.86,p.z);e.bar.quaternion.copy(camera.quaternion);e.bar.scale.x=(e.king?2.5:1)*max(0,e.hp)/e.max;
}
function step(dt){cd.forEach((v,i)=>cd[i]=max(0,v-dt));immune-=dt;cast-=dt;burst-=dt;red=max(0,red-dt);shake=max(0,shake-dt);notice-=dt;
 const v=moveDir();if(burst>0){P.addScaledVector(dash,dt*22);sparks(P.clone(),'#7efbe1',1)}else{P.addScaledVector(v,dt*5.7);if(v.lengthSq()&&cast<=0)hero.rotation.y=Math.atan2(v.x,v.z)}
 let y=max(0,P.y+vy*dt);vy=y?vy-dt*21:0;P.setY(0).clampLength(0,15.55).setY(y);
 if(remaining && (nextShot-=dt)<=0){
  const cooldown=cd[0];cd[0]=0;action(0);cd[0]=cooldown;
  remaining--;nextShot+=.12;
 }
 if(keys.has('KeyJ'))action(0);animateRig(cast>0?3:v.lengthSq()?2:1,cast>0?.48+(.35-cast)*3:clock*1.46);
 for(let e of foes)if(e.hp>0)enemy(e,dt);
 for(let i=fx.length-1;i>=0;i--){let f=fx[i];f.left-=dt;if(f.left<=0||f.fn(f.o,1-f.left/f.life,dt)){scene.remove(f.o);fx.splice(i,1)}}
 foes=foes.filter(e=>e.hp>0);if(!hp)return finish(false);if(!foes.length){if(wave===3)return finish(true);if(!gap){gap=2.2;hp=min(100,hp+20);notice=2;$('note').textContent='林间暂歇 · 恢复生命'}else if((gap-=dt)<=0)spawn()}
 $('note').hidden=notice<=0;$('hp').textContent=hp+' / 100';$('fill').style.width=hp+'%';$('wave').textContent='第 '+wave+' / 3 波　余 '+foes.length;$('veil').style.boxShadow=red?`inset 0 0 16vmin rgba(237,38,10,${red*2})`:'';
 $('volley').firstChild.textContent=cd[0]?cd[0].toFixed(1):'I';$('volley').style.opacity=cd[0]?.68:1;
 cd.forEach((v,i)=>{const b=$('s'+i);b.firstChild.textContent=v?v.toFixed(1):labels[i];b.style.opacity=v?.68:1});
}
function menu(title,text,btn){$('hud').hidden=true;$('menu').hidden=false;$('title').textContent=title;$('hint').textContent=text;$('go').textContent=btn;clear()}
function finish(win){state=win?'win':'loss';menu(win?'祭火长明':'祭火熄灭',win?'枯枝王已倒下，林地恢复了宁静。':'第 '+wave+' 波失守。等红圈即将闭合时闪避。','再战一次')}
function start(){if(state!=='pause'){for(let e of foes)remove(e);for(let f of fx)scene.remove(f.o);foes=[];fx=[];hp=100;wave=yaw=immune=cast=vy=burst=shake=red=0;remaining=nextShot=0;cd.fill(0);P.set(0,0,2);hero.rotation.y=PI;spawn()}state='play';$('hud').hidden=false;$('menu').hidden=true}
function pauseGame(){if(state==='play'){state='pause';menu('稍作休整','按 Esc 或点击下方按钮返回战斗。','继续战斗')}else if(state==='pause')start()}
$('go').onclick=()=>{try{audio??=new AudioContext();audio.resume()}catch{}start()};$('pause').onclick=pauseGame;
function clear(){keys.clear();stick.set(0,0,0);$('nub').style.transform='none';drag=null}
let remaining=0,nextShot=0;
function volley(){
 if(state!=='play'||cd[0]>0||!foes.some(e=>e.hp>0))return;
 action(0);remaining=2;nextShot=.12;cd[0]=1.08;
}
$('volley').onpointerdown=volley;
const mapKeys=['KeyJ','KeyK','KeyU','ShiftLeft','Space'];addEventListener('keydown',e=>{if(e.code==='Escape'&&!e.repeat)pauseGame();else if(state==='play'){if(e.code==='KeyI'){e.preventDefault();if(!e.repeat)volley();return}let i=mapKeys.indexOf(e.code);keys.add(e.code);if(i>=0){e.preventDefault();if(!e.repeat)action(i)}}});addEventListener('keyup',e=>keys.delete(e.code));addEventListener('blur',()=>{clear();if(state==='play')pauseGame()});
mapKeys.forEach((k,i)=>{const b=$('s'+i);b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);if(!i)keys.add(k);action(i)};b.onlostpointercapture=()=>keys.delete(k)});
let drag=null;const field=$('field');field.onpointerdown=e=>{field.setPointerCapture(e.pointerId);drag=e};field.onpointermove=e=>{if(drag&&drag.pointerId===e.pointerId){yaw-=(e.clientX-drag.clientX)*.008;tilt=clamp(tilt+(e.clientY-drag.clientY)*.005,.31,1.17);drag=e}};field.onlostpointercapture=()=>drag=null;field.onwheel=e=>dist=clamp(dist+e.deltaY*.008,5,15);
const pad=$('stick');pad.onpointerdown=e=>{pad.setPointerCapture(e.pointerId);pad.onpointermove(e)};pad.onpointermove=e=>{if(pad.hasPointerCapture(e.pointerId)){let r=pad.getBoundingClientRect();stick.set((e.clientX-r.left-45)/32,0,(e.clientY-r.top-45)/32).clampLength(0,1);$('nub').style.transform=`translate(${stick.x*32}px,${stick.z*32}px)`}};pad.onlostpointercapture=()=>{stick.set(0,0,0);$('nub').style.transform='none'};
function resize(){camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setPixelRatio(min(devicePixelRatio,1.6));renderer.setSize(innerWidth,innerHeight,false)}addEventListener('resize',resize);resize();
let last=0;function frame(ms){const dt=min(.05,(ms-last)/1000);last=ms;if(state==='pause')return requestAnimationFrame(frame);clock+=dt;
 if(state==='intro'){animateRig(1,clock);hero.rotation.y=.32+.11*sin(clock);camera.position.set(0,1.53,3.45);camera.lookAt(camera.aspect>1?-.87:-.4,.94,0)}else{
 if(state==='play')step(dt);camera.position.copy(P).setY(.76).add(V(sin(yaw)*cos(tilt),sin(tilt),cos(yaw)*cos(tilt)).multiplyScalar(dist));camera.lookAt(P.x-1.25*sin(yaw),.75+shake*sin(clock*88),P.z-1.25*cos(yaw))}
 heroShade.position.set(P.x,.06,P.z);motes.rotation.y=clock*.035;motes.position.y=sin(clock)*.35;flames.forEach((o,i)=>o.scale.y=.71+.17*sin(i+clock*16));renderer.render(scene,camera);requestAnimationFrame(frame)}requestAnimationFrame(frame);
