// Title-only display plinth. Both cameras are independent of Camwork and the active game.
import * as T from 'three';
import { createScout, tailor, loft } from './scout.js';
import { dressItem } from './supplies.js';

const ink = 0x172d43, cream = 0xfff3d5, aqua = 0x18afa7, gold = 0xffbe36;
function plinth(scene, cut) {
  const o = new T.Group(); o.name = 'base'; scene.add(o);
  const {add, pad, oval} = cut;
  for (const [y,h,r,c] of [[-.161,.065,.927,ink],[-.121,.03,.95,cream],[-.085,.057,.932,aqua],
    [-.047,.034,.952,ink],[-.019,.032,.928,cream],[-.004,.008,.875,0x35566b]]) {
    add(o,'rim',c,new T.CylinderGeometry(r,r-.009,h,48),0,y,0);
  }
  for(let i=0;i<40;i++) {
    const a = Math.PI*i/20;
    pad(o,'tick',i%5 ? 0x73959a : gold,.817*Math.sin(a),.002,.817*Math.cos(a),.012,.003,i%5 ? .02 : .041,0,a);
  }
  for (const r of [.73,.748]) add(o,'inlay',aqua,new T.RingGeometry(r,r+.009,64),0,.003,0,-Math.PI/2);
  for(const s of [-1,1]) {
    pad(o,'chevron',gold,s*.08,.003,.614,.097,.005,.026,0,s*.45);
    pad(o,'chevron',cream,s*.08,.004,.506,.097,.005,.026,0,s*.45);
  }
  // Props along the rear rim tie the portrait to the playable board.
  for(const [x,z,r] of [[-.53,-.32,.22],[-.7,-.07,.111],[.56,-.402,.26],[.68,-.185,.148]]) {
    add(o,'stone',0x547482,new T.DodecahedronGeometry(r,0).scale(.98,.68,.9),x,.047,z,.23,x*10,.1);
    for(const s of [-1,1]) oval(o,'leaf',s<0?0x3ec48d:0x9dda6c,x+s*.06,r*.7,z-.03,r*.213,r*.97,r*.19,s*.48);
  }
  const item = {obj:new T.Group(), time:0}; dressItem(item,0,false);
  item.obj.position.set(.493,.046,.228); item.obj.rotation.y = -.47; item.obj.scale.setScalar(.724); scene.add(item.obj);
  for(const [x,z,rx,rz] of [[.49,.22,.27,.21],[0,.01,.411,.265],[-.105,.093,.174,.196],[.146,.017,.18,.185]]) {
    oval(o,'shade',0x243b50,x,.004,z,rx,.004,rz);
  }
}
function companion(scene, {add, oval, pad}) {
  const bot = new T.Group();bot.name='beacon';scene.add(bot);
  add(bot,'hull',cream,loft([[-.129,.074,.071],[-.09,.154,.105],[.033,.169,.116],[.101,.132,.091],[.117,.079,.067]],.68));
  pad(bot,'visor',ink,0,.012,.089,.139,.064,.047);
  for (const s of [-1,1]) {
    oval(bot,'lamp',0x66ffed,s*.054,.014,.138,.015,.028,.007);
    oval(bot,'pod',0xff7933,s*.167,.024,0,.045,.075,.075);
    pad(bot,'fin',gold,s*.219,.047,-.02,.083,.018,.047,.39*s);
  }
  pad(bot,'antenna',ink,.065,.152,0,.009,.063,.008,-.24);
  oval(bot,'bulb',gold,.083,.222,0,.03,.03,.03);
  add(bot,'bottom',aqua,new T.CylinderGeometry(.085,.071,.032,12),0,-.132,0);
  return bot;
}

export function createShowcase() {
  const stage = new T.Scene(), portrait = new T.OrthographicCamera(-1,1,1,-1,.1,14);
  const landscape = new T.PerspectiveCamera(36,1,.3,300);
  const key = new T.DirectionalLight(0xffebd1,2.38), rim = new T.DirectionalLight(0xb6e9ff,2.15);
  key.position.set(-3,5,4); rim.position.set(2,3,-3);
  stage.add(key,rim,new T.HemisphereLight(0xfbfcff,0xffded6,1.79));
  const fig = createScout(), {limbs,joints} = fig.userData.sculptRuntime;
  stage.add(fig);fig.rotation.y=-.43;
  const cut = tailor(new T.MeshStandardMaterial({vertexColors:true,roughness:.66}));
  const stand = new T.Group(); stage.add(stand);
  plinth(stand,cut);
  const drone = companion(stage,cut); cut.finish();
  portrait.position.set(0,2.23,6);portrait.lookAt(0,.8,0);
  return {
    render(renderer, scene, field) {
      const t = performance.now()*.001, aspect = innerWidth/innerHeight;
      const small = aspect < .87;
      const a = .68 + Math.sin(t*.13)*.064 + field*.32;
      landscape.aspect = aspect; landscape.updateProjectionMatrix();
      landscape.position.set(32*Math.sin(a),26,32*Math.cos(a));landscape.lookAt(0,1.35,0);
      renderer.render(scene,landscape);
      // Centre the stand under the right of the masthead. On narrow screens reserve the lower half for selection.
      const h = Math.max(small ? 4.53 : 2.81, 2.28/aspect), w = h*aspect;
      const x = small ? .734 : .724, y = small ? .338 : .499;
      // Don't crop the base or the little companion at the right edge of a portrait display.
      const fit = Math.min(1, w*(1-x)/1.015);
      stand.scale.set(fit,1,fit);
      portrait.left = -w*x; portrait.right = w*(1-x); portrait.top = h*y;portrait.bottom = -h*(1-y);
      portrait.updateProjectionMatrix();
      fig.pose('idle',t);
      joints.head.rotation.y += .203;
      limbs[0].shoulder.rotation.set(-.64,.17,-.87);
      limbs[0].elbow.rotation.set(-1.74,0,-.36+.135*Math.sin(t*3.5));
      limbs[1].shoulder.rotation.set(.32,-.41,.49);
      limbs[1].elbow.rotation.set(-1.02,0,-.93);
      drone.scale.setScalar(fit);
      drone.position.set(.55*fit+.046*Math.cos(1.7*t),1.327+.053*Math.sin(2.45*t),.07);
      drone.rotation.set(-.08,-.51+.12*Math.cos(t),.11*Math.sin(t*2.45));
      renderer.autoClear = false; renderer.clearDepth(); renderer.render(stage,portrait); renderer.autoClear = true;
    },
  };
}
