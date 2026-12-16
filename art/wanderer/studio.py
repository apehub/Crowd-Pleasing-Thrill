import bpy,sys,json
from pathlib import Path
from mathutils import Vector as V
from math import sin,cos,radians
src=Path(__file__).resolve().parent
exec(compile((src/'sculpt.py').read_text('utf8'),'sculpt.py','exec'))

def lamp(name,position,power,diameter,tint):
    data=bpy.data.lights.new(name,'AREA'); data.shape='DISK';data.size=diameter;data.energy=power;data.color=tint
    ob=bpy.data.objects.new(name,data);sc.collection.objects.link(ob);ob.location=position
    ob.rotation_euler=(V((0,0,.49))-ob.location).to_track_quat('-Z','Y').to_euler();ob.hide_set(True)

lamp('Key',(2.45,-1.24,2.43),90,1.6,(1,.95,.86))
lamp('Fill',(-1.6,-1.9,1.1),17,1.9,(.89,.94,1))
lamp('Edge',(-.52,1.72,2.45),69,1.18,(1,.82,.63))
cam=bpy.data.objects.new('Portrait',bpy.data.cameras.new('Orthographic'));sc.collection.objects.link(cam); sc.camera=cam
cam.data.type='ORTHO'; cam.hide_set(True)
def view(yaw,pitch):
    t,p=radians(yaw),radians(pitch); target=V((0,0,.493))
    cam.location=target+V((sin(t)*cos(p),-cos(t)*cos(p),sin(p)))*4
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=1.235
view(24,10)
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            sp=a.spaces.active; sp.overlay.show_overlays=False; sp.clip_start=.002
            sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_distance=1.57;sp.region_3d.view_location=(0,0,.5);sp.region_3d.view_perspective='ORTHO'
            sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO';sp.shading.show_cavity=True
            sp.shading.cavity_type='WORLD';sp.shading.show_specular_highlight=False
sc.render.resolution_x=sc.render.resolution_y=1500 if final else 540
if final:
    bpy.ops.object.select_all(action='DESELECT')
    for ob in list(parts.values())+objects:ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.export_scene.gltf(filepath=str(out/(stem+'.glb')),use_selection=True,export_extras=True,export_apply=True,export_animations=False,export_materials='EXPORT',export_yup=True,export_image_format='AUTO')
    bpy.ops.object.select_all(action='DESELECT')
    sc.render.filepath='//'+suffix+'Portrait.png';bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(stem+'.blend')))
for name,y,p in [('Portrait',24,10),('Front',0,0),('Back',180,0),('Side',-90,0),('Other',90,0)]:
    if neutral and name not in ('Portrait','Front','Back','Side'):continue
    view(y,p);sc.render.filepath=str(out/(suffix+name+'.png'));bpy.ops.render.render(write_still=True)
