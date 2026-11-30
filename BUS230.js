// BUS 230 - Scriptable iPhone. Scheduled departures, not live tracking.
// SETUP: paste your GitHub Pages JSON URL below.
const DATA_URL = 'https://YOUR-USERNAME.github.io/YOUR-REPO/bus230.json';
const fm=FileManager.local();
const base=fm.joinPath(fm.documentsDirectory(),'BUS230-data');
if(!fm.fileExists(base)) fm.createDirectory(base,true);
const cachePath=fm.joinPath(base,'timetable.json');
const prefsPath=fm.joinPath(base,'preferences.json');
function read(path,fallback){try{return fm.fileExists(path)?JSON.parse(fm.readString(path)):fallback}catch(e){return fallback}}
function write(path,data){fm.writeString(path,JSON.stringify(data))}
const prefs=read(prefsPath,{direction:'',stop:''});
let data=read(cachePath,null), error='';
let basiglio=read(fm.joinPath(base,'basiglio_updates.json'),null);
async function checkBasiglio(){
  if(DATA_URL.includes('YOUR-USERNAME'))return;
  try{const u=DATA_URL.replace(/bus230\.json(?:\?.*)?$/,'basiglio_updates.json');
    const r=new Request(u);r.timeoutInterval=6;const status=await r.loadJSON();
    if(status&&status.source){basiglio=status;write(fm.joinPath(base,'basiglio_updates.json'),status)}
  }catch(e){console.log('Avvisi Basiglio non disponibili: '+e)}
}
function valid(d){return d&&d.schema===1&&d.line==='230'&&Array.isArray(d.trips)&&Array.isArray(d.stops)&&d.coverage&&d.calendar&&d.exceptions}
async function refresh(force){
  if(DATA_URL.includes('YOUR-USERNAME')){error='Configura DATA_URL con il tuo indirizzo GitHub Pages.';return}
  if(!force&&data&&Date.now()-(prefs.lastFetch||0)<6*3600000)return;
  try{
    const r=new Request(DATA_URL+'?t='+Math.floor(Date.now()/3600000));r.timeoutInterval=12;
    const incoming=await r.loadJSON();
    if(!valid(incoming))throw new Error('Formato JSON non valido');
    data=incoming;write(cachePath,data);prefs.lastFetch=Date.now();write(prefsPath,prefs);error='';
  }catch(e){error='Aggiornamento non riuscito: '+String(e)}
}
function pad(n){return String(n).padStart(2,'0')}
function localDate(date){return date.getFullYear()+pad(date.getMonth()+1)+pad(date.getDate())}
function active(service,date){
  const ds=localDate(date),ex=data.exceptions[ds]||{};
  if(ex[service]===1)return true;if(ex[service]===2)return false;
  const c=data.calendar[service];return !!(c&&ds>=c.start&&ds<=c.end&&c.weekdays[(date.getDay()+6)%7]===1)
}
function clockMinutes(time){const a=time.split(':').map(Number);return a[0]*60+a[1]+(a[2]||0)/60}
function groups(){
  const m=new Map();
  for(const t of data.trips){const key=String(t.direction||'0');if(!m.has(key))m.set(key,[]);m.get(key).push(t)}
  return [...m.entries()].map(([id,trips])=>({id,trips,label:trips.find(x=>x.headsign)?.headsign||('Direzione '+id)}))
}
function availableStops(g){
  const ids=new Set(g.trips.flatMap(t=>t.calls.map(c=>c[0])));
  return data.stops.filter(s=>ids.has(s.id)).sort((a,b)=>a.name.localeCompare(b.name,'it'))
}
function departures(g,stop){
  const now=new Date(),today=new Date(now.getFullYear(),now.getMonth(),now.getDate());
  const current=now.getHours()*60+now.getMinutes()+now.getSeconds()/60;
  let out=[];
  for(let day=0;day<=1;day++){
    const date=new Date(today);date.setDate(date.getDate()+day);
    for(const t of g.trips){if(!active(t.service,date))continue;
      for(const call of t.calls){if(call[0]!==stop)continue;
        const mins=clockMinutes(call[1])+day*1440;
        if(mins>=current)out.push({mins,headsign:t.headsign});break;
      }
    }
  }
  out.sort((a,b)=>a.mins-b.mins);return out.slice(0,8).map(x=>({time:pad(Math.floor(x.mins/60)%24)+':'+pad(Math.floor(x.mins%60)),wait:Math.max(0,Math.ceil(x.mins-current)),headsign:x.headsign}))
}
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
async function showMessage(msg){const a=new Alert();a.title='BUS 230';a.message=msg;a.addAction('OK');await a.present()}
await refresh(false);
await checkBasiglio();
if(!valid(data)){
  await showMessage('Nessun archivio orari disponibile. '+error+'\n\nConfigura DATA_URL e verifica che GitHub Actions abbia generato docs/bus230.json.');
  Script.complete();return;
}
const now=new Date(),today=localDate(now);
const covered=today>=data.coverage.start&&today<=data.coverage.end;
const gs=groups();
if(!gs.length){await showMessage('Nessuna direzione nel GTFS.');Script.complete();return}
if(!gs.some(g=>g.id===prefs.direction))prefs.direction=gs[0].id;
function chosen(){return gs.find(g=>g.id===prefs.direction)||gs[0]}
if(!availableStops(chosen()).some(s=>s.id===prefs.stop))prefs.stop=availableStops(chosen())[0]?.id||'';
write(prefsPath,prefs);
async function chooseDirection(){const a=new Alert();a.title='Scegli direzione';gs.forEach(g=>a.addAction(g.label+' ('+g.id+')'));a.addCancelAction('Annulla');const idx=await a.presentSheet();if(idx>=0&&idx<gs.length){prefs.direction=gs[idx].id;prefs.stop=availableStops(chosen())[0]?.id||'';write(prefsPath,prefs)}}
async function chooseStop(){const stops=availableStops(chosen());const a=new Alert();a.title='Scegli fermata';stops.forEach(s=>a.addAction(s.name));a.addCancelAction('Annulla');const idx=await a.presentSheet();if(idx>=0&&idx<stops.length){prefs.stop=stops[idx].id;write(prefsPath,prefs)}}
function html(){
  const g=chosen(),stop=availableStops(g).find(s=>s.id===prefs.stop),dep=covered?departures(g,prefs.stop):[];
  const label=covered?'Orari programmati · non in tempo reale':'Archivio scaduto / data fuori copertura';
  const notice=error?'<p class="warning">'+esc(error)+'</p>':'';
  const basiglioNotice=basiglio?(basiglio.status==='changed'?'Il Comune di Basiglio ha modificato la comunicazione sugli orari: verifica prima di viaggiare.':basiglio.status==='error'?'Controllo Comune di Basiglio non riuscito.':'Ultimo controllo Comune di Basiglio: '+(basiglio.checked_at||'n.d.')):'Controllo Comune di Basiglio non ancora disponibile.';
  const rows=dep.length?dep.map((x,i)=>'<div class="departure"><b>'+esc(x.time)+'</b><span>tra '+x.wait+' min</span></div>').join(''):'<p class="muted">Nessuna partenza verificabile per questa data e fermata.</p>';
  return `<!doctype html><html lang="it"><head><meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1"><style>
  :root{font-family:-apple-system,system-ui;background:#101d31;color:#f6fbff}*{box-sizing:border-box}body{margin:0;padding:24px 18px 50px}h1{font-size:30px;margin:6px 0}small,.muted{color:#9db1c9}.eyebrow{font-size:12px;letter-spacing:1px;color:#a8bed6;text-transform:uppercase}.card{background:#f4f8fc;color:#10243e;border-radius:22px;padding:20px;margin-top:16px}.actions{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:20px}button{font:600 15px -apple-system,system-ui;background:#284767;color:white;border:1px solid #456581;border-radius:14px;padding:16px 9px}button.primary{background:#1575c8;border:0}.big{font-size:52px;font-weight:800;letter-spacing:-2px;margin:6px 0}.departure{display:flex;justify-content:space-between;border-top:1px solid #d5e0ea;padding:15px 0;font-size:19px}.departure span{color:#3f5b75}.warning{background:#fff0d4;color:#684600;padding:12px;border-radius:12px;font-size:13px}.status{font-size:12px;color:#53708b}.direction{font-size:20px;font-weight:700;margin:5px 0}.stop{font-size:17px;margin-top:8px}.pill{display:inline-block;background:#d9ecfb;border-radius:10px;padding:7px 10px;color:#125a93;font-size:12px;font-weight:600}</style></head><body>
  <div class="eyebrow">ATM · Milano ↔ Basiglio</div><h1>🚌 BUS 230</h1><p class="muted">Per cambiare direzione o fermata, riapri lo script e scegli dal menu iniziale.</p>
  <div class="card"><div class="eyebrow">Direzione</div><div class="direction">${esc(g.label)}</div><div class="eyebrow" style="margin-top:16px">Fermata</div><div class="stop">${esc(stop?.name||'Nessuna fermata')}</div></div>
  <div class="card"><div class="pill">${esc(label)}</div><div class="eyebrow" style="margin-top:16px">Prossimo autobus</div><div class="big">${dep[0]?esc(dep[0].time):'--:--'}</div><div class="muted">${dep[0]?'tra '+dep[0].wait+' minuti':'Non disponibile'}</div><h3>Prossime partenze</h3>${rows}</div>
  <div class="card"><b>Fonte dati</b><p class="status">Comune di Milano / AMAT · CC BY 4.0<br>Copertura: ${esc(data.coverage.start)} – ${esc(data.coverage.end)}<br>Archivio generato: ${esc(data.generated_at||'n.d.')}</p>${notice}<p class="warning">${esc(basiglioNotice)}<br><a href="https://www.comune.basiglio.mi.it/area_letturaNotizia/637588/pagsistema.html">Consulta il Comune di Basiglio</a></p><p class="status">Per aggiornare, riapri lo script e seleziona Aggiorna dati.</p></div>
  </body></html>`;
}
if(config.runsInWidget){
  const w=new ListWidget();w.backgroundColor=new Color('#101d31');w.addText('BUS 230 · '+chosen().label).textColor=Color.white();
  const d=covered?departures(chosen(),prefs.stop):[];const t=w.addText(d[0]?d[0].time+' · '+d[0].wait+' min':'Orari non disponibili');t.font=Font.boldSystemFont(22);t.textColor=Color.white();
  w.addText(availableStops(chosen()).find(s=>s.id===prefs.stop)?.name||'').textColor=new Color('#b5c8dd');Script.setWidget(w);Script.complete();
}else{
  const menu=new Alert();menu.title='BUS 230';menu.message='Seleziona cosa vuoi fare, poi apri gli orari.';
  menu.addAction('Mostra orari');menu.addAction('Cambia direzione');menu.addAction('Cambia fermata');menu.addAction('Aggiorna dati');
  const choice=await menu.presentSheet();
  if(choice===1)await chooseDirection();
  if(choice===2)await chooseStop();
  if(choice===3)await refresh(true);
  const web=new WebView();await web.loadHTML(html());await web.present(false);Script.complete();
}
