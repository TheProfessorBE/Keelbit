#!/usr/bin/env python3
"""Build a self-contained, private, offline signal viewer from RP2040 traces."""
# SPDX-License-Identifier: MIT
import argparse
import json
from pathlib import Path
import statistics
import struct

RATE = 2400
RECORD = struct.Struct('<IBhB')
STEP = 32_000_000/524288


def metadata(path):
    sidecar = path.with_name(path.name + '.json')
    if sidecar.exists():
        m = json.loads(sidecar.read_text(encoding='utf-8'))
        if (m['format'] != 'xlraw-v1' or m['record_bytes'] != 8 or m['sample_rate'] != 76800):
            raise ValueError('Unrecognized telemetry format')
        return m
    # Compatibility with the original bench logger. Discard all NMEA payloads.
    log = path.with_suffix('.jsonl')
    if not log.exists():
        raise ValueError('Keep the .xlraw.json sidecar next to the trace')
    events = [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()]
    status = [e for e in events if e['event']=='status'][1]
    end = next(e for e in events if e['event']=='end')
    if not end['complete']:
        raise ValueError('Incomplete trace')
    times = []
    for e in events:
        if e['event']=='ais' and 'block' in e:
            fields = e['line'].split(',')
            if fields[1]==fields[2]:
                times.append(10*int(e['block']))
    return dict(seconds=end['seconds'], channel=status['ch'], frequency_hz=status['hz'],
                bandwidth=status['bw'], report_ms=times)


def bursts(rssi, baseline):
    """7-point smoothed RSSI, 7 dB above median. Join gaps up to 6 words."""
    total = sum(rssi[:6])
    start = end = None
    for i in range(3,len(rssi)-3):
        total += rssi[i+3]
        if total < (baseline-14)*7:
            if start is None:
                start = i
            end = i+1
        elif start is not None and i-end >= 6:
            if .012*RATE <= end-start <= .065*RATE:
                yield start,end
            start = end = None
        total -= rssi[i-3]
    if start is not None and .012*RATE <= end-start <= .065*RATE:
        yield start,end


def describe(raw, s, e, hits):
    first = max(0,s-8)
    last = min(len(raw)//8,e+9)
    recs = list(RECORD.iter_unpack(raw[first*8:last*8]))
    rows = recs[s-first:e-first]
    w = [v[0] for v in rows]
    error = [v[2] for v in rows[1:-1]]
    # USB prints a sentence in the 10 ms block containing the closing flag.
    # Proximity is an association, not additional CRC evidence.
    near = any(-13 < t-e*1000/RATE < 6 for t in hits)
    return dict(s=s,e=e,left=s-first,
                r=[v[1] for v in recs], f=[v[2] for v in recs],
                bits=''.join(f'{v[0]:08x}' for v in recs),
                m=round(-statistics.mean(v[1] for v in rows)/2,1),
                peak=-min(v[1] for v in rows)/2,
                pct=round(100*sum(v.bit_count() for v in w)/(32*len(w)),1),
                fe=round(statistics.mean(error)*STEP),late=sum(v[3]>0 for v in rows),
                near=near)


def dataset(path):
    m = metadata(path)
    raw = path.read_bytes()
    seconds = float(m['seconds'])
    if len(raw) != round(seconds*RATE)*8 or not 1<=seconds<=3600:
        raise ValueError('Check trace length and recording metadata')
    channel = m['channel']
    freq = int(m['frequency_hz'])
    offset = freq - {'A':161975000, 'B':162025000}[channel]
    filt = {5:5.2,6:6.25,8:7.8125,10:10.4,12:12.5,16:15.6,21:20.8}[int(m['bandwidth'])]
    hits = [int(x) for x in m['report_ms'] if 0<=int(x)<=seconds*1000]
    rssi = raw[4::8]
    baseline = statistics.median_low(rssi)
    step = (len(rssi)+1799)//1800
    peaks = [min(rssi[i:i+step]) for i in range(0,len(rssi),step)]
    windows = [describe(raw,s,e,hits) for s,e in bursts(rssi,baseline)]
    if not windows:
        # Keep a sample window available even when no RF peak qualifies.
        peak = rssi.index(min(rssi))
        s = min(max(0,peak-30),len(rssi)-60)
        windows = [describe(raw,s,s+60,hits)]
        windows[0]['fallback'] = True
    best = max(range(len(windows)),key=lambda i:(windows[i]['near'],windows[i]['m']))
    return dict(channel=channel,offset=offset,bw=filt,seconds=seconds,peaks=peaks,
                step=step,floor=-baseline/2,hits=hits,windows=windows,best=best)


def render(paths, output, labels=None):
    if output.exists():
        raise FileExistsError('Choose a new file to preserve prior results')
    if not output.name.endswith('.capture.html'):
        raise ValueError('Use a .capture.html filename to keep traces out of git')
    if labels is not None and (len(labels)!=len(paths) or
            any(not label.strip() or len(label)>36 for label in labels)):
        raise ValueError('Provide one short label (1–36 characters) per trace')
    runs = [dataset(path) for path in paths]
    if labels:
        for run,label in zip(runs,labels):
            run['label'] = label.strip()
    viewer = Path(__file__).with_name('scope.html').read_text(encoding='utf-8')
    data = json.dumps(runs,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    if viewer.count('/*RECORDINGS*/[]') != 1:
        raise ValueError('Expected the original scope.html template')
    with output.open('x',encoding='utf-8') as f:
        f.write(viewer.replace('/*RECORDINGS*/[]',data))
    print(output, 'contains raw bursts. Keep this file private.')
    for run in runs:
        best = run['windows'][run['best']]
        print(f"{run['channel']} {run['offset']:+} Hz | {len(run['hits'])} messages | "
              f"selected {best['s']/RATE:.3f} s, {best['fe']:+d} Hz, {best['pct']:.1f}% high")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('traces',type=Path,nargs='+')
    parser.add_argument('-o','--output',type=Path,required=True)
    parser.add_argument('--label',action='append',help='Optional short name, once per trace in input order')
    args = parser.parse_args()
    render(args.traces,args.output,args.label)
