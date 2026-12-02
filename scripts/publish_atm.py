#!/usr/bin/env python3
"""Conservative promotion of checked stop timetables (never GTFS)."""
import argparse
import datetime as dt
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',default='docs/atm_verified_partial.json')
    p.add_argument('--report',default='docs/atm_coverage_report.json')
    p.add_argument('--out',default='docs/atm_current.json')
    p.add_argument('--minimum',type=int,default=28)
    a=p.parse_args()
    source=json.loads(Path(a.input).read_text(encoding='utf-8'))
    report=json.loads(Path(a.report).read_text(encoding='utf-8'))
    stops=source.get('stops',[])
    if report.get('verified_codes')!=len(stops) or len(stops)<a.minimum:
        print('NON PUBBLICATO: copertura insufficiente o incoerente',len(stops));return 0
    ids=set()
    for s in stops:
        code=str(s['stop_code'])
        if code in ids or s.get('direction') not in ('milano','basiglio') or s.get('effective_from','')<'2026-11-30':
            raise ValueError('Codice duplicato, direzione o data errata: '+code)
        ids.add(code)
        if s.get('source_url')!=f'https://orari.atm.it/230_{code}.pdf':
            raise ValueError('Fonte inaspettata '+code)
        dt.date.fromisoformat(s['effective_from'])
        for day in ('weekday','saturday','holiday'):
            vals=s['departures'][day]
            if not vals:raise ValueError(f'Giorno senza corse {code} {day}')
            seen=set()
            for v in vals:
                h,m=map(int,v['time'].split(':'))
                if h>23 or m>59 or v['time'] in seen or not isinstance(v.get('flags'),list):
                    raise ValueError('Formato orario non valido '+code)
                if not set(v['flags'])<=set('*^'):
                    raise ValueError('Note non riconosciute '+code)
                seen.add(v['time'])
    output=Path(a.out)
    if output.exists():
        old=json.loads(output.read_text(encoding='utf-8'))
        old_ids={s['stop_code'] for s in old.get('stops',[])}
        if old_ids and not old_ids <= ids:
            print('NON PUBBLICATO: alcune fermate precedentemente verificate non sono piu disponibili',sorted(old_ids-ids));return 0
    source['status']='VERIFIED_PER_STOP_PARTIAL_NOT_GTFS'
    output.parent.mkdir(exist_ok=True,parents=True)
    output.write_text(json.dumps(source,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('PUBBLICATI',len(stops),'prospetti ATM per fermata; non sono corse GTFS')
    return 0

if __name__=='__main__':raise SystemExit(main())
