#!/usr/bin/env python3
"""Check official BUS230 sources; never turn unverified PDFs into trip data."""
import argparse, datetime as dt, hashlib, json, os, re, urllib.request, urllib.error
from pathlib import Path

SOURCES = {
    'atm_stop_18558_pdf': 'https://orari.atm.it/230_18558.pdf',
    'milan_gtfs': 'https://dati.comune.milano.it/gtfs.zip',
}
INFO_URLS = {
    'autoguidovie_lines': 'https://milanosudovest.autoguidovie.it/it/l/linee-milano-so/index',
    'autoguidovie_notices': 'https://milanosudovest.autoguidovie.it/it/l/news/index',
}

def fetch(url, max_bytes=40_000_000):
    req=urllib.request.Request(url, headers={'User-Agent':'BUS230-Source-Monitor/1.0 (GitHub Actions)','Accept':'application/pdf,application/zip,text/html,*/*'})
    with urllib.request.urlopen(req,timeout=45) as r:
        kind=r.headers.get('Content-Type','')
        data=r.read(max_bytes+1)
        if len(data)>max_bytes: raise ValueError('Response too large')
        return data,kind,r.geturl()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--json',default='docs/source_status.json')
    p.add_argument('--report',default='source_report.txt')
    p.add_argument('--existing',default='docs/bus230.json')
    a=p.parse_args()
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    status={'checked_at':now,'line':'230','sources':{},'timetable_status':'unverified','notes':['The PDF is not automatically converted to trip-by-trip departures.','7 Dec 2026: Comune di Basiglio reports Saturday service; school trips require confirmation.','8 Dec 2026: Comune di Basiglio reports holiday service.']}
    lines=['BUS230 - Official source check','Checked (UTC): '+now,'']
    for key,url in SOURCES.items():
        record={'url':url}
        try:
            data,ctype,final=fetch(url)
            if key.endswith('_pdf') and not data.startswith(b'%PDF-'): raise ValueError('Response is not a PDF')
            if key=='milan_gtfs' and not data.startswith(b'PK'): raise ValueError('Response is not a ZIP')
            record.update({'ok':True,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'content_type':ctype,'resolved_url':final})
            if key.endswith('_pdf'):
                Path('source_downloads').mkdir(exist_ok=True)
                Path('source_downloads/230_18558.pdf').write_bytes(data)
                # Extract only date metadata, not schedules.
                try:
                    import pdfplumber
                    with pdfplumber.open('source_downloads/230_18558.pdf') as pdf:
                        sample=' '.join((page.extract_text() or '') for page in pdf.pages[:2])
                    matches=re.findall(r'(?:dal|in vigore dal)\s*(\d{1,2}[/.]\d{1,2}[/.]\d{4})',sample,re.I)
                    record['effective_dates_found']=sorted(set(matches))
                except Exception as e: record['pdf_text_note']=str(e)
        except Exception as e:
            record.update({'ok':False,'error':str(e)})
        status['sources'][key]=record
        lines.append(key+': '+('OK' if record['ok'] else 'ERROR')+' '+(record.get('error','')))
        if record.get('effective_dates_found'): lines.append('Effective date(s): '+', '.join(record['effective_dates_found']))
    for key,url in INFO_URLS.items():
        status['sources'][key]={'url':url,'purpose':'manual review of service notices; not parsed into timetable'}
    try:
        old=json.loads(Path(a.existing).read_text(encoding='utf-8'))
        coverage=old.get('coverage',{})
        status['existing_gtfs_coverage']=coverage
        end=coverage.get('end','')
        if end and end < dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d'):
            status['timetable_status']='expired'
        else: status['timetable_status']='not_verified_against_new_atm_pdf'
    except Exception as e: status['existing_gtfs_note']=str(e)
    lines.extend(['','Current timetable status: '+status['timetable_status'],'No timetable JSON was overwritten. Review ATM PDF before approving any new departures.'])
    out=Path(a.json);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    Path(a.report).write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines))

if __name__=='__main__':main()
