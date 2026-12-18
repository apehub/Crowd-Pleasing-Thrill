const fs=require('fs'),path=require('path'),read=n=>fs.readFileSync(path.resolve(__dirname,n),'utf8');
const src=read('../../web/shaman-code.html');
function cut(a,b){let i=src.indexOf(a),j=src.indexOf(b,i);if(i<0||j<i)throw Error(a);return src.slice(i,j)}
const engine=cut('<script>','const figures=[build(');
const anim='const figures=[build(false)],feet=[[{},{}]],pose=0,staff=true;\n'+cut('const rest=figures','const motionButtons')+cut('function animateRig','function tick(now)');
const out=read('shell.in')+engine+anim+read('forest.js')+'\n'+read('battle.js')+'\n</script>';
new Function(out.slice(out.indexOf('<script>')+8,out.lastIndexOf('</script>')));
fs.writeFileSync(path.resolve(__dirname,'../../web/mistfire.html'),out);console.log(Buffer.byteLength(out));