#!/usr/bin/env python3
"""Build a pair of A2 + B1 from the checked KiCad sources using KiCad 9's Python.
The upper board is A2. B1 sits 38 mm lower. Units below are millimetres.
Run the public checks from normal Python using tools/check_pair.py.
"""
# SPDX-License-Identifier: MIT
import argparse
import math
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import zipfile

import pcbnew as pcb

from check_pair import check_pair, basename, MEMBERS
from fabricate import BOARD, B1_BOARD, HW, verify

MM = pcb.FromMM


def pt(x,y):
    return pcb.VECTOR2I(MM(x+100),MM(y+68))


def legend(board, layer, text, pos, size, width):
    item=pcb.PCB_TEXT(board)
    item.SetLayer(layer)
    item.SetMirrored(layer==pcb.B_SilkS)
    item.SetText(text)
    item.SetTextSize(size)
    item.SetTextThickness(width)
    item.SetPosition(pos)
    board.Add(item)


def populate(board, source, rev, shift):
    # Maintain independent net names and references in the manufacturing board.
    # Preserve the shorter, original reference designators on the actual silk.
    offset=pcb.VECTOR2I(0,MM(shift))
    nets={}
    for i,net in source.GetNetsByNetcode().items():
        if not i:
            continue
        copy=pcb.NETINFO_ITEM(board,rev+net.GetNetname())
        board.Add(copy)
        nets[i]=copy
    for component in source.GetFootprints():
        fp=component.Duplicate()
        fp.Move(offset)
        ref=fp.Reference()
        if ref.IsVisible():
            legend(board,ref.GetLayer(),fp.GetReference(),ref.GetPosition(),
                   ref.GetTextSize(),ref.GetTextThickness())
            ref.SetVisible(False)
        fp.SetReference(rev+'_'+fp.GetReference())
        fp.SetFPIDAsString(rev+':'+fp.GetFPIDAsString().split(':')[1])
        for pad in fp.Pads():
            if pad.GetNetCode():
                pad.SetNet(nets[pad.GetNetCode()])
        board.Add(fp)
    for track in source.GetTracks():
        copy=track.Duplicate()
        copy.Move(offset)
        copy.SetNet(nets[track.GetNetCode()])
        board.Add(copy)
    for art in source.GetDrawings():
        if art.GetLayer()!=pcb.Edge_Cuts:
            copy=art.Duplicate()
            copy.Move(offset)
            board.Add(copy)
    # Set back pours by 0.7 mm at the break line, keeping the two assemblies
    # isolated. The chamfers leave glass for filing after the manual cut.
    shape=[(-1,-1),(59,-1),(59,32.6),(56.3,35.3),(1.7,35.3),(-1,32.6)]
    for original in source.Zones():
        zone=pcb.ZONE(board)
        zone.SetLayer(original.GetLayer())
        zone.SetNet(nets[original.GetNetCode()])
        zone.SetPadConnection(original.GetPadConnection())
        zone.SetLocalClearance(original.GetLocalClearance())
        zone.SetMinThickness(original.GetMinThickness())
        for x,y in shape:
            zone.AppendCorner(pt(x,y if not shift else 74-y),-1)
        board.Add(zone)


def profile(board, hand):
    def edge(p,q,middle=None, layer=pcb.Edge_Cuts, width=.05):
        piece=pcb.PCB_SHAPE(board)
        piece.SetLayer(layer)
        piece.SetWidth(MM(width))
        if middle:
            piece.SetShape(pcb.SHAPE_T_ARC)
            piece.SetArcGeometry(pt(*p),pt(*middle),pt(*q))
        else:
            piece.SetShape(pcb.SHAPE_T_SEGMENT)
            piece.SetStart(pt(*p))
            piece.SetEnd(pt(*q))
        board.Add(piece)

    def cut(p,q):
        for layer in (pcb.F_SilkS,pcb.B_SilkS):
            edge(p,q,layer=layer,width=.14)

    r=2-math.sqrt(2)
    for start in ([0] if hand else [0,38]):
        end=start+(74 if hand else 36)
        edge((0,start+2),(0,end-2))
        edge((58,start+2),(58,end-2))
        for y,sign in [(start,1),(end,-1)]:
            edge((0,y+sign*2),(2,y),(r,y+sign*r))
            edge((56,y),(58,y+sign*2),(58-r,y+sign*r))
            if y in (0,74):
                edge((2,y),(56,y))
            else:
                for left,right in ((2,10.35),(17.65,40.35),(47.65,56)):
                    edge((left,y),(right,y))
    if hand:
        for y,sign in [(36,-1),(38,1)]:
            cut((.55,y),(57.45,y))
            for x,s in [(0,1),(58,-1)]:
                cut((x+s*.55,y+sign*1.05),(x+s*1.6,y))
        # One unbroken outer contour, no internal cuts or holes in the strip.
        for x in range(1,58,3):
            cut((x,37),(x+1.6,37))
        return
    for x,s in [(10.35,1),(17.65,-1),(40.35,1),(47.65,-1)]:
        edge((x,36),(x,38),(x+s,37))
    tab=pcb.FOOTPRINT(board)
    tab.SetReference('TAB1')
    tab.SetValue('0.60 NPTH / 1.10 pitch')
    tab.SetPosition(pt(29,37))
    tab.Reference().SetVisible(False)
    tab.Value().SetVisible(False)
    tab.SetAttributes(pcb.FP_BOARD_ONLY | pcb.FP_EXCLUDE_FROM_BOM | pcb.FP_EXCLUDE_FROM_POS_FILES)
    tab.SetFPIDAsString('Tabs:Breakaways')
    for centre in (14,44):
        for y in (36.08,37.92):
            for i in range(-2,3):
                hole=pcb.PAD(tab)
                hole.SetAttribute(pcb.PAD_ATTRIB_NPTH)
                hole.SetShape(pcb.PAD_SHAPE_CIRCLE)
                hole.SetLayerSet(pcb.PAD.UnplatedHoleMask())
                hole.SetNumber('')
                hole.SetPosition(pt(centre+i*1.1,y))
                hole.SetSize(pcb.VECTOR2I(MM(.6),MM(.6)))
                hole.SetDrillSize(pcb.VECTOR2I(MM(.6),MM(.6)))
                tab.Add(hole)
    board.Add(tab)


def compose(out, hand):
    libraries={'A2':HW/'Keelbit.pretty','B1':HW/'B1'/'Keelbit.pretty'}
    if not hand:
        libraries['Tabs']=out/'Tabs.pretty'
        libraries['Tabs'].mkdir(exist_ok=True)
    table=['(fp_lib_table (version 7)']
    for lib,path in libraries.items():
        table.append(f'(lib (name "{lib}")(type "KiCad")(uri "{path.as_posix()}")(options "")(descr ""))')
    (out/'fp-lib-table').write_text('\n'.join(table+[')'])+'\n',encoding='utf-8')
    board=pcb.BOARD()
    board.SetCopperLayerCount(2)
    board.GetDesignSettings().m_CopperEdgeClearance=MM(.3)
    sources=[pcb.LoadBoard(str(source)) for source in (BOARD,B1_BOARD)]
    populate(board,sources[0],'A2',0)
    populate(board,sources[1],'B1',38)
    profile(board,hand)
    if not hand:
        tab=board.FindFootprintByReference('TAB1')
        plugin=pcb.PCB_IO_MGR.PluginFind(pcb.PCB_IO_MGR.KICAD_SEXP)
        plugin.FootprintSave(str(libraries['Tabs']),tab.Duplicate())
    path=out/(basename(hand)+'.kicad_pcb')
    pcb.SaveBoard(str(path),board)
    shutil.copyfile(BOARD.with_suffix('.kicad_pro'),path.with_suffix('.kicad_pro'))
    board=pcb.LoadBoard(str(path))
    print('Loaded',len(board.GetFootprints()),len(board.GetTracks()),len(board.Zones()),flush=True)
    pcb.ZONE_FILLER(board).Fill(board.Zones())
    pcb.SaveBoard(str(path),board)
    print('Wrote',path,flush=True)
    return path



def build(cli):
    def run(*cmd):
        subprocess.run([cli,*cmd],check=True)
    target=HW/'panels'
    target.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix='keelbit-pair-') as td:
        out=Path(td)
        for source,b1 in ((BOARD,False),(B1_BOARD,True)):
            verify(b1=b1)
            run('sch','erc','--exit-code-violations','-o',out/'erc.rpt',source.with_suffix('.kicad_sch'))
            run('pcb','drc','--schematic-parity','--exit-code-violations','-o',out/'drc.rpt',source)
        for hand in (True,False):
            path=compose(out,hand)
            report=out/'pair.rpt'
            try:
                run('pcb','drc','--exit-code-violations','--all-track-errors','-o',report,path)
            finally:
                if report.is_file():
                    print(report.read_text(encoding='utf-8'))
            run('pcb','export','gerbers','-l',
                'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts',
                '--no-x2','--subtract-soldermask','-o',out.as_posix()+'/',path)
            run('pcb','export','drill','--format','excellon','--excellon-units','mm',
                '--excellon-zeros-format','decimal','--excellon-separate-th',
                '-o',out.as_posix()+'/',path)
            name=basename(hand)
            order=out/(name+'.zip')
            with zipfile.ZipFile(order,'w',compression=zipfile.ZIP_DEFLATED) as z:
                for m in MEMBERS:
                    layer=name+'-'+m
                    z.write(out/layer,layer)
            check_pair(hand,order)
        for hand in (True,False):
            name=basename(hand)+'.zip'
            shutil.copyfile(out/name,target/name)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cli',default='kicad-cli')
    build(p.parse_args().cli)
