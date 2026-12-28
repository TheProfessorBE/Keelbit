#!/usr/bin/env python3
"""A4 1:1 check sheet from KiCad's vector PDF. Requires reportlab and pypdf."""
# SPDX-License-Identifier: MIT
import argparse
from io import BytesIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from pypdf import PdfReader, PdfWriter, Transformation
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'fit-check.pdf'
INK, MUTED, TEAL, ORANGE = '#0C2E41', '#385668', '#076C71', '#B84614'
W, H = A4
actual = (22, 59, 1)
detail = (21.9, 137, 2.55)


def draw():
    buf = BytesIO()
    page = canvas.Canvas(buf, pagesize=A4)
    page.setTitle('Keelbit A2 | Module fit check')
    page.setAuthor('Keelbit')

    def label(x,y,s,size=10,color=INK,bold=False,center=False):
        page.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
        page.setFillColor(HexColor(color))
        fn = page.drawCentredString if center else page.drawString
        fn(x*mm,H-y*mm,s)

    def line(x,y,x1,y1,color=INK,weight=.65):
        page.setStrokeColor(HexColor(color))
        page.setLineWidth(weight)
        page.line(x*mm,H-y*mm,x1*mm,H-y1*mm)

    label(17,17,'KEELBIT     /     A2     /     ASSEMBLY',9,TEAL,True)
    label(154,17,'58 x 36 mm     /     TOP',9,TEAL,True)
    label(17,30,'Check the footprints before ordering',23,INK,True)
    label(17,38,'Print on A4 at 100% (actual size). Disable scaling and page fitting. Check the ruler first.',11,MUTED)
    line(17,44,193,44,'#A9C7C4')
    label(17,52,'01    Place your parts here',12,TEAL,True)
    label(99,52,'Reference length',12,TEAL,True)
    line(100,62,150,62,INK,1)
    for i in range(11):
        line(100+5*i,62,100+5*i,62-(3 if i%2==0 else 1.5))
    label(154,63,'50 mm',10,INK,True)
    for i,t in enumerate([
        'Place the parts component side up. Check that',
        'each contact meets a pad and leaves room for',
        'a solder fillet. The USB-C port faces left.',
        'U2 has twelve contacts on its left edge and',
        'two RF contacts at the upper right. Verify the',
        'outer antenna contact before applying power.']):
        label(99,71+4.8*i,t,10,MUTED)
    label(22,102,'1:1    /    Actual size',9.5,INK,True)
    line(17,109,193,109,'#A9C7C4')
    label(17,119,'02    Match the pin labels',12,TEAL,True)
    label(17,126,'Enlarged top view. Use the smaller drawing above for physical alignment.',10,MUTED)
    x,y,s = detail

    def inside(u,v,txt,font=7.6,color=INK,bold=False):
        label(x+u*s,y+v*s+font*.115,txt,font,color,bold,True)

    inside(10.4,16.9,'XIAO ESP32C3',10,INK,True)
    inside(10.4,19.5,'U1',8,TEAL,True)
    for i,(top,bot) in enumerate(zip(['5V','GND','3V3','D10','D9','D8','D7'],
                                     ['D0','D1','D2','D3','D4','D5','D6'])):
        inside(2.78+2.54*i,12.1,top,6.6,TEAL,True)
        inside(2.78+2.54*i,23.95,bot,6.6,TEAL,True)
    pins = ['GND','DIO1','DIO2','DIO3','VCC','MISO','MOSI','SLCK','NSS','DIO0','REST','GND']
    for i,t in enumerate(pins):
        inside(30.58,12.615+1.27*i,t,7,TEAL if i not in (1,3,9) else MUTED,True)
    inside(37.8,19,'XL1278',9,INK,True)
    inside(37.8,21,'U2',8,TEAL,True)
    inside(40.9,12.615,'ANT',7.4,ORANGE,True)
    inside(40.9,13.885,'GND',7,TEAL,True)
    label(17,245,'U2    /    Radio',10.5,TEAL,True)
    label(108,245,'J1    /    VHF input',10.5,TEAL,True)
    for i,t in enumerate(['Pitch 1.27 mm. First to last centre 13.97 mm.',
                          'Rows are 16.50 mm apart. Leave unused',
                          'side contacts clear. Supply 3.3 V only.']):
        label(17,252+5*i,t,9.5,MUTED)
    for i,t in enumerate(['Right-angle SMA jack faces right.',
                          '5.10 mm square. All five holes are 1.40 mm.',
                          'For a wire antenna, use only the centre hole.']):
        label(108,252+5*i,t,9.5,MUTED)
    line(17,275,193,275,'#A9C7C4')
    label(17,282,'github.com/TheProfessorBE/Keelbit',9,TEAL,True)
    label(109,282,'Prototype A2   /   Verify against your modules',9,MUTED)
    page.showPage()
    page.save()
    return PdfReader(buf).pages[0]


def sheet(source):
    board = PdfReader(source).pages[0]
    h = float(board.mediabox.height)
    assert abs(h/mm - 210) < .02, 'Use the unscaled landscape A4 export'
    board.cropbox.lower_left = (97*mm,h-105*mm)
    board.cropbox.upper_right = (167*mm,h-67*mm)
    page = draw()
    for x,y,s in [actual, detail]:
        op = Transformation().scale(s).translate((x-s*100)*mm, H-y*mm-s*(h-68*mm))
        page.merge_transformed_page(board,op)
    result = PdfWriter()
    result.add_page(page)
    result.add_metadata({'/Title':'Keelbit A2 | Module fit check','/Author':'Keelbit'})
    result.write(OUT)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cli', default='kicad-cli')
    args = p.parse_args()
    with TemporaryDirectory() as td:
        path = Path(td)/'fit.pdf'
        subprocess.run([args.cli,'pcb','export','pdf','--mode-single','-l',
                        'F.Mask,F.Silkscreen,F.Fab,Edge.Cuts','--black-and-white',
                        '--drill-shape-opt','2','-o',path,ROOT/'hardware'/'Keelbit.kicad_pcb'],
                       check=True)
        sheet(path)
