import bpy,time,sys,math
sys.path.insert(0,'/home/claude/linkedin-posts/src')
import geometry as G, motion as M, numpy as np
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def mat(n,c,m,r):
    x=bpy.data.materials.new(n); x.use_nodes=True; b=x.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*c,1); b.inputs['Metallic'].default_value=m; b.inputs['Roughness'].default_value=r; return x
MT=dict(brass=mat('b',(.9,.6,.22),1,.25),gold=mat('g',(.95,.65,.25),1,.2),steel=mat('s',(.75,.77,.8),1,.2),blued=mat('bl',(.03,.08,.4),1,.25),ruby=mat('r',(.7,.01,.04),0,.08),plate=mat('p',(.09,.095,.11),1,.35),dial=mat('d',(.8,.78,.72),0,.4))
S=M.state(0.1)
def ob(name,polys,z0,z1,m,bev=.03):
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='2D'; cu.fill_mode='BOTH'
    cu.extrude=(z1-z0)/2-bev; cu.bevel_depth=bev; cu.bevel_resolution=1; cu.offset=-bev
    for p in polys:
        s=cu.splines.new('POLY'); s.points.add(len(p)-1); s.use_cyclic_u=True
        s.points.foreach_set('co',np.c_[p,np.zeros(len(p)),np.ones(len(p))].ravel().astype('f'))
    o=bpy.data.objects.new(name,cu); o.location.z=(z0+z1)/2; cu.materials.append(MT[m]); sc.collection.objects.link(o); return o
for n,p in G.parts().items():
    if p['material']=='dial' or 'hand' in n: continue
    o=ob(n,[p['outline']]+list(p['holes']),p['z0'],p['z1'],p['material']); o.location.x,o.location.y=p['pivot']; o.rotation_euler.z=S['angles'][p['moves']]
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.02,.022,.03,1)
def area(loc,size,e):
    l=bpy.data.lights.new('a','AREA'); l.size=size; l.energy=e; o=bpy.data.objects.new('a',l); o.location=loc; o.rotation_euler=(Vector((-3,-1,2))-Vector(loc)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o)
area((-20,15,30),22,9000); area((25,-10,18),10,3500); area((0,-30,12),16,2500)
c=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); sc.camera=co
co.location=(-4,-34,34); co.rotation_euler=(Vector((-3,-1,2))-co.location).to_track_quat('-Z','Y').to_euler(); c.lens=50
sc.render.resolution_x=1080; sc.render.resolution_y=1920; sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.use_denoising=True; sc.cycles.denoiser='OPENIMAGEDENOISE'
sc.cycles.max_bounces=4; sc.cycles.adaptive_threshold=.05; sc.view_settings.view_transform='AgX'
sc.render.use_persistent_data=True

def go(tag,**k):
    c=sc.cycles
    for a,b in k.items():
        if a=='res': sc.render.resolution_x,sc.render.resolution_y=b
        else: setattr(c,a,b)
    co.location.x+=.05
    sc.render.filepath=f'/tmp/m_{tag}.png'; t=time.time(); bpy.ops.render.render(write_still=True); print('M',tag,round(time.time()-t,1),flush=True)
sc.render.engine='CYCLES'
go('warm',samples=1)
go('1080_1',samples=1)
go('1080_1nod',use_denoising=False)
go('1080_1fast',use_denoising=True,denoising_quality='FAST',denoising_prefilter='FAST')
go('1080_8',samples=8)
go('1080_8_b2',max_bounces=2,use_light_tree=False)
go('1080_8_ada',max_bounces=3,adaptive_threshold=.2,adaptive_min_samples=3)
go('720_8',res=(720,1280))
go('720_6',samples=6)
sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=1080; sc.render.resolution_y=1920
for n in (1,8,8):
    sc.eevee.taa_render_samples=n; go(f'ee{n}')
