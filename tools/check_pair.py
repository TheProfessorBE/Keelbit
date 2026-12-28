#!/usr/bin/env python3
"""Check both optional layouts against the individual order files, without KiCad."""
# SPDX-License-Identifier: MIT
from collections import Counter
import re
from zipfile import ZipFile

from fabricate import ARCHIVE, B1_ARCHIVE, HW, LAYERS, drills, pad_nets, require

MEMBERS = (*LAYERS, 'PTH.drl', 'NPTH.drl')


def basename(hand):
    return 'Keelbit-A2-B1-' + ('HandCut' if hand else 'Tabs')


def source_zips():
    for path, prefix, rev, shift in [(ARCHIVE, 'Keelbit-', 'A2', 0),
                                     (B1_ARCHIVE, 'Keelbit-B1-', 'B1', 38)]:
        with ZipFile(path) as z:
            yield {m: z.read(prefix+m).decode() for m in MEMBERS}, rev, shift


def check_outline(data, hand):
    points = re.findall(r'X(\d+)Y-(\d+)(?:I-?\d+J-?\d+)?D0[12]\*', data)
    points = [(int(x)/1e6, int(y)/1e6) for x,y in points]
    ends = Counter(points)
    require(len(ends) == (8 if hand else 24) and set(ends.values()) == {2}, 'Broken profile')
    require(min(x for x,y in ends) == 100 and max(x for x,y in ends) == 158 and
            min(y for x,y in ends) == 68 and max(y for x,y in ends) == 142, 'Wrong extent')
    require(data.count('G02*') == (4 if hand else 12), 'Unexpected arcs')
    # One outside contour. Only the tabbed version has an enclosed centre slot.
    edges = list(zip(points[::2],points[1::2]))
    loops = 0
    while edges:
        start, pos = edges.pop()
        while pos != start:
            e = next((e for e in edges if pos in e), None)
            require(e is not None, 'Open edge')
            edges.remove(e)
            pos = e[1] if pos == e[0] else e[0]
        loops += 1
    require(loops == (1 if hand else 2), 'Unexpected internal cut')


def check_pair(hand, path=None):
    stem = basename(hand)
    path = path or HW/'panels'/(stem+'.zip')
    with ZipFile(path) as z:
        require(sorted(z.namelist()) == sorted(stem+'-'+m for m in MEMBERS), 'Layer set')
        contents = {m: z.read(stem+'-'+m).decode() for m in MEMBERS}
    for m, role in LAYERS.items():
        data = contents[m]
        require('TF.FileFunction,'+role+'*' in data and '%MOMM*%' in data and
                '%FSLAX46Y46*%' in data and data.rstrip().endswith('M02*'), m)
    check_outline(contents['Edge_Cuts.gm1'], hand)
    expected = {'PTH.drl':set(), 'NPTH.drl':set()}
    if not hand:
        expected['NPTH.drl'] = {(.6,c+i*1.1,y) for c in (114,144)
                                for i in range(-2,3) for y in (104.08,105.92)}
    pads = {}
    for original, rev, shift in source_zips():
        for m in expected:
            expected[m].update((d,x,round(y+shift,6)) for d,x,y in drills(original[m]))
        for (ref,n),net in pad_nets(original['F_Cu.gtl']).items():
            pads[(rev+'_'+ref,n)] = rev+('' if net.startswith('unconnected-') else '/')+net
    require(pad_nets(contents['F_Cu.gtl']) == pads, 'Panel pad net mismatch')
    for m, holes in expected.items():
        require(set(drills(contents[m])) == holes, 'Panel drill mismatch in '+m)
    for m in ('F_Cu.gtl','B_Cu.gbl'):
        # No copper vertices in the separation strip. Detect crossing segments too.
        prior = None
        for y, mode in re.findall(r'X\d+Y-(\d+)D0([123])\*', contents[m]):
            v = int(y)
            require(v <= 103300000 or v >= 106700000, 'Copper inside cut margin')
            if mode == '1' and prior is not None:
                require((prior < 105000000) == (v < 105000000), 'Copper crosses join')
            prior = v


if __name__ == '__main__':
    for manual in (True,False):
        check_pair(manual)
        print(basename(manual), 'verified')
