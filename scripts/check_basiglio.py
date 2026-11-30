#!/usr/bin/env python3
"""Watch Basiglio's official bus timetable notice; report changes, never infer trips."""
import datetime as dt
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import urllib.request

URL = 'https://www.comune.basiglio.mi.it/area_letturaNotizia/637588/pagsistema.html'
OUT = Path('docs/basiglio_updates.json')

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.links=[]; self.skip=0; self.current_href=None
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ('script','style','nav','footer'): self.skip+=1
        if tag=='a': self.current_href=a.get('href')
    def handle_endtag(self,tag):
        if tag in ('script','style','nav','footer'): self.skip=max(0,self.skip-1)
        if tag=='a': self.current_href=None
    def handle_data(self,data):
        if self.skip: return
        value=' '.join(html.unescape(data).split())
        if value:
            self.parts.append(value)
            if self.current_href: self.links.append((value,self.current_href))

def check():
    old=json.loads(OUT.read_text('utf-8')) if OUT.exists() else {}
    req=urllib.request.Request(URL,headers={'User-Agent':'BUS230-Community-Timetable-Monitor/1.0'})
    try:
        with urllib.request.urlopen(req,timeout=25) as response:
            raw=response.read(3_000_001)
            if len(raw)>3_000_000: raise ValueError('Pagina troppo grande')
            charset=response.headers.get_content_charset() or 'utf-8'
        parser=PageParser(); parser.feed(raw.decode(charset,errors='replace'))
        # Only the meaningful bus notice and timetable links; avoid counters and navigation.
        text=' '.join(parser.parts)
        excerpts=re.findall(r'.{0,90}(?:230|orari|autobus|ATM|trasporti).{0,150}',text,re.I)
        from urllib.parse import urljoin, urlparse
        links=sorted(set(urljoin(URL,href) for label,href in parser.links
                         if re.search(r'230|orari|atm|trasport|\.pdf',label+' '+href,re.I)
                         and urlparse(urljoin(URL,href)).scheme in ('https','http')))
        relevant='\n'.join(excerpts[:100]+links)
        if not relevant: raise ValueError('Nessuna informazione rilevante trovata: controllare struttura pagina')
        digest=hashlib.sha256(relevant.encode()).hexdigest()
        changed=bool(old.get('fingerprint') and old['fingerprint']!=digest)
        history=old.get('changes',[])
        if changed: history=([{'at':dt.datetime.now(dt.timezone.utc).isoformat(),'fingerprint':digest}]+history)[:15]
        result={'source':URL,'checked_at':dt.datetime.now(dt.timezone.utc).isoformat(),
                'status':'changed' if changed else 'ok','changed':changed,
                'fingerprint':digest,'links':links,'changes':history,
                'note':'Monitor di avvisi; NON aggiorna automaticamente gli orari GTFS. Verificare le comunicazioni del Comune.'}
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf-8')
        print('Basiglio:',result['status'],'link:',len(links))
    except Exception as exc:
        result={**old,'source':URL,'checked_at':dt.datetime.now(dt.timezone.utc).isoformat(),
                'status':'error','error':str(exc),'note':'Controllo non riuscito; nessuna conferma di aggiornamento.'}
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf-8')
        print('Basiglio: errore:',exc)
        raise

if __name__=='__main__': check()
