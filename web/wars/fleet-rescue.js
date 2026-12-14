// The rescue club. Open cockpits with room between the fairings for Alan's pack.
import { cream, gold, orange, ink, navy, steel, glass, sky, teal, deep, sea, pi, sides, visor, wheel, number } from './fleet-kit.js';

function boot(k,s) {
  const {part,pad,drum,box} = k, o = part('boot'+s,s*.305,.585,-.113);
  pad(o,navy,s*.305,.434,-.088,.281,.468,.324,-.165);
  drum(o,steel,s*.305,.358,.056,.241,.385,.241,0,0,pi/2);
  pad(o,teal,s*.305,.226,.026,.419,.409,.583);
  pad(o,ink,s*.305,.068,.082,.446,.136,.757);
  pad(o,cream,s*.305,.177,.246,.445,.167,.399);
  box(o,orange,s*.305,.195,.446,.233,.056,.017);
}

function glove(k,o,s) {
  const {pad,drum,oval,box} = k;
  drum(o,navy,s*.61,.813,.008,.314,.57,.316,pi/2);
  drum(o,cream,s*.61,.811,.233,.46,.194,.46,pi/2);
  pad(o,orange,s*.61,.815,.418,.512,.524,.434);
  oval(o,gold,s*.418,.808,.384,.211,.321,.351);
  for(let i=0;i<3;i++) box(o,cream,s*.61,.716+i*.102,.64,.253,.031,.013);
}

export function robotToy(k,kind) {
  const {part,pad,box,drum,oval,cap,cone} = k;
  const tracked = kind===1, boxer = kind===4, body=part('body',0,.74,-.06);
  const enamel = [teal,deep,sea,navy,teal][kind];
  // Bucket seat, roll-over cushion, dashboard and two short control sticks.
  pad(body,deep,0,.561,-.11,1.069,.27,.914);
  pad(body,ink,0,.679,-.16,.749,.125,.736);
  pad(body,navy,0,.912,-.551,.702,.702,.214,-.086);
  pad(body,orange,0,1.219,-.596,.679,.185,.241);
  pad(body,enamel,0,.723,.518,.768,.455,.422);
  pad(body,cream,0,.852,.548,.801,.14,.412);
  visor(k,body,0,.751,.735,.587,.198,false,true);
  pad(body,deep,0,.955,.534,.243,.032,.276);
  number(k,body,cream,kind+1,0,.973,.534,.19,true);
  for (const s of sides) {
    pad(body,steel,s*.322,.937,.342,.053,.333,.053,-.303);
    oval(body,gold,s*.322,1.106,.291,.096,.099,.137);
    pad(body,deep,s*.497,.779,-.029,.388,.398,.739);
    if (tracked || boxer) {
      const track = part('track'+s,s*.527,.26,0);
      pad(track,ink,s*.527,.264,0,.404,.518,1.59);
      for (let i=-2; i<=2; i++) wheel(k,track,s,.57,.224,.276*i,.138,.319,i?steel:gold);
      pad(track,teal,s*.527,.487,0,.485,.181,1.561);
      for (const z of [-.49,.49]) box(track,cream,s*.527,.582,z,.38,.02,.115);
    } else boot(k,s);
    const o = part('arm'+s,s*.536,.905,-.275,'body');
    if (boxer) { glove(k,o,s); continue; }
    // Ear-cups repeat the scout's headphone and shoulder patch motif.
    const x = .582*s;
    drum(o,navy,x,1.053,-.192,.618,.41,.618,0,0,pi/2);
    drum(o,cream,x+s*.224,1.053,-.192,.411,.091,.411,0,0,pi/2);
    drum(o,orange,x+s*.279,1.053,-.192,.219,.045,.219,0,0,pi/2);
    pad(o,enamel,x,1.311,-.237,.461,.824,.696);
    pad(o,cream,x,1.284,-.237,.483,.125,.713);
    if (kind===0) {
      // Twin hiking packs, little triangular fox ears and a pair of grippers.
      cone(o,orange,x,1.824,-.277,.42,.444,.44,-.244,0,-s*.18);
      pad(o,sea,x,1.367,.077,.415,.571,.19);
      for (const f of sides) pad(o,gold,x+f*.114,1.046,.385,.137,.193,.496,0,-f*.212);
    } else if (tracked) {
      pad(o,teal,x,1.669,-.083,.552,.883,1.264);
      pad(o,cream,x,1.718,.536,.487,.633,.112);
      for (let j=-1; j<=1; j++) {
        drum(o,deep,x,1.698+j*.195,.618,.161,.095,.161,pi/2);
        oval(o,j?orange:gold,x,1.698+j*.195,.678,.115,.115,.127);
      }
      pad(o,gold,x,1.89,-.694,.56,.204,.366);
    } else if (kind===2) {
      // Radish hare: carrot pods and asymmetric white-tipped ears.
      const h=s>0?2.208:2.121;
      oval(o,cream,x,h,-.346,.362,1.084,.356,-.263,0,-s*.126);
      oval(o,sea,x,h,-.24,.203,.794,.241,-.263,0,-s*.126);
      cap(o,orange,x,1.482,.286,.457,.985,.457,pi/2);
      drum(o,cream,x,1.482,.613,.375,.112,.375,pi/2);
      for (const f of sides) oval(o,teal,x+f*.112,1.499,-.726,.175,.277,.56,0,-f*.446);
    } else {
      // Kingfisher: fins swept back over the shoulders, paired bright beaks.
      pad(o,teal,x,1.794,-.44,.423,1.308,.624,-.389,0,-s*.112);
      pad(o,orange,x+s*.048,2.169,-.612,.441,.185,.641,-.389,0,-s*.112);
      pad(o,sea,x,1.654,.166,.534,.674,.879,-.176);
      cone(o,gold,x,1.573,.59,.463,.576,.414,pi/2);
      for (let j=0;j<3;j++) box(o,cream,x+s*.27,1.633,.027+j*.118,.027,.263,.043,.377);
    }
  }
  // Matching jacket chevrons on the back of the seat.
  pad(body,teal,0,.891,-.681,.561,.43,.102);
  for (const s of sides) pad(body,cream,s*.09,.918,-.744,.227,.052,.032,0,0,-s*.524);
  box(body,gold,0,.799,-.743,.241,.067,.031);
}

export function planeToy(k) {
  const {part,pad,box,oval,drum,cap} = k, o=part('body');
  // A high-wing flying post office. Continuous belly cradle above the two drops.
  oval(o,teal,0,.284,.395,1.493,1.362,5.112);
  oval(o,deep,0,.115,.516,1.45,1.088,4.926);
  oval(o,cream,0,.23,1.955,1.481,1.147,2.063);
  oval(o,glass,0,.491,2.128,1.396,1.018,1.579);
  visor(k,o,0,.532,2.812,1.038,.389,false,true);
  pad(o,orange,0,.13,2.936,.641,.227,.168);
  pad(o,teal,0,.763,-1.922,.236,1.685,.956,-.421);
  pad(o,gold,0,1.267,-2.141,.26,.272,.952,-.421);
  pad(o,cream,0,.478,-1.812,3.198,.18,.679);
  pad(o,deep,0,-.156,.162,2.548,.292,.936);
  for (const s of sides) {
    const x=s*1.994;
    pad(o,sea,x,.591,.481,3.757,.253,1.326,0,s*.141);
    pad(o,teal,x,.604,.275,3.689,.257,.712,0,s*.141);
    pad(o,orange,s*3.571,.625,.217,.696,.278,1.19,0,s*.141);
    pad(o,cream,s*3.178,.639,.284,.165,.28,1.194,0,s*.141);
    pad(o,gold,s*3.829,.781,.102,.137,.518,.886,-.256);
    pad(o,orange,s*1.367,.48,-1.803,.406,.197,.681);
    pad(o,sky,s*.275,.836,2.493,.366,.104,.199,.574,s*.281,-s*.21);
    for (let i=0;i<4;i++) oval(o,glass,s*.718,.345,1.711-i*.388,.133,.29,.229);
    for (const f of sides) {
      pad(o,cream,s*1.629,.741,.337+f*.154,.875,.035,.174,0,s*f*.385);
      pad(o,orange,s*1.022,-.256,f*.376,.521,.261,.234);
    }
    const px=s*2.442;
    oval(o,navy,px,.465,.556,.774,.777,1.674);
    cap(o,orange,px,.465,1.069,.842,.432,.842,pi/2);
    drum(o,cream,px,.465,1.226,.733,.119,.733,pi/2);
    const rotor=part('rotor'+s,px,.465,1.399,'body');
    for(let i=0;i<3;i++) {
      const a=2*pi*i/3, dx=Math.cos(a), dy=Math.sin(a);
      pad(rotor,ink,px+dx*.503,.465+dy*.503,1.399,.91,.154,.081,0,0,a);
      box(rotor,gold,px+dx*.801,.465+dy*.801,1.446,.126,.148,.018,0,0,a);
    }
    oval(rotor,orange,px,.465,1.42,.356,.356,.492);
  }
}
