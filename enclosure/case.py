"""Keelbit A2 and B1 desktop enclosure. Units are mm. CadQuery 2.6.1.
Origin is the left PCB edge, y up, top copper z=0. Main board spans
x=0..58 and y=-34..2. Lids are face-down in STL and assembled in STEP.
SPDX-License-Identifier: CERN-OHL-P-2.0
"""
from pathlib import Path
import math
import cadquery as cq
import trimesh
import json
import argparse

OUT=Path(__file__).resolve().parent
W=58.0
D=36.0
X,Y=29,-16
SCREWS=[(3,-1),(55,-1),(3,-31),(55,-31)]
SMA=(53.8,-10.615)
RST=(19.29,-11.555)
BOOT=(19.29,-20.445)
WALL=1.90
GAP=.45
SEAM=6.8
RF_AXIS=6.4
SLOT=13.0
SLOT_Z=-.1
ROOF=12.9
TOP_SMA=15.2
TOP_WIRE=8.8
FLOOR=-7.6
PILOT=2.1
HOLE=2.96
def hardware(sma):
    # Top surface, fastener seat and under-head length.
    return (TOP_SMA,13.25,18) if sma else (TOP_WIRE,7.0,12)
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
    shell=shell.cut(box(59.4,SMA[1],SLOT_Z,4,SLOT,9))
    for x,y in SCREWS:
        shell=shell.union(cyl(x,y,FLOOR+1.6,2.50,-1.6-(FLOOR+1.6)))
        shell=shell.cut(cyl(x,y,-5.95,PILOT/2,5))
        shell=shell.cut(cq.Solid.makeCone(PILOT/2,1.38,.42,cq.Vector(x,y,-2.0)))
    return shell
def stroke(z,x,y,dx,dy,width=.68):
    h=math.hypot(dx,dy)
    ob=box(0,0,z-.44,h+.1,width,.64)
    return ob.rotate((0,0,0),(0,0,1),math.degrees(math.atan2(dy,dx))).translate((x+dx/2,y+dy/2,0))
def letter(z,s,x,y,size):
    return cq.Workplane('XY').text(s,size,.65,font='Arial',kind='bold',combine=False).translate((x,y,z-.44))
def lid(sma,b1=False):
    TOP,SEAT,_=hardware(sma)
    top=block(GAP+WALL,SEAM,TOP-SEAM).edges('>Z').fillet(.48)
    if sma:
        top=top.cut(block(GAP,SEAM-.25,ROOF-SEAM+.25))
        top=top.cut(box(59.4,SMA[1],SEAM-.2,4,SLOT,ROOF-SEAM+.2))
    else:
        # The short wire lid closes the unused SMA slot in the common base.
        top=top.union(box(59.4,SMA[1],SLOT_Z+.35,WALL,SLOT-.7,SEAM-SLOT_Z))
    for x,y in SCREWS:
        # 0.18 mm board headroom at nominal thickness.
        top=top.union(cyl(x,y,.18,2.47,TOP-.24))
        top=top.cut(cyl(x,y,0,HOLE/2,TOP+.3))
        top=top.cut(cyl(x,y,SEAT,2.7,TOP-SEAT+.2))
    if not sma:top=top.cut(cyl(*SMA,SEAM-.25,1.6,3))
    for x,y in [BOOT,RST]:top=top.cut(cyl(x,y,SEAM-.1,1.18,TOP-SEAM+.2))
    top=top.cut(letter(TOP,"RST",13.5,RST[1],1.85)).cut(letter(TOP,"BOOT",13.2,BOOT[1],1.85))
    top=top.cut(letter(TOP,"KEELBIT",32.7,-17.35,4.0))
    top=top.cut(letter(TOP,"AIS   /   WI-FI",32.7,-22.3,1.92))
    if b1:
        top=top.cut(letter(TOP,"B1   /   E22-170",32.7,-26.15,1.94))
        # Identification mark at the VHF end, visible from the desk.
        top=top.cut(letter(TOP,"VHF",52.0,-10.65,1.95)) if sma else top
        top=top.cut(stroke(TOP,46.6,-7.2,0,-18.95,.51))
    if not sma:top=top.cut(letter(TOP,"ANT",49.9,-14.5,1.85))
    for line in [(28.95,-10.99,7.5,0),(28.95,-10.99,1.9,-2.03),(36.45,-10.99,-1.95,-2.03),
                 (30.85,-13.02,3.65,0),(32.7,-10.99,0,5.25),(32.7,-5.74,3.04,-3.38),
                 (35.74,-9.12,-3.04,0)]:
        top=top.cut(stroke(TOP,*line))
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
def verify(lower,upper,coax,b1=False):
    items={
        'board':board(),
        'XIAO':box(10.4,-16,.03,20.98,17.80,1.30),
        'USB-C':box(2.07,-16,1.27,7.5,9.0,3.3),
        'USB-plug':box(-6.9,-16,-.55,11.0,13.4,6.95),
        'radio':box(35.5,-17.6,.02,16.5,17,3.1),
        'UFL':cyl(19.48,-16,1.27,1.8,3.6),
        'side-slot':box(23.6,-35,4.2,2.1,5,1.7),
        'RESET':cyl(*RST,1.15,.85,17),
        'BOOT':cyl(*BOOT,1.15,.85,17)}
    if b1:
        # Allow extra room around both the shield and the unused radio IPEX.
        items['radio']=box(36.2,-18.345,.01,14.4,20.4,3.35)
        items['bypass']=box(24.95,-22.855,.01,3.9,3.05,1.7)
        items['WiFi-lead']=box(23.6,-25.5,4.2,2.1,19.5,1.7)
        items['WiFi-turn']=box(21.54,-16,4.2,6.32,2.1,1.7)
        for k in ('radio','bypass','XIAO'):
            for cable in ('WiFi-lead','WiFi-turn'):
                assert overlap(items[k],items[cable])<1e-6
    if coax:
        # Plated body, pin space and horizontal 12 mm mating plug envelope.
        items['SMA-body']=box(*SMA,-3.65,6.4,6.4,13.35)
        items['SMA-barrel']=box(SMA[0]+7.25,SMA[1],3.1,8.9,6.6,6.6)
        items['SMA-nut']=cq.Workplane('YZ',origin=(SMA[0]+4,SMA[1],RF_AXIS)).circle(6).extrude(24)
        # Allows insertion of a pre-soldered assembly vertically into the base.
        assert overlap(lower,box(SMA[0]+7.25,SMA[1],3.1,8.9,6.6,23))<1e-6
        assert SLOT>=13 and ROOF>=RF_AXIS+6.5 and SLOT_Z<=RF_AXIS-6.5+1e-6
    else:items['wire']=cyl(*SMA,-3,1.25,18)
    assert overlap(lower,upper)<1e-6
    for name,obj in items.items():
        for case in (lower,upper):
            v=overlap(case,obj)
            assert v<1e-6,(name,v)
    TOP,SEAT,SCREW=hardware(coax)
    for x,y in SCREWS:
        assert SLOT/2+2.7<math.hypot(x-SMA[0],y-SMA[1])
        driver=cyl(x,y,SEAT,2.55,20)
        assert overlap(upper,driver)<1e-6
        for obj in items.values():assert overlap(obj,driver)<1e-6
    assert SEAT-SCREW> -5.95 and SCREW-SEAT-1.6>=3
    print('Zero intersections in',len(items),'assembly and plug envelopes')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--b1',action='store_true',help='Check the shared base and build the E22 lids')
    b1=p.parse_args().b1
    lower=base()
    if b1:
        shipped=cq.importers.importStep(str(OUT/'base.step'))
        assert abs(overlap(lower,shipped)-lower.val().Volume())<1.e-4
        assert abs(shipped.val().Volume()-lower.val().Volume())<1.e-4
        data={'base':json.loads((OUT/'dimensions.json').read_text())['base']}
        OUT=OUT/'B1'
        OUT.mkdir(exist_ok=True)
    else:
        data={'base':save(lower,'base')}
    for coax in [True,False]:
        upper=lid(coax,b1)
        name='lid-sma' if coax else 'lid-wire'
        data[name]=save(upper,name,True)
        verify(lower,upper,coax,b1)
    (OUT/'dimensions.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
