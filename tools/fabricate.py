#!/usr/bin/env python3
"""Build a bare-board package with KiCad 9 or verify an existing Keelbit A2 or B1 ZIP."""
# SPDX-License-Identifier: MIT
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory, NamedTemporaryFile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / 'hardware'
BOARD = HW / 'Keelbit.kicad_pcb'
ARCHIVE = HW / 'fab' / 'Keelbit-A2-JLCPCB.zip'
B1_BOARD = HW / 'B1' / 'Keelbit-B1.kicad_pcb'
B1_ARCHIVE = HW / 'B1' / 'fab' / 'Keelbit-B1-JLCPCB.zip'
LAYERS = {
    'F_Cu.gtl': 'Copper,L1,Top', 'B_Cu.gbl': 'Copper,L2,Bot',
    'F_Mask.gts': 'Soldermask,Top', 'B_Mask.gbs': 'Soldermask,Bot',
    'F_Silkscreen.gto': 'Legend,Top', 'B_Silkscreen.gbo': 'Legend,Bot',
    'Edge_Cuts.gm1': 'Profile,NP',
}
def files(b1):
    prefix = 'Keelbit-B1-' if b1 else 'Keelbit-'
    return [prefix + name for name in (*LAYERS, 'PTH.drl', 'NPTH.drl')]


def require(test, message):
    if not test:
        raise ValueError(message)


def drills(text):
    """Read the specific metric decimal format produced by this exporter."""
    require(text.startswith('M48') and 'METRIC' in text and text.rstrip().endswith('M30'),
            'Excellon header, units or trailer')
    tools = {}
    selected = None
    hits = []
    for line in text.splitlines():
        if m := re.fullmatch(r'T(\d+)C([0-9.]+)', line):
            tools[m[1]] = float(m[2])
        elif m := re.fullmatch(r'T(\d+)', line):
            selected = tools[m[1]]
        elif line.startswith('X'):
            m = re.fullmatch(r'X([0-9.]+)Y-([0-9.]+)', line)
            require(m and selected, 'Unexpected drill coordinate')
            hits.append((selected, float(m[1]), float(m[2])))
    require(len(hits) == len(set(hits)), 'Repeated drill')
    return hits


def check_outline(data):
    coords = re.findall(r'X(\d+)Y-(\d+)(?:I-?\d+J-?\d+)?D0[12]\*', data)
    points = [(int(x)/1e6, int(y)/1e6) for x, y in coords]
    # The common contour comprises four straight edges and four 2 mm arcs.
    expected = {(100,70), (100,102), (102,68), (156,68),
                (158,70), (158,102), (156,104), (102,104)}
    require(Counter(points) == Counter({p:2 for p in expected}) and data.count('G02*') == 4,
            'Board outline must be 58 x 36 mm with rounded corners')
    edges = list(zip(points[::2], points[1::2]))
    pos = edges[0][0]
    while edges:
        edge = next((e for e in edges if pos in e), None)
        require(edge and edge[0] != edge[1], 'Broken outline')
        edges.remove(edge)
        pos = edge[1] if edge[0] == pos else edge[0]
    require(pos == points[0], 'Outline not closed')


def pad_nets(top):
    result = {}
    pin = net = None
    for line in top.splitlines():
        if 'TO.P,' in line:
            ref, number, *_ = line.split('TO.P,')[1].split(',')
            pin = (ref, int(number))
        elif 'TO.N,' in line:
            net = line.split('TO.N,')[1].rstrip('*').lstrip('/')
        elif line == 'G04 #@! TD*':
            net = pin = None
        elif pin and line.endswith('D03*'):
            result[pin] = net
    return result


def check_copper(top, b1=False):
    pads = pad_nets(top)
    expected = {
        'NSS': [('U1',3), ('U2',9), ('R1',2)],
        'RESET': [('U1',4), ('U2',11)],
        'DATA': [('U1',5), ('U2',3)],
        'SCK': [('U1',9), ('U2',8)],
        'MISO': [('U1',10), ('U2',6)],
        'MOSI': [('U1',11), ('U2',7)],
        '3V3': [('U1',12), ('U2',5), ('R1',1), ('C1',1), ('C2',1)],
        'GND': [('U1',13), ('U2',1), ('U2',12), ('U2',15), ('J1',2), ('C1',2), ('C2',2)],
        'VHF': [('U2',16), ('J1',1)],
    }
    if b1:
        expected = {
            'NSS': [('U1',3), ('U2',19), ('R1',2)],
            'RESET': [('U1',4), ('U2',15)],
            'BUSY': [('U1',5), ('U2',14)],
            'DIO1': [('U1',6), ('U2',13)],
            'SCK': [('U1',9), ('U2',18)],
            'MISO': [('U1',10), ('U2',16)],
            'MOSI': [('U1',11), ('U2',17)],
            '3V3': [('U1',12), ('U2',6), ('U2',9), ('R1',1), ('C1',1), ('C2',1)],
            'GND': [('U1',13), ('J1',2), ('C1',2), ('C2',2)] +
                   [('U2',i) for i in (1,2,3,4,5,7,10,11,12,20,22)],
            'VHF': [('U2',21), ('J1',1)],
        }
        require((pads.get(('U2',8)) or '').startswith('unconnected-'), 'Leave DIO2 open')
    for net, pins in expected.items():
        require({pin for pin,v in pads.items() if v == net} == set(pins), f'Check {net} pads')
    for pin in (1, 2, 14):
        require((pads.get(('U1', pin)) or '').startswith('unconnected-'),
                'D0, D1 and 5 V must remain unconnected')
    ant, step = (143200000,144620000) if b1 else (143750000,145220000)
    for start, end, size in [(ant,step,.82), (step,153800000,1.3)]:
        aperture = re.search(fr'%ADD(\d+)C,{size:.6f}\*%', top)
        segment = fr'X{start}Y-80615000D02\*\s+X{end}Y-80615000D01\*'
        require(aperture and re.search(fr'D{aperture[1]}\*\s+(?:G04 [^\n]*\s+)?' + segment, top),
                'Unexpected RF track length, position or width')


def verify(path=None, b1=False):
    path = path or (B1_ARCHIVE if b1 else ARCHIVE)
    names = files(b1)
    with zipfile.ZipFile(path) as z:
        require(sorted(z.namelist()) == sorted(names), 'Wrong layer names or extra files')
        data = {n:z.read(f).decode('utf-8') for n,f in zip((*LAYERS, 'PTH.drl', 'NPTH.drl'), names)}
    for name, function in LAYERS.items():
        layer = data[name]
        require('TF.FileFunction,' + function + '*' in layer and '%MOMM*%' in layer and
                '%FSLAX46Y46*%' in layer and layer.rstrip().endswith('M02*'), name)
    check_outline(data['Edge_Cuts.gm1'])
    check_copper(data['F_Cu.gtl'], b1)
    require(set(drills(data['NPTH.drl'])) ==
            {(2.7,x,y) for x in (103,155) for y in (71,101)}, 'Mounting-hole mismatch')
    pth = drills(data['PTH.drl'])
    require(Counter(h[0] for h in pth) == {0.3:80 if b1 else 74, 1.4:5}, 'Plated-hole mismatch')
    require({h for h in pth if h[0] > .3} ==
            {(1.4,153.8,80.615)} | {(1.4,x,y) for x in (151.25,156.35) for y in (78.065,83.165)},
            'Check SMA connector')
    for _, x, y in pth:
        require(100 < x < 158 and 68 < y < 104, 'Drill outside board')


def pack(folder, path, b1=False):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for name in files(b1):
            z.write(folder / name, name)
    verify(path, b1)


def build(cli, b1=False):
    board = B1_BOARD if b1 else BOARD
    archive = B1_ARCHIVE if b1 else ARCHIVE

    def run(*cmd):
        subprocess.run([cli, *cmd], check=True)

    archive.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='keelbit-') as temp:
        out = Path(temp)
        for family, check, source, flags in [
                ('sch','erc', board.with_suffix('.kicad_sch'), []),
                ('pcb','drc', board, ['--schematic-parity'])]:
            report = out / (check + '.rpt')
            try:
                run(family, check, '--exit-code-violations', *flags, '-o', report, source)
            finally:
                if report.is_file():
                    print(report.read_text(encoding='utf-8'))
        run('pcb','export','gerbers','-l',
            'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts',
            '--no-x2','--subtract-soldermask','-o',str(out)+os.sep,board)
        run('pcb','export','drill','--format','excellon','--excellon-units','mm',
            '--excellon-zeros-format','decimal','--excellon-separate-th',
            '-o',str(out)+os.sep,board)
        # Promote a complete, verified archive only. Never include old job files.
        new = out / archive.name
        pack(out, new, b1)
        with NamedTemporaryFile(dir=archive.parent, suffix='.tmp', delete=False) as pending:
            pending.write(new.read_bytes())
        Path(pending.name).replace(archive)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='Run KiCad and replace the checked ZIP')
    parser.add_argument('--cli', default='kicad-cli', help='Path to KiCad 9 kicad-cli')
    parser.add_argument('--b1', action='store_true', help='E22-170M22S board (default A2)')
    args = parser.parse_args()
    if args.build:
        build(args.cli, args.b1)
    verify(b1=args.b1)
    print('Keelbit', 'B1' if args.b1 else 'A2', 'verified: 58 x 36 mm, 7 layers, right-angle SMA and 4 mounting holes')
