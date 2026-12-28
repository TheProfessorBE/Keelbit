"""Keelbit A1 desktop enclosure. Units are mm. CadQuery 2.6.1.
Origin is the left PCB edge, y up, top copper z=0. Main board spans
x=0..58 and y=-34..2. Lids are face-down in STL and assembled in STEP.
SPDX-License-Identifier: CERN-OHL-P-2.0
"""
from pathlib import Path
import math
import cadquery as cq
import trimesh
import json

OUT=Path(__file__).resolve().parent
W=58.0
D=36.0
X,Y=29,-16
SCREWS=[(3,-1),(55,-1),(3,-31),(55,-31)]
SMA=(50,-10.615)
RST=(19.29,-11.555)
BOOT=(19.29,-20.445)
WALL=1.90
GAP=.45
SEAM=6.8
TOP=SEAM+2
FLOOR=-7.6
PILOT=2.1
HOLE=2.96
SCREW=12
SEAT=TOP-1.8
R=2
def box(x,y,z,w,d,h):
    return cq.Workplane("XY").box(w,d,h,centered=(True,True,False)).translate((x,y,z))
def cyl(x,y,z,r,h):
    return cq.Workplane('XY').circle(r).extrude(h).translate((x,y,z))
def block(extra,z,h,rad=None):
    return box(X,Y,z,W+2*extra,D+2*extra,h).edges('|Z').fillet(rad or R+extra)
def base():
    shell=block(GAP+WALL,FLOOR,SEAM-FLOOR).edges('<Z').fillet(.8)
    shell=shell.cut(block(GAP,FLOOR+2,SEAM-FLOOR+1))
    # Drop-in USB port and coax exit slots open upwards. No support roof.
    shell=shell.cut(box(-1.3,-16,-.95,6,14,10))
    shell=shell.cut(box(23.6,-35,3.3,3.5,6,5))
    for x,y in SCREWS:
        shell=shell.union(cyl(x,y,FLOOR+1.6,2.50,-1.6-(FLOOR+1.6)))
        shell=shell.cut(cyl(x,y,-5.95,PILOT/2,5))
        shell=shell.cut(cq.Solid.makeCone(PILOT/2,1.38,.42,cq.Vector(x,y,-2.0)))
    return shell
def stroke(x,y,dx,dy,width=.68):
    h=math.hypot(dx,dy)
    ob=box(0,0,TOP-.44,h+.1,width,.64)
    return ob.rotate((0,0,0),(0,0,1),math.degrees(math.atan2(dy,dx))).translate((x+dx/2,y+dy/2,0))
def letter(s,x,y,size):
    return cq.Workplane('XY').text(s,size,.65,font='Arial',kind='bold',combine=False).translate((x,y,TOP-.44))
def lid(sma):
    top=block(GAP+WALL,SEAM,TOP-SEAM).edges('>Z').fillet(.48)
    for x,y in SCREWS:
        # 0.18 mm board headroom at nominal thickness.
        top=top.union(cyl(x,y,.18,2.47,SEAM+.1-.18))
        top=top.cut(cyl(x,y,0,HOLE/2,TOP+.3))
        top=top.cut(cyl(x,y,SEAT,2.7,2.2))
    top=top.cut(cyl(*SMA,SEAM-.25,6.85 if sma else 1.6,3))
    for x,y in [BOOT,RST]:top=top.cut(cyl(x,y,SEAM-.1,1.18,2.5))
    top=top.cut(letter("RST",13.5,RST[1],1.85)).cut(letter("BOOT",13.2,BOOT[1],1.85))
    top=top.cut(letter("KEELBIT",32.7,-17.35,4.0))
    top=top.cut(letter("AIS   /   WI-FI",32.7,-22.3,1.92))
    if not sma:top=top.cut(letter("ANT",49.9,-14.5,1.85))
    for line in [(28.95,-10.99,7.5,0),(28.95,-10.99,1.9,-2.03),(36.45,-10.99,-1.95,-2.03),
                 (30.85,-13.02,3.65,0),(32.7,-10.99,0,5.25),(32.7,-5.74,3.04,-3.38),
                 (35.74,-9.12,-3.04,0)]:
        top=top.cut(stroke(*line))
    return top
def board():
    pcb=block(0,-1.6,1.6)
    for p in SCREWS:pcb=pcb.cut(cyl(*p,-2,1.35,3))
    return pcb
def save(obj,name,flip=False):
    assert obj.val().isValid() and len(obj.solids().vals())==1,name
    cq.exporters.export(obj,str(OUT/(name+'.step')))
    printed=obj.rotate((0,0,0),(1,0,0),180) if flip else obj
    bb=printed.val().BoundingBox()
    printed=printed.translate((-bb.xmin,-bb.ymin,-bb.zmin))
    path=OUT/(name+'.stl')
    cq.exporters.export(printed,str(path),tolerance=.025,angularTolerance=.11)
    mesh=trimesh.load_mesh(path)
    assert mesh.is_volume and mesh.is_watertight and len(mesh.split())==1,name
    assert abs(mesh.volume-obj.val().Volume())/mesh.volume<.002
    print(name,'extents',mesh.extents.round(2),'PLA g',round(mesh.volume*.00124,2),'solid and closed',flush=True)
    return dict(extents_mm=mesh.extents.round(2).tolist(),volume_mm3=round(float(mesh.volume),1))
def overlap(a,b):
    # Both faces may meet on a plane without a volumetric collision.
    return a.val().intersect(b.val()).Volume()
def verify(lower,upper,coax):
    items={
        'board':board(),
        'XIAO':box(10.4,-16,.03,20.98,17.80,1.30),
        'USB-C':box(2.07,-16,1.27,7.5,9.0,3.3),
        'USB-plug':box(-6.9,-16,-.55,11.0,13.4,6.95),
        'radio':box(35.5,-17.6,.02,16.5,17,3.1),
        'UFL':cyl(19.48,-16,1.27,1.8,3.6),
        'side-slot':box(23.6,-35,4.2,2.1,5,1.7),
        'RESET':cyl(*RST,1.15,.85,9),
        'BOOT':cyl(*BOOT,1.15,.85,9)}
    if coax:
        items['SMA-body']=box(*SMA,-4.0,6.4,6.4,6.8)
        items['SMA-nut']=cyl(*SMA,2.8,6.4,13)
    else:items['wire']=cyl(*SMA,-3,1.25,18)
    assert overlap(lower,upper)<1e-6
    for name,obj in items.items():
        for case in (lower,upper):
            v=overlap(case,obj)
            assert v<1e-6,(name,v)
    for x,y in SCREWS:
        assert 6.85+2.7<math.hypot(x-SMA[0],y-SMA[1])
    assert SEAT-SCREW> -5.95 and SCREW-SEAT-1.6>=3
    print('Zero intersections in',len(items),'assembly and plug envelopes')
if __name__=='__main__':
    lower=base()
    data={'base':save(lower,'base')}
    for coax in [True,False]:
        upper=lid(coax)
        name='lid-sma' if coax else 'lid-wire'
        data[name]=save(upper,name,True)
        verify(lower,upper,coax)
    (OUT/'dimensions.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
