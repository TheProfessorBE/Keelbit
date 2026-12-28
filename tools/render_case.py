"""Blender 4.0 studio render of the real KiCad GLB and printed STL meshes.
See enclosure/README.md for the headless commands. Coordinates in mm.
SPDX-License-Identifier: MIT
"""
import sys
import math
from pathlib import Path
import bpy
from mathutils import Vector, Matrix

root = Path(__file__).resolve().parents[1]
args = sys.argv[sys.argv.index('--') + 1:]
pcb_file = Path(args[0]).resolve()
mode = args[1] if len(args) > 1 else 'closed'
draft = 'draft' in args
b1 = 'b1' in args
compare = mode in ('boards', 'bare')
assert compare or mode in ('closed', 'exploded', 'pair')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'
sc.unit_settings.scale_length = .001
sc.render.engine = 'CYCLES'
sc.cycles.samples = 7 if draft else 44
sc.cycles.max_bounces = 6
sc.cycles.use_denoising = True
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.resolution_percentage = 52 if draft else 100
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
sc.world = bpy.data.worlds.new('Studio sky')
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value = (.78, .88, 1, 1)
bg.inputs[1].default_value = .46

def material(name, color, rough=.42, metal=0, grain=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    p = nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if grain:
        coord = nodes.new('ShaderNodeTexCoord')
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 10
        noise.inputs['Detail'].default_value = 2.5
        b = nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value = .24
        b.inputs['Distance'].default_value = .045
        for src, dst in [(coord.outputs['Object'],noise.inputs['Vector']),
                         (noise.outputs['Fac'],b.inputs['Height']),
                         (b.outputs['Normal'],p.inputs['Normal'])]:
            m.node_tree.links.new(src,dst)
    return m

body = material('Marine blue', (.012, .035, .063), .39, 0, True)
top = material('Pacific teal', (.035, .087, .245) if b1 else (.007, .071, .096), .55, 0, True)
letter = material('Paint in grooves', (.98, .986, .955), .48)
paint = letter.node_tree.nodes.get('Principled BSDF')
paint.inputs['Emission Color'].default_value = (.86, .95, .96, 1)
paint.inputs['Emission Strength'].default_value = .38
steel = material('Stainless',(.47, .54, .58),.26,.9)
socket = material('Socket shadow', (.018, .027, .041), .4, .55)
ground = material('Studio', (.66,.727,.773), .8)
brass = material('Gold plating', (.99, .56, .12), .24, .81)

def bevel(ob, width=.065, segments=3):
    if hasattr(ob.data, 'use_auto_smooth'):
        ob.data.use_auto_smooth = True
    mod = ob.modifiers.new('Edge highlights','BEVEL')
    mod.width, mod.segments = width, segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = .36
    mod.harden_normals = True
    ob.modifiers.new('Surface normals','WEIGHTED_NORMAL')

def printed(name, mat, loc, lid=False):
    folder = root / 'enclosure'
    if lid and b1:
        folder = folder / 'B1'
    file = str(folder / (name + '.stl'))
    if hasattr(bpy.types, 'WM_OT_stl_import'):
        bpy.ops.wm.stl_import(filepath=file, use_scene_unit=False)
    else:
        bpy.ops.import_mesh.stl(filepath=file)
    ob = bpy.context.object
    print('STL',name,tuple(ob.dimensions),flush=True)
    assert abs(ob.dimensions.x-62.70) < .02
    ob.name = name
    ob.location = loc
    ob.data.materials.append(mat)
    if lid:
        ob.rotation_euler.x = math.pi
        # Paint fill on the actual engraved floors of the printed part.
        ob.data.materials.append(letter)
        for f in ob.data.polygons:
            if abs(f.center.z - .44) < .003 and f.normal.z < -.98:
                f.material_index = 1
    bevel(ob, .048, 3)
    return ob

def populate(dx, dy, dz, source=pcb_file):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(source), import_pack_images=False)
    objects = list(bpy.context.selected_objects)
    bpy.context.view_layer.update()
    offset = Matrix.Translation((dx, dy, dz-1.595))
    for ob in objects:
        if ob.parent is None:
            ob.matrix_world = offset @ ob.matrix_world
        if ob.type != 'MESH':
            continue
        if ob.name.startswith('SMA') or ob.name.startswith('gold'):
            for slot in ob.material_slots:
                if slot.material is None:
                    continue
                rgb = slot.material.diffuse_color
                if rgb[0] > 1.32 * rgb[2]:
                    slot.material = brass
    bpy.context.view_layer.update()
    vertices = [ob.matrix_world @ Vector(v) for ob in objects if ob.type=='MESH' for v in ob.bound_box]
    bounds = [(min(v[k] for v in vertices),max(v[k] for v in vertices)) for k in range(3)]
    print('Assembly',bounds,flush=True)
    if mode=='bare':
        assert abs(bounds[0][1] - dx - 58.0) < .1
        return
    assert abs(bounds[0][1] - dx - 65.3) < .05 and abs(bounds[2][1] - dz - 9.50) < .05

def cap(x,y,z):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=2.28, depth=1.55,
                                       location=(x,y,z+.775))
    screw = bpy.context.object
    screw.data.materials.append(steel)
    bevel(screw,.22,4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=.98,depth=1.17,
                                       location=(x,y,z+1.5))
    cut = bpy.context.object
    cut.rotation_euler[2] = .34*x
    diff = screw.modifiers.new('Hex recess','BOOLEAN')
    diff.operation = 'DIFFERENCE'
    diff.object = cut
    cut.hide_render = True
    bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=.958,depth=.015,
                                       location=(x,y,z+.92))
    bpy.context.object.rotation_euler[2] = .34*x
    bpy.context.object.data.materials.append(socket)
def assembly(dx=0, dy=0, opened=False, exploded=False):
    printed('base', body, (dx-2.35,dy-36.35,-7.6))
    if not opened:
        dz = 35 if exploded else 0
        printed('lid-sma', top, (dx-2.35,dy+4.35,15.2+dz),True)
        if not exploded:
            for x in (3,55):
                for y in (-1,-31):
                    cap(dx+x,dy+y,13.285)
    populate(dx,dy,17 if exploded else 0)

if compare:
    # Two real board exports in one orthographic shot, with identical orientation.
    indigo = material('Ink', (.008,.025,.065), .92)
    sea = material('Accent', (.001,.057,.071), .95)
    def caption(s,x,y,size,mat):
        font=bpy.data.curves.new('Caption',type='FONT')
        bold=Path('C:/Windows/Fonts/arialbd.ttf')
        if bold.exists():
            font.font=bpy.data.fonts.load(str(bold),check_existing=True)
        font.body=s
        font.align_x='CENTER'
        font.align_y='CENTER'
        font.size=size*1.14
        font.space_character=1.05
        ob=bpy.data.objects.new('Caption',font)
        sc.collection.objects.link(ob)
        ob.location=(x,y,-3.499 if mode=='boards' else -1.69)
        ob.data.materials.append(mat)
    for dx,src,title,desc in [
        (-38.3,pcb_file, 'A2     /     XL1278-SMT', 'SX1278     +     CONTINUOUS FSK'),
        (38.3,Path(args[2]).resolve(), 'B1     /     E22-170M22S', 'SX1262     +     SPI PACKETS')]:
        populate(dx,0,0,src)
        at=dx+(29 if mode=='bare' else 31.8)
        caption(title,at,9.4,4.0,indigo)
        caption(desc,at,-40.2,2.55,sea)
    ground=material('Pale blue',(.78,.843,.877),.95)
elif mode == 'pair':
    assembly(-39,1)
    assembly(36,-1,opened=True)
else:
    assembly(exploded=mode=='exploded')

bpy.ops.mesh.primitive_plane_add(size=2000,location=(29,-16,(-3.515 if mode=='boards' else -1.71) if compare else -7.61))
bpy.context.object.data.materials.append(ground)
def aim(ob,at):
    ob.rotation_euler = (Vector(at)-ob.location).to_track_quat('-Z','Y').to_euler()
def softbox(loc,size,power,color,at=(29,-16,3)):
    bpy.ops.object.light_add(type='AREA',location=loc)
    ob=bpy.context.object
    ob.data.energy=power
    ob.data.color=color
    ob.data.shape='DISK'
    ob.data.size=size
    aim(ob,at)

softbox((-32,-62,91),75,118000,(1,.944,.865))
softbox((95,-10,62),71,63000,(.74,.866,1))
softbox((20,53,53),50,94000,(.89,.95,1))
softbox((-65,-9,16),44,26000,(.78,.926,1))
if mode=='pair':
    softbox((105,-80,80),65,56000,(1,.948,.91))
views = {
    'boards': ((31.8,-86,186),(31.8,-15.5,-3.47),158,2200,800),
    'bare': ((29,-15.5,184),(29,-15.5,-1.62),155,2200,825),
    'closed': ((85,-100,95),(31,-16,3),93,1650,1140),
    'pair': ((70,-150,161),(30,-16,3.8),174,1900,905),
    'exploded': ((104,-122,89),(31,-16,21),106,1320,1330)
}
camera,focus,width,sc.render.resolution_x,sc.render.resolution_y = views[mode]
bpy.ops.object.camera_add(location=camera)
cam = bpy.context.object
sc.camera = cam
cam.data.type='ORTHO'
cam.data.ortho_scale=width
cam.data.clip_end=1600
aim(cam,focus)
sc.render.filepath = str(pcb_file.parent/(mode+'.png') if draft else root/'docs'/(('b1-' if b1 else '')+'case-'+mode+'.png'))
if compare and not draft:sc.render.filepath=str(root/'docs'/('compare-'+mode+'.png'))
bpy.ops.render.render(write_still=True)
