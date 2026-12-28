#!/usr/bin/env python3
"""Regenerate the public decoder and radio charts from aggregate CSV files."""
# SPDX-License-Identifier: MIT
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

DOCS = Path(__file__).resolve().parents[1]/'docs'
ink, dim, blue, amber, teal, pale = '#102f44','#445e72','#345698','#ce4f1b','#00796d','#dae5e9'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10.5,'axes.edgecolor':pale,
                     'axes.labelcolor':ink,'text.color':ink,'xtick.color':dim,'ytick.color':dim})


def rows(file):
    with (DOCS/(file+'.csv')).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))


def frame(title,subtitle):
    fig=plt.figure(figsize=(13.25,6.1),dpi=136)
    fig.text(.036,.911,title,fontsize=20.8,weight='bold')
    fig.text(.036,.857,subtitle,color=dim,fontsize=11.2)
    for y in (.806,.154):
        fig.add_artist(Line2D([.036,.964],[y,y],transform=fig.transFigure,lw=.86,c='#bdcfd5'))
    return fig


def axes(fig,rect):
    ax=fig.add_axes(rect)
    ax.spines[['right','top','left']].set_visible(False)
    ax.tick_params(length=0,pad=6)
    ax.set_axisbelow(True)
    ax.grid(axis='y',color=pale,lw=.85)
    return ax


def replay():
    data=rows('decoder-minutes')
    fig=frame('15 more messages from the same recordings',
              'XL1278-SMT   /   45 cm indoor wire   /   Separate ten-minute captures   /   Each bar shows one minute')
    for ch,x in [('A',.036),('B',.525)]:
        r=[v for v in data if v['window']==ch+'_paired']
        base=[int(v['baseline']) for v in r]
        plus=[int(v['additional']) for v in r]
        minutes=[int(v['minute']) for v in r]
        n=sum(base)
        fig.text(x,.734,'Channel '+ch,fontsize=14,weight='bold')
        fig.text(x+.436,.734,f'{n} → {n+sum(plus)}    (+{sum(plus)})',fontsize=14,ha='right',weight='bold',color=amber)
        ax=axes(fig,[x+.026,.243,.41,.437])
        ax.set_ylim(0,12.6)
        ax.set_yticks(range(0,13,3))
        ax.set_xlim(.43,10.57)
        ax.set_xticks(minutes)
        ax.bar(minutes,base,width=.68,color=blue)
        ax.bar(minutes,plus,width=.68,bottom=base,color=amber)
        for t,b,e in zip(minutes,base,plus):
            ax.text(t,b+e+.32,str(b+e),ha='center',color=ink,weight='bold',size=10)
    for x,col,lab in [(.036,blue,'133 originally decoded'),(.266,amber,'15 additional position reports')]:
        fig.add_artist(Rectangle((x,.081),.011,.023,transform=fig.transFigure,facecolor=col))
        fig.text(x+.017,.081,lab,fontsize=10.4,weight='bold')
    fig.text(.964,.081,'14 of 15 had a nearby same-vessel reference position.',color=dim,ha='right',fontsize=10.1)
    fig.savefig(DOCS/'decoder.png')
    plt.close(fig)


def settings():
    d=rows('radio-trials')
    runs=rows('spi-trials')
    fig=frame('What changed at the radio',
              'Wired XIAO RP2040   /   XL1278-SMT   /   External AIS antenna   /   Separate tests with changing traffic')
    fig.text(.036,.727,'Gain and bandwidth on A',fontsize=13.7,weight='bold')
    fig.text(.516,.727,'AIS over the SPI connection',fontsize=13.7,weight='bold')
    fig.text(.036,.666,'Valid messages in two 45-second runs per setting',color=dim)
    fig.text(.516,.666,'Each row is a separate 20-second packet-mode run',color=dim)
    ax=fig.add_axes([.171,.252,.26,.357])
    ax.set_xlim(0,17.8)
    ax.set_ylim(-.5,2.5)
    ax.set_axis_off()
    for i,(g,w) in enumerate([('G1',10.417),('G2',10.417),('G1',12.5)]):
        a,b=[int(r['live_messages']) for r in d if r['experiment']=='gain'
             and r['gain']==g and float(r['bandwidth_khz'])==w]
        ax.text(-.5,2-i,f'{g}   /   {w:.1f} kHz',ha='right',va='center',color=ink,weight='bold',size=10.4)
        for pos,n,col in [(0,a,blue),(a,b,'#6282bd')]:
            ax.barh([2-i],[n],height=.62,left=pos,color=col)
            ax.text(pos+n/2,2-i,str(n),ha='center',va='center',color='white',weight='bold')
        ax.text(a+b+.48,2-i,str(a+b),ha='left',va='center',color=ink,weight='bold')
    fig.text(.036,.187,'G1 is maximum gain. G2 reduces it by 6 dB.',color=dim,size=10)
    ax=fig.add_axes([.627,.242,.307,.387])
    ax.set_xlim(-.60,12.85)
    ax.set_ylim(-.5,5.5)
    ax.set_axis_off()
    for i,r in enumerate(runs):
        n,m=int(r['valid']),int(r['blocks'])
        freq=float(r['bandwidth_khz'])
        ax.text(-.79,5-i,f"{r['channel']}   /   {freq:.1f} kHz",ha='right',va='center',size=9.9,weight='bold')
        for j in range(m):
            ax.add_patch(Rectangle((j-.423,4.73-i),.846,.54,color=teal if j<n else pale))
        ax.text(12.85,5-i,f'{n} / {m}',ha='left',va='center',color=ink,weight='bold',size=10)
    for x,col,lab in [(.516,teal,'16 valid'),(.642,pale,'44 rejected blocks')]:
        fig.add_artist(Rectangle((x,.181),.011,.023,transform=fig.transFigure,facecolor=col))
        fig.text(x+.017,.181,lab,fontsize=10,color=dim)
    fig.text(.036,.078,'Both tests used the SX1278. The E22-170M22S still awaits a hardware test.',fontsize=11.2,weight='bold')
    fig.savefig(DOCS/'radio-trials.png')
    plt.close(fig)


if __name__=='__main__':
    replay()
    settings()
