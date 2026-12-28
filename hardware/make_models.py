"""Generate original colored clearance models with CadQuery 2.6.1.
Approximate component detail for renders. Fit against physical modules before ordering.
SPDX-License-Identifier: CERN-OHL-P-2.0
"""
from pathlib import Path
import math
import cadquery as cq
OUT=Path(__file__).resolve().parent/'models'
OUT.mkdir(exist_ok=True)
colors={'gold':'D5A948','silver':'AEB7BF','tin':'D5DADB','dark':'24292F','black':'131821',
        'blue':'10508B','ceramic':'B3906E','ivory':'EFE7CF','poly':'1B2131','text':'D1D8D6','red':'7B312A'}
def color(name):
    v=colors.get(name,name)
    return cq.Color(*(int(v[i:i+2],16)/255 for i in [0,2,4]),1)
def box(x,y,z,w,d,h,r=0):
    b=cq.Workplane('XY').box(w,d,h,centered=(True,True,False))
    if r:b=b.edges('|Z').fillet(r)
    return b.translate((x,y,z))
def cyl(x,y,z,r,h):
    return cq.Workplane('XY').circle(r).extrude(h).translate((x,y,z))
def ring(x,y,z,ro,ri,h):
    return cq.Workplane('XY').circle(ro).circle(ri).extrude(h).translate((x,y,z))
class Model:
    def __init__(self,name):
        self.body=cq.Assembly(name=name)
        self.name=name
        self.id=0
    def add(self,shape,c):
        self.id+=1
        self.body.add(shape,name=c+str(self.id),color=color(c))
    def mark(self,x,y,z,s,size=.6,c='text'):
        self.add(cq.Workplane('XY').text(s,size,.018,font='Arial',combine=False).translate((x,y,z)),c)
    def write(self):
        self.body.save(str(OUT/(self.name+'.step')),mode='default')
    def part(self,x,y,z,kind='ceramic',vertical=False):
        w,d=(.5,1.05) if vertical else (1.05,.5)
        self.add(box(x,y,z,w,d,.38,.04),'silver')
        self.add(box(x,y,z+.04,w*(1 if vertical else .62),d*(.62 if vertical else 1),.38,.03),kind)
    def ic(self,x,y,z,size,pins,pitch=.5):
        self.add(box(x,y,z+.055,size,size,.83,.09),'dark')
        for s in (-1,1):
            for i in range(pins):
                off=(i-(pins-1)/2)*pitch
                self.add(box(x+off,y+s*size*.5,z,.23,.5,.18),'silver')
                self.add(box(x+s*size*.5,y+off,z,.5,.23,.18),'silver')
        self.add(cyl(x-size*.36,y+size*.36,z+.885,.16,.01),'black')
def xiao():
    m=Model('XIAO')
    z=1.27
    pcb=box(0,0,.07,20.98,17.8,1.2,1.87)
    for i in range(7):
        x=(i-3)*2.54
        for sign in (-1,1):
            y=sign*7.62
            pad=box(x,sign*8.01,.05,1.57,1.80,1.24,.15)
            for k,r in [(y,.45),(sign*8.9,.45)]:
                hole=cyl(x,k,-.01,r,1.4)
                pcb=pcb.cut(cyl(x,k,-.01,r+.04,1.4))
                pad=pad.cut(hole)
            m.add(pad,'gold')
    m.add(pcb,'poly')
    # USB-C shell, port faces left.
    can=cq.Workplane('XY').box(7.43,8.94,3.2).edges('|X').fillet(1.38).translate((-8.33,0,z+1.6))
    bore=cq.Workplane('XY').box(6.7,8.34,2.65).edges('|X').fillet(1.18).translate((-9.38,0,z+1.59))
    m.add(can.cut(bore),'silver')
    m.add(box(-8.6,0,z+1.25,5.6,6.65,.58,.2),'black')
    for j in range(12):m.add(box(-9.8,(j-5.5)*.5,z+1.835,2.7,.20,.03),'gold')
    for j in (-1,1):
        m.add(box(-8.55,j*4.52,z,3.8,.4,.45),'tin')
        m.add(box(8.95,j*4.445,z,2.63,3.42,.65,.16),'silver')
        m.add(box(8.95,j*4.445,z+.63,1.45,2.14,.55,.35),'black')
    m.ic(.69,2.38,z,5,8)
    m.mark(.69,2.63,z+.9,'ESP32',.73);m.mark(.69,1.76,z+.9,'C3',.73)
    m.add(box(3.49,-1.78,z,2.88,2.18,.83,.2),'silver')
    m.mark(3.49,-1.78,z+.83,'40',.72,'dark')
    m.add(box(9.08,0,z,2.64,2.72,.35,.15),'ivory')
    m.add(ring(9.08,0,z+.3,1.20,.95,.94),'gold')
    m.add(cyl(9.08,0,z+.3,.23,1.02),'gold')
    for x,y in [(-.1,-4.35),(4.78,-4.35)]:
        m.add(box(x,y,z,2.95,1.5,1.03,.12),'dark')
        for dy in (-1,1):
            for xx in (-.96,0,.96):m.add(box(x+xx,y+dy*1.04,z,.36,.68,.33),'silver')
    for x,y in [(-3,4),(-3,2.8),(-3,1),(-3,-.25),(-3,-1.5),(-3,-3),(-3,-4.4),(-1.3,-1.6),(.2,-1.6),(5,1),(5,2.3),(5,3.6),(5,5),(6.6,-.6),(6.6,.6),(6.6,1.8),(6.6,-2.1),(2.55,-4.4)]:m.part(x,y,z,'ceramic',abs(y)>4)
    for j in range(7):
        for y,s in ((-6.1,str(j)),(6.1,['5V','G','3V','10','9','8','7'][j])):
            m.mark((j-3)*2.54,y,z+.005,s,.55)
    m.mark(-8.02,0,z+3.205,'USB-C',.9,'dark')
    m.write()
def radio():
    m=Model('XL1278')
    z=1.07
    pcb=box(0,0,.07,16.5,17,1)
    for sign,ns in [(-1,12),(1,2)]:
        for i in range(ns):
            y=(5.5-i)*1.27
            pad=box(sign*7.7,y,.05,1.1,.94,1.04,.05)
            for dx in (8.25,7.36):
                pcb=pcb.cut(cyl(sign*dx,y,0,.335,1.2))
                pad=pad.cut(cyl(sign*dx,y,0,.31,1.2))
            m.add(pad,'tin')
    m.add(pcb,'blue')
    m.ic(-2.10,-3.18,z,6,8,.65)
    m.mark(-2.1,-2.86,z+.9,'SX1278',.8)
    m.mark(-2.1,-3.95,z+.9,'FSK',.52)
    m.add(box(-3.85,5.15,z,3.45,2.56,.86,.27),'silver')
    m.mark(-3.85,5.15,z+.86,'32.00',.75,'dark')
    for x,y in [(4.35,3.68),(1.54,5.42)]:
        m.add(box(x,y,z,1.6,2.13,.8,.08),'dark')
        for k in (-1,1):
            for a in (-.74,0,.74):m.add(box(x+k*.93,y+a,z,.64,.34,.2),'tin')
    for k in range(6):
        for j in range(2):m.part(-4.6+k*1.46,1.0+j*1.42,z,'dark' if j==0 else 'ceramic',True)
    for i,x in enumerate((2.3,4.0,5.7)):
        for j in range(7):
            if j==2 and i==1:continue
            m.part(x,-5.95+j*1.12,z,'dark' if (i+j)%3==0 else 'ceramic')
    for x,y in [(3.2,6.7),(4.8,6.7),(5.9,5.5),(-.49,4.35),(-.49,5.72),(-5.95,-.2),(-5.95,-1.5),(-5.95,-3.1),(6.13,3.56),(6.13,2.47)]:m.part(x,y,z,'ceramic',True)
    m.mark(0,-7.65,z+.005,'XL1278-SMT',.85)
    m.add(cyl(-6.34,7.02,z+.01,.23,.03),'text')
    m.write()
def e22():
    """Approximate E22-170M22S. Component view rotated 180 degrees."""
    m=Model('E22_170M22S')
    pcb=box(0,0,.03,14,20,.78,.08)
    for i in range(11):
        y=9-1.27*i if i<3 else .89-1.27*(i-3)
        for side in (-1,1):
            x=side*7
            pcb=pcb.cut(cyl(x,y,-.1,.29,1.3))
            pad=box(x-.45*side,y,.01,.9,.80,.83,.03)
            m.add(pad.cut(cyl(x,y,-.1,.25,1.3)),'gold')
    m.add(pcb,'125742')
    outline=[(-5.95,-9.41),(5.95,-9.41),(5.95,5.60),(2.47,5.60),(2.47,9.41),(-5.95,9.41)]
    shield=cq.Workplane('XY').polyline(outline).close().extrude(2.16)
    shield=shield.edges('|Z').fillet(.23).edges('>Z').fillet(.13).translate((0,0,.81))
    m.add(shield,'C6CFCE')
    for s,x,y,size in [('E22-170M22S',-2.85,0,1.70),('EBYTE',-.45,0,1.35),('SX1262    /    SPI',3.65,-2.1,1.02)]:
        label=cq.Workplane('XY').text(s,size,.018,font='Arial',kind='bold',combine=False)
        m.add(label.rotate((0,0,0),(0,0,1),90).translate((x,y,2.973)),'dark')
    m.add(box(1.43,-1.7,2.971,.14,11.9,.018),'dark')
    m.add(cyl(-6.48,9.77,.81,.16,.03),'text')
    x,y=4.47,7.65
    m.add(box(x,y,.81,2.98,2.75,.48,.12),'ivory')
    m.add(ring(x,y,1.29,1.06,.87,.82),'gold')
    m.add(cyl(x,y,1.29,.17,.7),'gold')
    for i in (-1,1):m.add(box(x,y+i*1.35,.81,1.88,.5,.5,.05),'gold')
    m.write()

def sma():
    # BAT BWSMA-KWE-Z001. Centre post is the origin and axis faces +X.
    # Overall 14.5 long, 9.5 high above PCB. Threads represented by rings.
    m=Model('SMA')
    for x in (-2.55,2.55):
        for y in (-2.55,2.55):m.add(box(x,y,-3.50,.90,.90,4.35,.055),'gold')
    m.add(cyl(0,0,-3.5,.45,4.35),'gold')
    m.add(box(0,0,0,6,6,.96,.14).cut(cyl(0,0,-.1,2.05,1.3)),'gold')
    m.add(ring(0,0,.1,2.04,.46,.86),'ivory')
    m.add(box(0,0,.96,6,6,1.3,.22),'gold')
    m.add(cyl(0,0,2.26,2.48,1.22),'gold')
    m.add(box(0,0,3.35,6,6,6.15,.22).edges('>Z or <Z').fillet(.15),'gold')
    def axis(p,x):
        return p.rotate((0,0,0),(0,1,0),90).translate((x,0,6.4))
    m.add(axis(ring(0,0,0,2.62,2.04,8.5),3),'gold')
    for j in range(6):
        ridge=ring(0,0,0,3.10,2.615,.53).edges('>Z or <Z').fillet(.10)
        m.add(axis(ridge,6.65+.70*j),'gold')
    m.add(axis(ring(0,0,0,2.035,.59,8.36),3),'ivory')
    m.add(axis(ring(0,0,0,.58,.38,8.33),3),'gold')
    m.write()
def passive(name):
    m=Model(name)
    cap=name=='C0805'
    h=1.15 if cap else .50
    m.add(box(0,0,.04,1.23 if cap else 2,2 if cap else 1.23,h,.055),'ceramic' if cap else 'dark')
    for sign in (-1,1):
        m.add(box(0 if cap else sign*.89,sign*.89 if cap else 0,0,1.26 if cap else .32,.32 if cap else 1.26,h+.08,.06),'silver')
    if not cap:m.mark(0,0,h+.05,'103',.4)
    m.write()
if __name__=='__main__':
    xiao();radio();e22();sma();passive('C0805');passive('R0805')
