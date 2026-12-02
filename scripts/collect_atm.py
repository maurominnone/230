#!/usr/bin/env python3
"""Collect verifiable ATM 230 stop PDFs without touching docs/bus230.json.

Each source is accepted only if it states line 230, a matching stop code,
compatible direction, effective date >= --min-date, and nonempty timetable.
Results are *per-stop departures*, not GTFS trips. Never infer a trip linkage.
Requires: pdfplumber, poppler-utils (pdftotext).
"""
import argparse
import concurrent.futures
import datetime as dt
import io
import json
import pathlib
import re
import subprocess
import tempfile
import urllib.error
import urllib.request

DAYS = ('weekday', 'saturday', 'holiday')
URL_FMT = 'https://orari.atm.it/230_{code}.pdf'


def extract_pdf(raw, code, min_date):
    import pdfplumber
    # Some ATM stops produce multi-page PDFs. Accept them only when exactly
    # one page visibly contains the requested stop code AND timetable header.
    # Never merge two independent timetables (e.g. distinct directions).
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        page_texts=[p.extract_text() or '' for p in pdf.pages]
        if len(page_texts)>5:raise ValueError(f'PDF troppo lungo: {len(page_texts)} pagine')
        matches=[i for i,t in enumerate(page_texts)
                 if re.search(r'(?m)^\s*'+re.escape(code)+r'\s*$', t)
                 and re.search(r'Orario\s+in\s+vigore',t,re.I)
                 and re.search(r'(?m)^\s*230\s*$',t)]
        if len(matches)!=1:
            raise ValueError(f'prospetto ambiguo su {len(page_texts)} pagine: {len(matches)} pagine corrispondenti')
        selected_page=matches[0]
        text=page_texts[selected_page]
        other_tables=[i for i,t in enumerate(page_texts) if i!=selected_page
                      and re.search(r'Orario\s+in\s+vigore',t,re.I)
                      and re.search(r'(?m)^\s*230\s*$',t)]
        if other_tables:
            raise ValueError(f'prospetto multipagina con altre tabelle ATM: {other_tables}')
    if not re.search(r'(?m)^\s*230\s*$', text):
        raise ValueError('linea 230 non confermata')
    date = re.search(r'Orario\s+in\s+vigore\s+(?:dal|il)\s+(\d{2}/\d{2}/\d{4})',text,re.I)
    if not date: raise ValueError('data di entrata in vigore assente')
    effective = dt.datetime.strptime(date.group(1),'%d/%m/%Y').date()
    if effective < dt.date.fromisoformat(min_date):
        raise ValueError(f'prospetto precedente alla soglia: {effective}')
    name = re.search(r'Fermata\s+([^\n]+)',text,re.I)
    if not name: raise ValueError('nome fermata assente')
    found_codes = re.findall(r'(?m)^\s*(\d{4,6})\s*$',text)
    if code not in found_codes: raise ValueError(f'codice fermata {code} assente, codici trovati: {found_codes}')
    heading = text.upper()
    if re.search(r'BASIGLIO\s*-\s*P\.?ZA ABBIATEGRASSO',heading): direction='milano'
    elif re.search(r'P\.?ZA ABBIATEGRASSO\s*M2\s*-\s*BASIGLIO',heading): direction='basiglio'
    else: raise ValueError('direzione non riconosciuta')
    # Use positional text because each hour is repeated in three side-by-side columns.
    with tempfile.NamedTemporaryFile(suffix='.pdf') as tmp:
        tmp.write(raw);tmp.flush()
        layout = subprocess.check_output(['pdftotext','-f',str(selected_page+1),'-l',str(selected_page+1),'-layout',tmp.name,'-'],text=True,timeout=15)
    output={d:[] for d in DAYS}
    for line in layout.splitlines():
        if line.strip().startswith('Note:'): break
        cells=[c.strip() for c in re.split(r'\s{3,}', line.strip()) if c.strip()]
        if len(cells)!=3 or not all(re.match(r'^\d{1,2}(?:\s|$)',c) for c in cells): continue
        for day, cell in zip(DAYS,cells):
            tokens=cell.split(); hour=int(tokens[0])
            if hour>23:continue
            for tok in tokens[1:]:
                mat=re.fullmatch(r'(\d\d)([\*\^]*)',tok)
                if mat and int(mat.group(1))<60:
                    output[day].append({'time':f'{hour:02d}:{mat.group(1)}','flags':list(mat.group(2))})
    if not any(output.values()):raise ValueError('nessuna partenza estratta')
    for day in DAYS:
        times=[e['time'] for e in output[day]]
        if len(times)!=len(set(times)):
            raise ValueError(f'duplicazione anomala nella colonna {day}')
        output[day].sort(key=lambda e:e['time'])
    notes=[s.strip() for s in text.splitlines() if 'corsa soppressa' in s or 'Devia per' in s]
    return {'stop_code':code,'stop_name':name.group(1).strip(),'direction':direction,
            'effective_from':effective.isoformat(),'source_url':URL_FMT.format(code=code),
            'departures':output,'notes':notes}


def fetch(code, local_dir, no_network, min_date, timeout):
    url=URL_FMT.format(code=code)
    local=pathlib.Path(local_dir)/f'230_{code}.pdf' if local_dir else None
    try:
        if local is not None and local.is_file(): raw=local.read_bytes()
        elif no_network: return code,None,'non disponibile tra i PDF locali'
        else:
            req=urllib.request.Request(url,headers={'User-Agent':'BUS230-SourceVerifier/1.0'})
            with urllib.request.urlopen(req,timeout=timeout) as response:
                if response.status!=200:raise ValueError(f'HTTP {response.status}')
                if response.headers.get('Content-Length') and int(response.headers['Content-Length'])>2_000_000:
                    raise ValueError('documento oltre dimensione massima')
                raw=response.read(2_000_001)
            if len(raw)>2_000_000: raise ValueError('documento oltre dimensione massima')
        if not raw.startswith(b'%PDF'):raise ValueError('risposta non PDF')
        return code,extract_pdf(raw,code,min_date),None
    except (Exception) as exc:
        return code,None,str(exc)[:220]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--catalog',default='data/stop_catalog.json')
    ap.add_argument('--out',default='docs/atm_verified_partial.json')
    ap.add_argument('--report',default='docs/atm_coverage_report.json')
    ap.add_argument('--pdf-dir',default='')
    ap.add_argument('--min-date',default='2026-11-30')
    ap.add_argument('--timeout',type=int,default=12)
    ap.add_argument('--no-network',action='store_true')
    ap.add_argument('--only',default='',help='comma-separated stop codes for offline testing')
    args=ap.parse_args()
    catalog=json.loads(pathlib.Path(args.catalog).read_text(encoding='utf-8'))
    codes=sorted({str(s['id']) for s in catalog['stops']})
    if args.only:
        wanted={x.strip() for x in args.only.split(',') if x.strip()};codes=[x for x in codes if x in wanted]
    findings={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        jobs={pool.submit(fetch,code,args.pdf_dir,args.no_network,args.min_date,args.timeout):code for code in codes}
        for f in concurrent.futures.as_completed(jobs):
            code,doc,error=f.result();findings[code]=(doc,error)
            print(code,'VALIDO' if doc else 'NON VERIFICATO',error or (doc['effective_from']+' '+doc['direction']),flush=True)
    verified=[findings[c][0] for c in codes if findings[c][0]]
    missing=[{'stop_code':c,'stop_name':next(s['name'] for s in catalog['stops'] if str(s['id'])==c),
              'reason':findings[c][1]} for c in codes if not findings[c][0]]
    # Without a verified PDF, a stop MUST NOT appear as current.
    partial={'schema':'atm-230-stop-verified-v1','line':'230','status':'PARTIAL_NOT_GTFS_NOT_FOR_DIRECT_SCRIPTABLE_IMPORT',
             'effective_date_minimum':args.min_date,'stops':verified}
    report={'line':'230','minimum_effective_date':args.min_date,'checked_codes':len(codes),
            'verified_codes':len(verified),'unverified_codes':len(missing),
            'verified_by_direction':{d:sum(x['direction']==d for x in verified) for d in ('milano','basiglio')},
            'unverified':missing,'operational_json_overwritten':False,
            'note':'Gli orari sono per singola fermata. Non identificano le corse GTFS. Non pubblicare come docs/bus230.json.'}
    for name,obj in [(args.out,partial),(args.report,report)]:
        path=pathlib.Path(name);path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('VERIFICATI',len(verified),'/',len(codes),'direzioni',report['verified_by_direction'])
    return 0

if __name__=='__main__':raise SystemExit(main())
