import json
from pathlib import Path
from collect_atm import extract_pdf

ROOT=Path(__file__).resolve().parents[1]
raw=(ROOT/'data/230_18558.pdf').read_bytes()
entry=extract_pdf(raw,'18558','2026-11-30')
assert entry['direction']=='milano'
assert entry['effective_from']=='2026-11-30'
assert {k:len(v) for k,v in entry['departures'].items()}=={'weekday':50,'saturday':28,'holiday':10}
assert entry['departures']['weekday'][0]['time']=='06:23'
assert any('*' in e['flags'] for e in entry['departures']['weekday'])
assert any('^' in e['flags'] for e in entry['departures']['weekday'])
for wrong, date in [('16293','2026-11-30'),('18558','2026-12-01')]:
    try:
        extract_pdf(raw,wrong,date)
    except ValueError:
        pass
    else:
        raise AssertionError('Expected validation failure for '+wrong+'/'+date)
print('OK: estrazione, conteggi, note, controlli codice e data')
