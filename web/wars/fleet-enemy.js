// Pepper patrol — wind-up faces, enamel badges and candy-striped collars.
import { cream, gold, orange, ink, navy, steel, glass, sky, pi, sides, visor, wheel, number } from './fleet-kit.js';

const paint = [0xf34736,0xff782c,0xcd3052], shade = [0xa42634,0xbf3b25,0x822649], trim = [0xff9155,0xffcd57,0xff7769];

function aerial({drum,bead},o,x,y,z,h,c) {
  drum(o,navy,x,y+h/2,z,.032,h,.032);
  bead(o,c,x,y+h,z,.127,.127,.127);
}

function badge(k,o,c,lv,x,y,z,size) {
  k.drum(o,c,x,y,z,size,.045,size);
  number(k,o,cream,lv+1,x,y+.023,z,size*.67,true);
}

// Telescoping party horn, with a coloured bead inside the flared lip.
function horn({drum,cap,oval},o,c,x,y,z,r,l) {
  drum(o,navy,x,y,z+l*.45,r,l*.9,r,pi/2);
  drum(o,cream,x,y,z+l*.55,r*1.05,l*.13,r*1.05,pi/2);
  cap(o,c,x,y,z+l*.79,r*1.55,l*.34,r*1.55,-pi/2);
  drum(o,ink,x,y,z+l*.97,r*1.19,l*.06,r*1.19,pi/2);
  oval(o,gold,x,y,z+l,r*.64,r*.64,l*.08);
}

function tower(k,p,buried) {
  const {part,drum,cap,pad,box} = k, {red,dark,light,lv,dead} = p;
  const base = part('base'), face = part('face',0,.53,0), w = buried ? .6 : .94;
  cap(base,ink,0,.12,0,2*w,.24,2*w);
  drum(base,steel,0,.21,0,1.67*w,.11,1.67*w);
  drum(base,dark,0,.31,0,1.42*w,.13,1.42*w);
  for (let i=0; i<8; i++) {
    const a=i*pi/4;
    pad(base,i%2?navy:light,Math.sin(a)*w*.8,.17,Math.cos(a)*w*.8,.24,.18,.36,0,a);
  }
  if (buried) {
    // Four spring-loaded petals mark the rim of the burrow.
    for (const s of sides) for (const f of sides)
      pad(base,red,s*.43,.26,.32*f,.22,.17,.51,0,s*f*.55,s*.48);
    drum(face,navy,0,.47,0,.63,.44,.63);
    cap(face,red,0,.76,0,1.04,.34,1.04);
    pad(face,cream,0,.746,.4,.84,.25,.18);
    visor(k,face,0,.75,.495,.73,.19,dead);
    badge(k,face,dark,lv,0,.937,0,.42);
    horn(k,face,light,0,.48,.22,.24,1.08);
  } else {
    pad(face,navy,0,.53,0,1.32,.4,1.16);
    cap(face,red,0,.78,0,1.54,.45,1.47);
    drum(face,cream,0,.98,0,1.1,.065,1.06);
    badge(k,face,dark,lv,0,1.029,0,.75);
    visor(k,face,0,.822,.63,.89,.25,dead);
    for (const s of sides) {
      drum(face,light,.681*s,.64,0,.51,.24,.51,0,0,pi/2);
      box(face,cream,.809*s,.64,0,.02,.09,.32,.55);
      if (!lv) horn(k,face,red,.252*s,.51,.44,.205,.95);
    }
    if (lv) horn(k,face,light,0,.51,.41,.362,1.28);
  }
}

function motor(k,p,truck) {
  const {part,pad,box,oval,drum} = k, {red,dark,light,lv,dead} = p;
  const base = part('base'), face = part('face',0,.6,0), z = truck ? .33 : 0;
  pad(base,ink,0,.28,0,.85,.28,truck ? 2.36 : 1.62);
  pad(face,red,0,.465,z,.932,.389,1.58);
  pad(face,dark,0,.363,z+.058,.945,.085,1.58);
  pad(face,navy,0,.328,z+.818,.91,.143,.175);
  pad(face,cream,0,.335,z+.908,.375,.088,.016);
  pad(face,glass,0,.716,z-.075,.829,.51,.85);
  pad(face,red,0,.945,z-.1,.956,.183,.989);
  visor(k,face,0,.747,z+.361,.79,.28,dead);
  for (const s of sides) {
    const axles = truck ? [-.91,-.4,.774] : lv ? [-.585,-.127,.539] : [-.537,.539];
    for (const f of axles) wheel(k,base,s,.442,.223,f,.234,.18,light);
    pad(face,light,s*.44,.55,z+.28,.17,.17,.87);
    oval(face,cream,s*.307,.49,z+.798,.187,.168,.081);
    box(face,cream,s*.139,.664,z+.58,.091,.012,.308);
    box(face,cream,s*.139,1.041,z-.1,.091,.012,.786);
    pad(face,navy,s*.463,.788,z+.21,.114,.13,.159);
    pad(base,orange,s*.271,.306,truck?-1.18:-.814,.151,.084,.047);
  }
  if (truck) {
    // Canvas parcel carrier with a cream bow, vent flaps and buckled webbing.
    pad(face,dark,0,.67,-.646,1.05,.65,1.23);
    pad(face,red,0,1.042,-.646,1.04,.695,1.242);
    for (const f of [-.98,-.34]) {
      pad(face,cream,0,1.067,f,1.056,.69,.1);
      for (const s of sides) box(face,gold,s*.535,.893,f,.035,.158,.157);
    }
    for (const s of sides) {
      pad(face,light,s*.237,.836,-1.28,.394,.705,.082);
      pad(face,navy,s*.13,.828,-1.326,.04,.165,.022);
      pad(face,cream,s*.167,1.184,-1.328,.399,.08,.032,0,0,s*.42);
    }
    badge(k,face,dark,2,0,1.397,-.649,.51);
  } else if (lv===2) {
    drum(face,navy,0,1.11,-.093,.39,.22,.39);
    oval(face,light,0,1.246,-.17,.735,.178,.54,-.24);
    aerial(k,face,0,1.26,-.2,.167,gold);
  } else {
    badge(k,face,dark,lv,0,1.05,-.094,.487);
    aerial(k,face,-.32,1,-.37,.21+lv*.153,gold);
    if (lv) for (const s of sides) horn(k,face,light,.365*s,1.08,-.31,.16,.81);
  }
}

function crawler(k,p,spider) {
  const {part,pad,box,drum,oval,cap} = k, {red,dark,light,lv,dead} = p;
  const base = part('base'), face = part('face',0,.75,0), snout = part('snout',0,.845,.345,'face');
  if (spider) {
    oval(base,navy,0,.49,-.14,1.21,.722,1.077);
    // Two alternating diagonal sets keep all eight padded feet to two draws.
    for (const s of sides) {
      const legs = part('feet'+s,0,.43,0);
      for (const f of sides) for (let i=0;i<2;i++) {
        const x = s*f*(i ? -1 : 1), z = f*(i ? .625 : .238), r = i ? .812 : 1;
        pad(legs,steel,x*r*.618,.535,z*.675,.73,.159,.213,0,-f*x*.37,x*.48);
        pad(legs,ink,x*r*.974,.333,z,.184,.576,.198,0,0,x*.38);
        oval(legs,red,x*r*.874,.592,z,.303,.275,.281);
        pad(legs,light,x*r*1.065,.083,z,.233,.168,.308);
      }
    }
    oval(face,red,0,.871,-.1,1.285,.91,1.202);
    cap(face,dark,0,1.211,-.13,.7,.166,.698);
    badge(k,face,light,lv,0,1.298,-.133,.411);
    visor(k,face,0,.972,.411,.914,.331,dead);
    for (const s of sides) {
      oval(face,cream,s*.51,.922,.322,.181,.181,.181);
      horn(k,snout,light,s*.21,.682,.304,.2,.495);
    }
  } else {
    pad(base,navy,0,.39,0,1.388,.433,1.891);
    pad(base,dark,0,.51,0,1.566,.332,1.982);
    for (const s of sides) {
      pad(base,ink,s*.688,.306,0,.425,.583,2.15);
      for (let i=-2;i<=2;i++) wheel(k,base,s,.716,.272,i*.371,.19,.347,i===0?gold:steel);
      pad(base,red,s*.682,.578,0,.504,.19,2.113);
      for (const f of sides) {
        box(base,cream,s*.684,.674,f*.721,.386,.016,.132);
        for(let j=0;j<3;j++) box(base,steel,s*.692,.199+j*.126,f*1.072,.274,.056,.04);
      }
      oval(base,gold,s*.383,.52,.986,.162,.132,.071);
    }
    drum(face,ink,0,.718,0,1.212,.181,1.212);
    pad(face,red,0,.996,-.092,1.393,.575,1.322);
    pad(face,light,0,1.214,-.123,1.226,.207,1.281);
    badge(k,face,dark,lv,0,1.329,-.182,.682);
    visor(k,face,0,1.165,.567,.874,.238,dead);
    for (const s of sides) {
      box(face,cream,s*.444,1.321,-.1,.098,.017,1.001);
      if (lv) {
        pad(face,navy,s*.684,.967,-.205,.234,.491,.773);
        for(let j=0;j<3;j++) box(face,gold,s*.806,1.025,-.417+j*.193,.028,.196,.066,.32);
      }
    }
    aerial(k,face,-.5,1.247,-.553,.315,gold);
    if (lv===2) for (const s of sides) horn(k,snout,light,s*.266,.873,.42,.293,1.384);
    else horn(k,snout,light,0,.872,.407,.365+lv*.069,1.265);
  }
}

function can(k,p) {
  const {part,drum,pad,box,cap} = k, {red,dark,light,dead} = p;
  const base=part('base');
  drum(base,red,0,.475,0,.701,.854,.701);
  for (const h of [.075,.89]) {
    drum(base,navy,0,h,0,.761,.12,.761);
    drum(base,steel,0,h+.023,0,.771,.033,.771);
  }
  drum(base,cream,0,.478,0,.711,.283,.711);
  pad(base,dark,0,.485,.351,.234,.225,.048,0,0,pi/4);
  for (const s of sides) box(base,gold,0,.5,.383,.052,.149,.013,0,0,dead?s*.73:0);
  if (!dead) box(base,gold,0,.39,.383,.049,.047,.013);
  cap(base,light,0,.945,0,.521,.071,.521);
  drum(base,ink,-.141,1,.037,.153,.074,.153);
  box(base,cream,-.141,1.042,.037,.122,.013,.041,0,.7);
}

function chopper(k,p) {
  const {part,oval,pad,box,drum} = k, {red,dark,light,lv,dead} = p;
  const face=part('face'), rotor=part('rotor',0,1.362,.258,'face');
  oval(face,red,0,.682,.277,1.363,1.143,1.959);
  oval(face,navy,0,.359,.353,1.026,.582,1.639);
  oval(face,glass,0,.797,.81,1.303,.833,.975);
  visor(k,face,0,.733,1.21,.79,.307,dead);
  pad(face,cream,0,1.027,.982,.066,.34,.51,.68);
  pad(face,dark,0,.757,-1.045,.304,.312,1.97,.168);
  pad(face,red,0,1.046,-1.823,.183,.901,.421,-.32);
  pad(face,cream,0,1.194,-1.863,.206,.125,.39,-.32);
  pad(face,light,0,.887,-1.601,1.115,.092,.382);
  drum(face,navy,0,1.213,.258,.236,.385,.236);
  for (const s of sides) {
    pad(face,light,s*.692,.517,.166,.856,.128,.493,0,s*.18);
    pad(face,steel,s*.324,.216,.259,.072,.386,.758);
    pad(face,navy,s*.348,.045,.278,.098,.083,1.296);
    pad(face,sky,s*.364,1.076,1,.237,.068,.137,.389,s*.334,-s*.33);
    if (lv) horn(k,face,red,s*.81,.421,-.135,.292,.873);
    if (lv===2) badge(k,face,dark,lv,s*.861,.59,.156,.316);
  }
  if (!lv) horn(k,face,light,0,.356,.79,.245,.517);
  for(let i=0;i<(dead?2:3);i++) {
    const a = i*2*pi/3;
    pad(rotor,ink,Math.sin(a)*.795,1.362,.258+Math.cos(a)*.795,.19,.063,1.573,0,a);
    for(const r of [1.24,1.413]) box(rotor,r>1.3?gold:cream,Math.sin(a)*r,1.396,.258+Math.cos(a)*r,.172,.015,.103,0,a);
  }
  drum(rotor,light,0,1.418,.258,.36,.127,.36);
}

function saucer(k,p) {
  const {part,drum,cap,oval,box,cone}=k,{red,dark,light,lv,dead}=p;
  const face=part('face');
  cap(face,red,0,1.367,0,2.407,.406,2.407);
  drum(face,navy,0,1.099,0,2.301,.151,2.301);
  drum(face,cream,0,1.207,0,2.414,.067,2.414);
  oval(face,dark,0,1.04,0,1.834,.537,1.834);
  oval(face,glass,0,1.57,0,1.313,1.027,1.313);
  oval(face,sky,-.221,1.953,.262,.404,.101,.176,-.56,0,.41);
  visor(k,face,0,1.704,.595,.79,.279,dead);
  for (let i=0; i<8+lv*2; i++) {
    const a=i*2*pi/(8+lv*2), x=Math.sin(a), z=Math.cos(a);
    oval(face,i%2?light:gold,1.044*x,1.364,1.044*z,.228,.142,.194,0,a);
    box(face,cream,.788*x,1.58,.788*z,.116,.03,.219,0,a);
  }
  if(!dead) {
    drum(face,ink,0,.819,0,.63,.295,.63);
    cone(face,gold,0,.435,0,.414,.78,.414,pi);
    aerial(k,face,0,2.031,0,.184,light);
  }
}

function thunder(k,p) {
  const {part,pad,oval,drum,cone,box}=k,{red,dark,light,lv,dead}=p;
  const face=part('face');
  // A little storm kettle on a train of scalloped cloud puffs.
  for(let i=0;i<6;i++) oval(face,i%2?steel:navy,0,.298+.097*Math.cos(i),.56-i*.297,.972-i*.078,.54,.701);
  for(const s of sides) {
    oval(face,steel,s*.339,.38,.076,.453,.493,.962);
    pad(face,gold,s*.28,.242,.779,.212,.087,.072,0,0,s*.534);
    pad(face,light,s*.235,.123,.785,.137,.207,.078,0,0,-s*.375);
    cone(face,gold,s*.298,1.428,.158,.243,.497,.266,0,0,-s*.404);
    drum(face,navy,s*.444,.994,.157,.619,.19,.619,0,0,pi/2);
    drum(face,cream,s*.553,.994,.157,.445,.059,.445,0,0,pi/2);
    drum(face,dark,s*.591,.994,.157,.224,.047,.224,0,0,pi/2);
  }
  oval(face,red,0,.982,.137,1.105,1.064,1.162);
  pad(face,dark,0,.69,.237,.889,.18,.942);
  visor(k,face,0,1.051,.689,.929,.364,dead);
  for(const s of sides) box(face,cream,s*.194,1.244,.739,.454,.08,.081,0,0,s*.34);
  badge(k,face,dark,lv,0,1.513,.149,.433);
  for(let i=0;i<=lv;i++) cone(face,gold,0,.723,-.468-i*.22,.187,.379,.19,-.41);
}

function bee(k,p) {
  const {part,oval,drum,cone,pad}=k,{red,dark,light,dead}=p;
  const face=part('face');
  oval(face,red,0,.536,-.082,.683,.667,1.127);
  for (const [z,d] of [[-.367,.62],[-.128,.696]]) drum(face,ink,0,.536,z,d,.124,d,pi/2);
  cone(face,gold,0,.539,-.671,.226,.383,.226,-pi/2);
  oval(face,light,0,.593,.363,.859,.798,.744);
  visor(k,face,0,.597,.695,.806,.326,dead);
  for (const s of sides) {
    pad(face,navy,s*.24,.923,.344,.047,.436,.047,0,0,-s*.469);
    oval(face,gold,s*.345,1.101,.344,.134,.134,.134);
    pad(face,dark,s*.258,.223,.171,.103,.31,.129,-.387,0,s*.405);
    oval(face,navy,s*.327,.085,.229,.223,.163,.31);
    const wing=part('wing'+s,.253*s,.74,-.08,'face');
    oval(wing,cream,s*.645,.81,-.287,.974,.106,.437,0,s*.435,s*.163);
    oval(wing,sky,s*.693,.847,-.309,.737,.078,.303,0,s*.435,s*.163);
    oval(wing,cream,s*.488,.751,-.548,.621,.104,.284,0,s*.939,s*.123);
  }
}

export function enemyToy(k,kind,lv,col,dead) {
  const p = { lv, dead, red:dead?0xb35745:paint[col], dark:dead?navy:shade[col], light:dead?0xd69861:trim[col] };
  switch(kind) {
    case 0: case 6: tower(k,p,kind===6); break;
    case 1: case 3: motor(k,p,kind===3); break;
    case 2: case 9: crawler(k,p,kind===9); break;
    case 4: can(k,p); break;
    case 5: chopper(k,p); break;
    case 7: saucer(k,p); break;
    case 8: thunder(k,p); break;
    case 10: bee(k,p); break;
  }
}
