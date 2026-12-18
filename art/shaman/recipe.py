"""Run with Blender -b -t 2 -P recipe.py. Capture construction arguments, never meshes."""
from pathlib import Path
from mathutils import Vector as V
from math import *
import json,types
src=Path(__file__).parent
def read(k):return (src/(k+'.py')).read_text('utf8')
def clean(x):
 if isinstance(x,(tuple,list,V)):return [clean(v) for v in x]
 return round(x,6) if isinstance(x,float) else x
palette={}
def mat(name,c,*args):palette[name]=c
sculpt=read('sculpt');exec(sculpt[sculpt.index('for key,value'):sculpt.index('# Closed')])
def record(op):
 def do(*args):calls.append(clean([op,*args]))
 return do
part=record('part');box=record('box');oval=record('oval');line=record('line');seg=record('seg');pin=record('pin');sweep=record('sweep');feather=record('feather');carved=record('carved')
owner=types.SimpleNamespace(rotation_euler=types.SimpleNamespace())
def lathe(name,rows,c,n=20,power=2,warp=None):record('lathe')(name,rows,c,n,power)
def quilt(name,fn,n,m,c,edge=None):record('quilt')(name,n,m,c,edge)
head=read('head');head=head[:head.index('def carved')]+head[head.index('def loop2'):head.index('def feather')]+head[head.index("part('Crown'"):]
gesture=read('gesture');gesture=gesture[:gesture.index('    def subtract')]+gesture[gesture.index('    for s in (-1,1):',gesture.index('    def subtract')):];subtract=lambda x:None
calls=[];exec(head);outfit=read('outfit');exec(outfit[:outfit.index('    side,cn=')].rsplit('for s in',1)[0]);common=calls
poses=[]
for neutral in (False,True):
 calls=[];exec('for s in (-1,1):\n'+outfit[outfit.index('    side,cn='):]);exec(gesture);poses.append(calls)
web=src.parents[1]/'web';p=web/'shaman-code.html';lib=(web/'vendor/three.module.min.js').read_text('utf8');code,exp=lib.rsplit('export{',1)
names=','.join(':'.join(x.strip().split(' as ')[::-1]) for x in exp.split('}')[0].split(','))
engine='<script>/*'+(web/'vendor/LICENSE').read_text('utf8')+'*/\nconst THREE=(()=>{'+code+';return {'+names+'}})();\n'
recipe=json.dumps([palette,common,*poses],ensure_ascii=False,separators=(',',':')).replace('],["part"','],\n["part"')
html=readpage=(src/'viewer.in').read_text('utf8').replace('/*ENGINE*/',engine).replace('/*RECIPE*/',recipe)
assert len(engine)>680000 and len(html)>700000 and html.count('</script>')==1
p.write_text(html,'utf8');print(len(html),len(common),[len(x) for x in poses])
