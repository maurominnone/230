#!/usr/bin/env python3
"""Convert official Milan GTFS into a compact, date-aware route 230 JSON."""
import argparse, csv, datetime as dt, io, json, os, sys, urllib.request, zipfile
from collections import defaultdict
URL='https://dati.comune.milano.it/gtfs.zip'

def rows(z, filename):
    with z.open(filename) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding='utf-8-sig', newline=''))

def convert(src, out):
    with zipfile.ZipFile(src) as z:
        routes=[r for r in rows(z,'routes.txt') if r.get('route_short_name','').strip().lstrip('0')=='230']
        if not routes: raise ValueError('Linea 230 non presente nel GTFS')
        routeids={r['route_id'] for r in routes}
        trips={t['trip_id']:t for t in rows(z,'trips.txt') if t['route_id'] in routeids}
        if not trips: raise ValueError('Nessuna corsa della linea 230')
        tripstops=defaultdict(list)
        for s in rows(z,'stop_times.txt'):
            if s['trip_id'] in trips:
                tripstops[s['trip_id']].append((int(s['stop_sequence']),s['stop_id'],s.get('departure_time') or s.get('arrival_time')))
        used={stop for seq in tripstops.values() for _,stop,_ in seq}
        stops={s['stop_id']:{'id':s['stop_id'],'name':s['stop_name'], 'lat':float(s['stop_lat']) if s.get('stop_lat') else None, 'lon':float(s['stop_lon']) if s.get('stop_lon') else None} for s in rows(z,'stops.txt') if s['stop_id'] in used}
        cal={c['service_id']:c for c in rows(z,'calendar.txt')} if 'calendar.txt' in z.namelist() else {}
        exceptions=defaultdict(dict)
        if 'calendar_dates.txt' in z.namelist():
            for e in rows(z,'calendar_dates.txt'):
                if e['service_id'] in {t['service_id'] for t in trips.values()}:
                    exceptions[e['date']][e['service_id']]=int(e['exception_type'])
        serviceids={t['service_id'] for t in trips.values()}
        calendars={sid:{'start':c['start_date'],'end':c['end_date'],'weekdays':[int(c[d]) for d in ['monday','tuesday','wednesday','thursday','friday','saturday','sunday']]} for sid,c in cal.items() if sid in serviceids}
        # Preserve trips and sequences; route direction comes from GTFS direction_id/headsign, not invented terminal labels.
        outputtrips=[]
        for tid,t in trips.items():
            seq=sorted(tripstops[tid])
            if not seq: continue
            outputtrips.append({'id':tid,'service':t['service_id'],'direction':t.get('direction_id','0'),'headsign':t.get('trip_headsign',''),'calls':[[stop,time] for _,stop,time in seq if time]})
        if not outputtrips: raise ValueError('Nessun orario per la 230')
        # GTFS shapes.txt: geometria opzionale, solo shapes associati alla linea.
        shapes={}
        if 'shapes.txt' in z.namelist():
            shapeids={t.get('shape_id') for t in trips.values() if t.get('shape_id')}
            points=defaultdict(list)
            for point in rows(z,'shapes.txt'):
                sid=point.get('shape_id')
                if sid in shapeids:
                    points[sid].append((int(point['shape_pt_sequence']),float(point['shape_pt_lat']),float(point['shape_pt_lon'])))
            # Un tracciato rappresentativo per ciascun capolinea, evitando duplicati.
            for trip in outputtrips:
                original=trips[trip['id']]
                sid=original.get('shape_id')
                dest=trip['headsign'].strip().lower()
                if sid and sid in points and dest not in shapes:
                    ordered=sorted(points[sid]); shapes[dest]=[[lat,lon] for _,lat,lon in ordered]

        dates=[]
        dates += [x for c in calendars.values() for x in (c['start'],c['end'])]
        dates += list(exceptions.keys())
        if not dates: raise ValueError('GTFS senza copertura calendario verificabile')
        doc={'schema':1,'line':'230','source':URL,'generated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'coverage':{'start':min(dates),'end':max(dates)},'stops':list(stops.values()),'trips':outputtrips,'calendar':calendars,'exceptions':exceptions,'shapes':shapes}
        os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True)
        with open(out+'.tmp','w',encoding='utf-8') as f: json.dump(doc,f,ensure_ascii=False,separators=(',',':'))
        os.replace(out+'.tmp',out)
        print(f"230: {len(outputtrips)} trips, {len(stops)} stops; coverage {doc['coverage']}")

def main():
    p=argparse.ArgumentParser();p.add_argument('--zip',default='');p.add_argument('--out',default='docs/bus230.json');a=p.parse_args()
    if a.zip: convert(a.zip,a.out);return
    req=urllib.request.Request(URL,headers={'User-Agent':'BUS230-OpenData/1.0'})
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path=os.path.join(d,'gtfs.zip')
        with urllib.request.urlopen(req,timeout=100) as response,open(path,'wb') as f:
            import shutil;shutil.copyfileobj(response,f)
        convert(path,a.out)
if __name__=='__main__':
    try: main()
    except Exception as exc: print(f'ERRORE: {exc}',file=sys.stderr);sys.exit(1)
