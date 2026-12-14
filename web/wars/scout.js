// 阿岚 — an original articulated figure. Metres, +Y up, +Z facing the viewer.
// All detail lives in joint space. The display model never supplies collision or event positions.
import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const ink = 0x20283b, navy = 0x303f57, slate = 0x465874, teal = 0x168186, deep = 0x12505d, sea = 0x3aacaa;
const skin = 0xf4ad84, blush = 0xeb8c69, hair = 0x392733, cocoa = 0x533139, orange = 0xf56532, gold = 0xffb744, ivory = 0xffedc9;
const sides = [-1, 1], pi = Math.PI;
function joint(parent, name, x = 0, y = 0, z = 0) {
  const o = new T.Group(); o.name = name; o.position.set(x, y, z); parent.add(o); return o;
}

// Horizontal sections [height, half width, half depth, centre z, centre x]. A rounded
// rectangular section works for tailoring and soles; the face uses almost elliptical rings.
export function loft(rows, power = 1, n = 20) {
  const points = [], faces = [], signed = v => Math.sign(v) * Math.pow(Math.abs(v), power);
  for (const [y, w, d, z = 0, x = 0] of rows) {
    for (let i = 0; i < n; i++) {
      const a = i * 2 * pi / n;
      points.push(x + w * signed(Math.sin(a)), y, z + d * signed(Math.cos(a)));
    }
  }
  for (let j = 0; j < rows.length - 1; j++) for (let i = 0; i < n; i++) {
    const a = j * n + i, b = j * n + (i + 1) % n;
    faces.push(a, b, b + n, a, b + n, a + n);
  }
  const top = (rows.length - 1) * n;
  for (let i = 1; i < n - 1; i++) faces.push(0, i + 1, i, top, top + i, top + i + 1);
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(points, 3)); g.setIndex(faces); g.computeVertexNormals();
  return g;
}

// Bake small trims into the same buffer as the panel they move with. One draw per joint,
// vertex colours for the different dye blocks, shared material for whole-figure hit flashes.
export function tailor(fabric, dyes = null) {
  const parts = new Map();
  function add(parent, name, c, shape, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
    const g = shape.index ? shape.toNonIndexed() : shape;
    g.deleteAttribute('uv'); g.rotateX(rx); g.rotateY(ry); g.rotateZ(rz); g.translate(x, y, z);
    const col = new T.Color(dyes?.[c] ?? c), count = g.attributes.position.count, rgb = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) col.toArray(rgb, i * 3);
    g.setAttribute('color', new T.BufferAttribute(rgb, 3));
    if (!parts.has(parent)) parts.set(parent, []);
    parts.get(parent).push({ name, g });
  }
  function oval(o, id, c, x, y, z, w, h, d, rz = 0, ry = 0, rx = 0) {
    add(o, id, c, new T.SphereGeometry(1, 16, 10).scale(w, h, d), x, y, z, rx, ry, rz);
  }
  function seam(o, id, c, r, pts) {
    const curve = new T.CatmullRomCurve3(pts.map(p => new T.Vector3(...p)));
    add(o, id, c, new T.TubeGeometry(curve, Math.max(6, pts.length * 2), r, 7));
  }
  function pad(o, id, c, x, y, z, w, h, d, rz = 0, ry = 0, rx = 0) {
    const bevel = Math.min(h * .22, w * .22, d * .45);
    const shape = loft([[-h, w - bevel, d * .72], [-h + bevel, w, d], [h - bevel, w, d], [h, w - bevel, d * .72]], .38, 12);
    add(o, id, c, shape, x, y, z, rx, ry, rz);
  }
  function finish() {
    for (const [o, list] of parts) {
      const geo = mergeGeometries(list.map(v => v.g));
      let end = 0;
      geo.userData.panels = list.map(({ name, g }) => ({ name, end: end += g.attributes.position.count / 3 }));
      const mesh = new T.Mesh(geo, fabric); mesh.name = o.name + '-shell';
      mesh.castShadow = true; mesh.receiveShadow = true; o.add(mesh);
    }
    parts.clear();
  }
  return { add, oval, seam, pad, finish };
}

function portrait(head, { add, oval, seam, pad }) {
  // Chin, cheeks and forehead, with a flatter facial plane and a full occipital curve.
  add(head, 'face', skin, loft([[-.012,.043,.055,.048],[.003,.078,.086,.033],[.034,.103,.109,.019],
    [.078,.119,.126,.009],[.129,.126,.137,.001],[.18,.124,.139,-.005],[.228,.12,.128,-.008],
    [.267,.11,.111,-.011],[.302,.075,.082,-.013],[.316,.032,.037,-.013]], .88, 28));
  const eyes = [];
  for (const s of sides) {
    oval(head, 'ear', blush, .126*s,.119,-.001,.025,.043,.024, -.13*s);
    const eye = joint(head, 'eye'+s, s*.049,.147,.131);
    eye.rotation.y = .31*s; eyes.push(eye);
    oval(eye,'iris',0x281f2b,0,0,0,.0108,.014,.006);
    oval(eye,'glint',0xfff1df,-.003,.005,.005,.0033,.0033,.0017);
    const b = .183 + (s === 1 ? .004 : 0);
    seam(head,'brow',hair,.0061,[[s*.022,b,.135],[s*.047,b+.005,.129],[s*.067,b+.005,.122],[s*.079,b+.001,.112]]);
    oval(head,'cheek',0xf29b78,s*.078,.113,.111,.02,.009,.003,0,.6*s);
    for (const [x,y,z] of [[.069,.119,.12],[.08,.116,.113],[.073,.109,.117]])
      oval(head,'freckle',0xbd6652,x*s,y,z,.002,.0019,.0017);
  }
  add(head,'nose',0xf8ae80,loft([[.095,.009,.012,.14],[.1,.017,.021,.144],[.112,.017,.024,.145],[.126,.011,.019,.139],[.156,.006,.007,.134]],1,14));
  seam(head,'smile',0x803d37,.0031,[[-.033,.068,.132],[-.017,.063,.135],[.005,.062,.136],[.026,.066,.133],[.038,.074,.131]]);
  oval(head,'lip',0xdf8063,.002,.055,.131,.018,.0028,.002);
  // Swept fringe with the strands pinched into a side part rather than a spherical hair cap.
  add(head,'hair',hair,loft([[.063,.085,.062,-.074],[.094,.12,.086,-.072],[.167,.134,.1,-.059],
    [.21,.135,.134,-.023],[.255,.135,.154,-.008],[.296,.121,.138,-.012],[.336,.083,.099,-.014,-.012],[.352,.028,.045,-.01,-.02]],.92));
  for (const s of sides) {
    oval(head,'temple',hair,s*.116,.189,.053,.017,.053,.027, .09*s);
    oval(head,'side part',cocoa,s*.103,.237,.073,.034,.049,.048,.28*s);
  }
  add(head,'quiff',cocoa,loft([[.19,.009,.009,.116,-.085],[.215,.041,.029,.12,-.065],
    [.249,.079,.049,.117,-.031],[.283,.112,.061,.093,-.012],[.322,.101,.06,.063,-.014],
    [.35,.07,.044,.045,-.028],[.37,.018,.021,.024,-.058]],.91));
  oval(head,'sweep',0x60393b,-.017,.291,.121,.105,.041,.043,.33,0,-.36);
  oval(head,'curl',0x593239,.079,.253,.117,.031,.054,.031,.64);
  oval(head,'tuft',cocoa,-.084,.299,.021,.042,.068,.081,.56);
  // Padded headphones. A gap along the front keeps eyebrows readable from a high camera.
  seam(head,'band',ink,.013,[[-.14,.145,-.022],[-.139,.259,-.024],[-.091,.331,-.031],[0,.361,-.03],[.091,.331,-.031],[.139,.259,-.024],[.14,.145,-.022]]);
  for (const s of sides) {
    oval(head,'cushion',ink,.145*s,.141,-.013,.03,.067,.06);
    oval(head,'earcup',deep,.163*s,.142,-.013,.023,.058,.054);
    oval(head,'ceramic',ivory,.176*s,.141,-.013,.014,.045,.042);
    oval(head,'signal',orange,.188*s,.142,-.013,.005,.022,.022);
    pad(head,'hinge',gold,.153*s,.201,-.02,.01,.017,.011);
  }
  return eyes;
}

function jacket(o, { add, oval, seam, pad }) {
  // Coordinates measured from the waist. The shell overlaps the hip and collar at full bend.
  add(o,'flight jacket',teal,loft([[.012,.161,.117],[.053,.193,.138],[.108,.206,.149,.002],
    [.14,.195,.14],[.255,.205,.144,-.006],[.4,.232,.159,-.005],[.49,.244,.151,-.015],
    [.548,.219,.126,-.019],[.594,.108,.097,-.011]],.86));
  add(o,'hem',deep,loft([[.013,.169,.127],[.025,.183,.138],[.06,.185,.14],[.065,.182,.138]],.85));
  add(o,'neck',skin,loft([[.54,.08,.08],[.606,.083,.079],[.707,.081,.087,.009],[.761,.092,.09,.013]]));
  seam(o,'zip',deep,.009,[[0,.02,.127],[0,.114,.152],[0,.25,.14],[0,.405,.156],[0,.555,.117]]);
  pad(o,'pull',gold,0,.43,.16,.01,.021,.006);
  pad(o,'name strip',ivory,.087,.391,.148,.043,.012,.005,0,.23);
  pad(o,'signal',orange,.055,.391,.16,.009,.012,.004,0,.23);
  for (const s of sides) {
    seam(o,'webbing',ink,.028,[[s*.149,.135,-.133],[s*.168,.342,-.135],[s*.171,.516,-.102],
      [s*.152,.572,-.02],[s*.137,.536,.088],[s*.143,.422,.128],[s*.154,.316,.106],[s*.174,.185,.072],[s*.18,.132,-.053]]);
    pad(o,'strap slider',slate,s*.142,.433,.147,.031,.034,.013,0,s*.29);
    pad(o,'slider trim',gold,s*.142,.435,.161,.023,.007,.005,0,s*.29);
    seam(o,'welt',deep,.009,[[s*.077,.115,.141],[s*.116,.154,.118],[s*.143,.195,.099]]);
  }
  pad(o,'pack piping',ink,0,.341,-.197,.186,.242,.091);
  pad(o,'pack',0xbd6034,0,.337,-.234,.169,.223,.081);
  pad(o,'roll flap',orange,0,.462,-.265,.178,.104,.072);
  pad(o,'pouch',0xdf8444,0,.253,-.301,.143,.082,.043);
  for (const s of sides) {
    pad(o,'compression strap',ink,.105*s,.415,-.338,.018,.12,.009);
    pad(o,'clasp',gold,.105*s,.369,-.348,.024,.019,.008);
    pad(o,'chevron',ivory,.028*s,.46,-.34,.038,.009,.005,-s*.54);
  }
  add(o,'collar',deep,loft([[.505,.129,.113],[.569,.146,.126],[.613,.138,.127]],.8));
  add(o,'scarf',orange,loft([[.53,.106,.116,.04],[.565,.144,.147,.021],[.61,.138,.135,.019],
    [.635,.125,.124,.016],[.646,.112,.111,.012]],.87),0,0,0,0,0,-.082);
  oval(o,'kerchief knot',0xe3472a,-.105,.564,.115,.055,.046,.054);
  pad(o,'kerchief tail',orange,-.087,.49,.153,.032,.084,.015,.26,0,.15);
}

function sleeve(shoulder, elbow, wrist, s, { add, pad, oval }) {
  add(shoulder,'raglan',teal,loft([[-.319,.069,.068],[-.266,.081,.081],[-.237,.088,.083,-.007],[-.213,.081,.08],
    [-.105,.094,.101],[-.014,.092,.096],[.033,.076,.083],[.065,.031,.047]],.93,16));
  add(shoulder,'stripe',ivory,loft([[-.182,.089,.092],[-.153,.092,.097]],.93,16));
  if (s > 0) {
    oval(shoulder,'roundel',deep,.089,-.074,0,.011,.054,.054);
    pad(shoulder,'patch',gold,.102,-.074,0,.003,.026,.025,.0,0,0);
  }
  add(elbow,'sleeve',teal,loft([[-.228,.063,.059],[-.202,.075,.075],[-.159,.081,.076],[-.14,.075,.073],
    [-.098,.085,.082],[-.011,.084,.083],[.035,.066,.064],[.068,.035,.035]],.95,16));
  add(elbow,'cuff',deep,loft([[-.254,.055,.054],[-.243,.066,.066],[-.204,.069,.068],[-.197,.065,.067]]));
  oval(wrist,'glove',ink,0,-.053,.009,.056,.078,.066);
  oval(wrist,'palm',navy,s*.018,-.058,.008,.047,.061,.055);
  oval(wrist,'thumb',ink,-s*.037,-.053,.048,.036,.053,.027,-s*.38);
  for (let k=0;k<4;k++) oval(wrist,'fingers',ink,-s*.008,-.1+.006*Math.abs(k-2),.055-k*.032,.042,.037,.019);
  pad(wrist,'tab',orange,s*.061,-.045,.005,.005,.015,.024);
}

function trousers(hip, knee, ankle, s, { add, pad, seam }) {
  add(hip,'trousers',navy,loft([[-.344,.081,.086],[-.306,.092,.099],[-.255,.092,.101,-.006],[-.225,.1,.104],
    [-.108,.102,.119],[.015,.097,.123],[.079,.08,.107]],.84,16));
  pad(hip,'cargo pocket',slate,s*.094,-.17,-.005,.027,.081,.083);
  pad(hip,'snap flap',navy,s*.112,-.127,-.005,.015,.027,.085);
  pad(hip,'tag',gold,s*.128,-.126,.032,.004,.013,.012);
  add(knee,'leg',navy,loft([[-.307,.071,.074],[-.258,.078,.082,-.005],[-.236,.073,.078],
    [-.186,.086,.093,-.01],[-.08,.089,.097,-.008],[-.011,.088,.095],[.048,.072,.073],[.069,.038,.04]],.94,16));
  add(knee,'turn-up',slate,loft([[-.295,.078,.081],[-.28,.085,.088],[-.247,.083,.088],[-.242,.077,.081]],.8));
  add(ankle,'boot',ink,loft([[-.103,.091,.165,.053],[-.057,.095,.166,.053],[-.022,.091,.152,.046],
    [.004,.083,.107,.014],[.055,.079,.091],[.076,.075,.082]],.73));
  add(ankle,'sole',ivory,loft([[-.119,.085,.159,.057],[-.111,.099,.173,.056],[-.081,.1,.173,.056],[-.074,.095,.17,.055]],.68));
  add(ankle,'toe',slate,loft([[-.078,.095,.089,.136],[-.057,.095,.09,.136],[-.025,.084,.075,.132],[.001,.058,.05,.118]],.82));
  for (let k=0;k<3;k++) seam(ankle,'laces',ivory,.006,[[-.049,.016-k*.012,.088+k*.024],[0,.026-k*.012,.106+k*.024],[.049,.016-k*.012,.088+k*.024]]);
  pad(ankle,'boot tab',orange,0,.042,-.089,.019,.051,.011);
}

// The six looks are keyed by the original PCID, not by a second set of score thresholds.
const uniforms = [null, { [teal]:0x297599, [orange]:0xf9a72f },
  { [teal]:0x17806a, [ivory]:0xffdd86 }, { [teal]:0x4659a9, [orange]:0xfa5962 },
  { [teal]:0xe3eced, [orange]:0x16b7ae, [navy]:0x354978 }, { [teal]:0x202e4e, [orange]:0xffb932, [ivory]:0xffdf77 }];
function insignia(id, head, body, {add, pad, oval, seam}) {
  const trim = id === 5 ? 0xffb632 : 0xfdf2d9, shell = [0,0x244e79,0x1d715a,0x444685,0xf4efd7,0x25304f][id];
  for (const s of sides) {
    for (let i=0; i<Math.min(id,3); i++) pad(body,'rank tab',trim,.031*s,.267-i*.032,-.349,.04,.009,.006,-s*.52);
    if (id >= 2) pad(body,'shoulder trim',trim,.204*s,.535,-.021,.076,.02,.104,s*.16);
    if (id >= 3) {
      pad(body,'pack fin',shell,s*.19,.325,-.22,.047,.16,.065,-.12*s);
      pad(body,'fin band',trim,s*.19,.369,-.22,.049,.021,.067,-.12*s);
    }
  }
  if (id === 1) {
    seam(head,'sun visor',gold,.018,[[-.14,.203,.022],[-.113,.222,.12],[0,.23,.168],[.113,.222,.12],[.14,.203,.022]]);
    oval(head,'peak',shell,0,.223,.165,.153,.016,.095);
  } else if (id === 2) {
    oval(head,'beret',shell,.023,.314,0,.192,.104,.203,-.19);
    oval(head,'badge',trim,-.068,.303,.182,.03,.033,.009);
  } else {
    add(head,'flight cap',shell,loft([[.213,.157,.182],[.23,.167,.195],[.302,.156,.186],[.377,.112,.128],[.4,.047,.066]],.92));
    add(head,'piping',trim,loft([[.221,.169,.196],[.239,.169,.199]],.92));
    oval(head,'crest',gold,0,.295,.187,.039,.038,.008);
    if (id >= 4) for (const s of sides) {
      pad(head,'ear vane',trim,.15*s,.317,-.04,.026,.096,.038,-.34*s);
      if (id === 5) pad(head,'wing',gold,.199*s,.307,-.048,.063,.026,.026,.58*s);
    }
    if (id === 5) oval(head,'plume',0xff5534,0,.391,-.06,.042,.087,.194,0,0,.17);
  }
}

export function createScout(id = 0) {
  const root = new T.Group(); root.name = 'Alan';
  const fabric = new T.MeshStandardMaterial({ vertexColors:true, roughness:.69, metalness:0 });
  const cut = tailor(fabric, uniforms[id]), waist = joint(root,'waist',0,.775), body = joint(waist,'coat'), head = joint(body,'head',0,.713,.01);
  if (id) insignia(id,head,body,cut);
  const eyes = portrait(head,cut);
  jacket(body,cut);
  cut.add(waist,'hip',navy,loft([[-.103,.124,.096],[-.053,.175,.115],[.019,.181,.116],[.079,.162,.108]],.77));
  const limbs = sides.map(s => {
    const shoulder = joint(body,'shoulder'+s,.214*s,.49,-.012), elbow = joint(shoulder,'elbow'+s,0,-.287), wrist = joint(elbow,'wrist'+s,0,-.249);
    const hip = joint(waist,'hip'+s,s*.096), knee = joint(hip,'knee'+s,0,-.321), ankle = joint(knee,'ankle'+s,0,-.335);
    sleeve(shoulder,elbow,wrist,s,cut); trousers(hip,knee,ankle,s,cut);
    return { s, shoulder, elbow, wrist, hip, knee, ankle };
  });
  cut.finish();
  root.pose = (mode, t, phase = t * (mode === 'walk' ? 3 : 4)*pi) => {
    const ride = mode === 'ride', drop = mode === 'drop', hit = mode === 'hit', run = mode === 'run';
    const swing = run ? .72 : mode === 'walk' ? .41 : 0, stride = Math.sin(phase)*swing;
    const breath = Math.sin(t*2.8), recoil = hit ? Math.pow(Math.sin(t*pi),2) : 0;
    waist.rotation.y = stride*.21;
    body.rotation.set((run ? .19 : .025) + breath*.014 - recoil*.41, -stride*.49, .016*breath + recoil*.13);
    head.rotation.set(-body.rotation.x*.65+.018*breath,stride*.24+.075*Math.sin(t*1.6),-.034-.03*breath);
    for (const eye of eyes) eye.scale.y = 1 - .91*Math.max(0,1-Math.abs(t%3.7-2.4)*14);
    let support = 0;
    for (const {s,shoulder,elbow,wrist,hip,knee,ankle} of limbs) {
      const forward = stride*s, swingLeg = Math.max(0,Math.cos(phase)*s);
      const bend = .14 + swingLeg*1.52*swing;
      hip.rotation.set(ride ? -1.37 : drop ? -.36+s*.21 : -bend*.5-forward,0,s*(ride ? .22 : .071),'ZXY');
      knee.rotation.x = ride ? 1.41 : drop ? .68 : bend;
      const pitch = hip.rotation.x + knee.rotation.x;
      ankle.rotation.set(-pitch,0,-hip.rotation.z,'XZY');
      ankle.rotateY(.12*s);
      // Keep the lower sole in contact without moving the game object.
      support = Math.max(support,.119 + Math.cos(hip.rotation.z)*(.321*Math.cos(hip.rotation.x)+.335*Math.cos(pitch)));
      shoulder.rotation.set(drop ? -2.48 : ride ? -.83 : .08+forward*.89+recoil*.57,0,s*(drop ? .46 : .192+.05*swing));
      elbow.rotation.set(drop ? -.42 : ride ? -.6 : -.29-swing*1.06-.08*breath,0,0);
      wrist.rotation.set(0,0,-s*.09);
    }
    waist.position.y = ride || drop ? .775 : support + (run ? .065*stride*stride : 0);
  };
  root.pose('idle',0);
  root.userData.sculptRuntime = { joints: {waist,body,head}, limbs, fabric };
  return root;
}
