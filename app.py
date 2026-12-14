import datetime as dt
from zoneinfo import ZoneInfo
import requests, streamlit as st, plotly.express as px
import pandas as pd
st.set_page_config(page_title='Pendler Monitor 1.3',layout='centered')
TZ=ZoneInfo('Europe/Vienna')
def local_now(): return dt.datetime.now(TZ).replace(tzinfo=None)
URL='https://vao.demo.hafas.de/gate'
def api(method,req):
    r=requests.post(URL,json={'svcReqL':[{'req':req,'meth':method,'id':'1|1|'}],'client':{'id':'VAO','v':'1','type':'AND','name':'nextgen'},'ver':'1.73','lang':'de','auth':{'aid':'nextgen','type':'AID'}},timeout=25)
    r.raise_for_status(); data=r.json(); s=data['svcResL'][0]
    if s.get('err','OK')!='OK': raise RuntimeError(str(s.get('errTxt',s['err'])))
    return s['res']
@st.cache_data(ttl=86400)
def stop(name,words):
    locs=api('LocMatch',{'input':{'loc':{'name':name},'field':'S'}})['match']['locL']
    for l in locs:
        if l.get('type')=='S' and all(w in l['name'].lower() for w in words): return {'extId':l['extId'],'type':'S'}
    raise ValueError('Haltestelle nicht eindeutig gefunden: '+name)
def stamp(day,s,key):
    v=s.get(key+'TimeR') or s.get(key+'TimeS')
    if not v: raise ValueError('Zeit fehlt')
    return dt.datetime.combine(day,dt.time())+dt.timedelta(days=int(v[:-6] or 0),hours=int(v[-6:-4]),minutes=int(v[-4:-2]),seconds=int(v[-2:]))
@st.cache_data(ttl=300, show_spinner=False)
def load(day, origin="Wien Schwedenplatz", target="Riedenthal Hausgartenweg", hour=15, endhour=19):
    a=stop(origin,[w for w in origin.lower().split() if w != "bahnhof"]); b=stop(target,[w for w in target.lower().split() if w != "bahnhof"])
    start=dt.datetime.combine(day,dt.time(hour)); start=max(start,local_now().replace(second=0,microsecond=0)) if day==local_now().date() else start; end=dt.datetime.combine(day,dt.time(endhour)); cursor=start; found={}; warnings=[]
    for _ in range(32):
        if cursor>end: break
        try: r=api('TripSearch',{'depLocL':[a],'arrLocL':[b],'outDate':day.strftime('%Y%m%d'),'outTime':cursor.strftime('%H%M%S'),'outFrwd':True,'numF':6,'maxChg':5,'jnyFltrL':[],'getPasslist':True})
        except Exception as e:
            if not found: raise
            warnings.append(str(e)); break
        loc=r['common']['locL']; prod=r['common']['prodL']; latest=cursor; con=r.get('outConL',[])
        if not con: break
        for c in con:
            cd=dt.datetime.strptime(c.get('date',day.strftime('%Y%m%d')),'%Y%m%d').date()
            dep=stamp(cd,c['dep'],'d'); arr=stamp(cd,c['arr'],'a'); latest=max(latest,dep)
            if not start<=dep<=end: continue
            legs=[]; cancelled=False
            for s in c['secL']:
                if s['type']!='JNY': continue
                p=prod[s['jny']['prodX']]; line=p.get('name','?'); cat=p.get('prodCtx',{}).get('catOut','').upper(); mode='U-Bahn' if line.startswith('U') else 'Bus' if cat=='BUS' or line.startswith('Bus') or line.isdigit() else 'Bahn'
                x,y=s['dep'],s['arr']; cancelled |= bool(x.get('dCncl') or y.get('aCncl') or s['jny'].get('isCncl'))
                legs.append(dict(line=line,mode=mode,origin=loc[x['locX']]['name'],dest=loc[y['locX']]['name'],start=stamp(cd,x,'d'),end=stamp(cd,y,'a'),rt=bool(x.get('dTimeR') or y.get('aTimeR')), jid=s['jny'].get('jid'), planned=stamp(cd,{'dTimeS':x.get('dTimeS')},'d') if x.get('dTimeS') else stamp(cd,x,'d'), stops=[dict(name=loc[q['locX']]['name'], arrival=stamp(cd,q,'a'), cancelled=bool(q.get('aCncl'))) for q in s['jny'].get('stopL',[]) if q.get('aTimeS') or q.get('aTimeR')]))
            if cancelled or not legs: continue
            via='Andere Route'; wait=None
            for i,l in enumerate(legs):
                if l['mode']=='Bus' and i:
                    for v in ['Wolkersdorf','Schleinbach']:
                        if v.lower() in l['origin'].lower(): via=v; wait=(l['start']-legs[i-1]['end']).total_seconds()/60
            if wait is not None and wait<0: continue
            key=tuple((l['line'],l['start'],l['end']) for l in legs)
            found[key]=dict(dep=dep,arr=arr,legs=legs,via=via,wait=wait,duration=int((arr-dep).total_seconds()/60))
        cursor=latest+dt.timedelta(minutes=1)
    else: warnings.append('Abfragelimit erreicht; Liste möglicherweise unvollständig.')
    return list(found.values()),warnings,local_now()
from gtfs import read_feed
@st.cache_data(ttl=3600,show_spinner=False)
def parse_gtfs(raw,day): return read_feed(raw,day)
from compare import choose, station
import plotly.graph_objects as go
st.title('Pendler Monitor · Riedenthal')
st.caption('V1.3 · Anschlussvergleich Bus 515 · Schwedenplatz → Hausgartenweg')
if st.button('Jetzt aktualisieren'): load.clear(); stop.clear()
@st.fragment(run_every=300)
def dashboard():
    now=local_now(); day=now.date(); buffer=5; remaining=True
    st.caption(now.strftime("%d.%m.%Y · %H:%M")+" · Automatische Aktualisierung")
    if now.hour>=19: st.info("Abfahrtszeitraum 15–19 Uhr beendet."); return
    if day.weekday()>4: st.info('Nur Montag bis Freitag.'); return
    errors=[]; sources={}; trains={}
    with st.spinner('Zugfahrten und beide Busanschlüsse werden getrennt abgefragt …'):
        for name in ('Wolkersdorf','Schleinbach'):
            for kind,origin,target,h,e in [('Zug','Wien Schwedenplatz',name+' Bahnhof',15,19),('Bus',name+' Bahnhof','Riedenthal Hausgartenweg',15,23)]:
                try:
                    ts,ws,at=load(day,origin,target,h,e)
                    sources[name,kind]=ts
                    errors.extend(f'{name} {kind}: {w}' for w in ws)
                except Exception as exc: errors.append(f'{name} {kind}: {exc}')
    for (name,kind),ts in sources.items():
        if kind!='Zug': continue
        for t in ts:
            rail=next((l for l in reversed(t['legs']) if l['mode']=='Bahn' and station(l['dest'])==name),None)
            if not rail: continue
            # Match only provider journey identity; never infer same train from line name.
            key=rail['jid'] or (rail['line'],rail['origin'],rail['planned'])
            if not rail['jid']: key=(name,key)
            item=trains.setdefault(key,dict(line=rail['line'],dep=t['dep'],arrivals={},legs=t['legs']))
            item['dep']=max(item['dep'],t['dep'])
            item['arrivals'][name]=rail['end']
            for q in rail['stops']:
                n=station(q['name'])
                if n and not q['cancelled']: item['arrivals'][n]=q['arrival']
    buses={}
    for name in ('Wolkersdorf','Schleinbach'):
        if (name,'Bus') not in sources: continue
        buses[name]=[]
        for t in sources[name,'Bus']:
            ls=t['legs']
            if len(ls)==1 and station(ls[0]['origin'])==name and 'hausgartenweg' in ls[0]['dest'].lower() and __import__('re').search(r'(?<!\d)515(?!\d)',ls[0]['line']): buses[name].append(ls[0])
    if not trains or errors:
        with st.expander('GTFS-Ersatzdaten (Sollfahrplan)', expanded=not bool(trains)):
            st.write('Aktuelle VOR- und Eisenbahn-GTFS-Dateien hochladen. Keine Echtzeitdaten.')
            st.link_button('Offizielle GTFS-Daten','https://data.mobilitaetsverbuende.at/')
            uploads=st.file_uploader('VOR + Eisenbahn ZIP',type='zip',accept_multiple_files=True)
            if len(uploads)>=2:
                try:
                    from gtfs import build
                    feeds=[]
                    for i,f in enumerate(uploads):
                        feeds.extend((str(i)+':'+tid,line,typ,ev) for tid,line,typ,ev in parse_gtfs(f.getvalue(),day))
                    trains,buses=build(feeds,now)
                    st.info('GTFS-Sollfahrplan aktiv. Keine Live-Verspätungen.')
                except Exception as exc: st.error(str(exc))
    if errors:
        st.warning('Daten unvollständig. Empfehlungen können eingeschränkt sein.')
        with st.expander('Technische Diagnose'): st.write('\n\n'.join(errors))
    st.caption('Anzeigezeit: '+local_now().strftime('%d.%m.%Y %H:%M')+' · Daten maximal 5 Minuten zwischengespeichert')
    with st.expander('Optionen / Simulation'):
        buffer=st.slider('Mindestanschluss',3,15,5)
        delay=st.slider('Zusätzliche Zugverspätung simulieren',0,20,0,key='delay')
    items=[]
    for t in trains.values():
        if remaining and day==local_now().date() and t['dep']<local_now(): continue
        options=choose(t['arrivals'],buses,buffer,delay)
        valid=[o for o in options if o.get('bus')]
        if valid: items.append((t,options,min(valid,key=lambda o:o['bus']['end'])))
        else: items.append((t,options,None))
    items.sort(key=lambda x:x[0]['dep'])
    if not items: st.info('Keine geeigneten Zugfahrten gefunden.'); st.link_button('VOR AnachB öffnen','https://anachb.vor.at/'); return
    labels=[f"{t['dep']:%H:%M} · {t['line']} · {i+1}" for i,(t,_,_) in enumerate(items)]
    st.subheader('Nachmittagsübersicht')
    rows=[]
    for label,(t,opts,best) in zip(labels,items):
        row={'Ab Schwedenplatz':label}
        for o in opts: row[o['station']]=o['bus']['end'].strftime('%H:%M') if o.get('bus') else o['status']
        row['Empfehlung']=best['station'] if best else 'Keine'; rows.append(row)
    st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
    st.subheader('Ausstiegsentscheidung für deinen Zug')
    idx=st.selectbox('Zug auswählen',range(len(items)),format_func=lambda i:labels[i]); t,opts,best=items[idx]
    if best:
        others=[o for o in opts if o.get('bus') and o is not best]
        if others:
            diff=int((others[0]['bus']['end']-best['bus']['end']).total_seconds()/60)
            st.success(('Beide gleich schnell' if diff==0 else f"Aussteigen: {best['station']} · {diff} Min. schneller")+f" · Ankunft {best['bus']['end']:%H:%M}")
        else: st.info(f"Gefundener Anschluss: {best['station']} · {best['bus']['end']:%H:%M}. Andere Variante nicht bestätigt.")
    fig=go.Figure()
    for o in opts:
        n=o['station']; st.markdown('**'+n+'**')
        if not o.get('bus'): st.write(o['status']); continue
        b=o['bus']; a=o['arrival']; st.write(f"Zug {a:%H:%M} · Bus 515 {b['start']:%H:%M} · Ankunft {b['end']:%H:%M} · Puffer {o['wait']:.0f} Min.")
        for start,end,color,label in [(t['dep'],a,'#2563eb','Anreise'),(a,b['start'],'#a1a1aa','Umstieg'),(b['start'],b['end'],'#16a34a','Bus 515')]:
            fig.add_trace(go.Bar(y=[n],x=[(end-start).total_seconds()*1000],base=[start.isoformat()],orientation='h',marker_color=color,name=label,showlegend=False,hovertemplate=f'{label}: {start:%H:%M}–{end:%H:%M}<extra></extra>'))
    fig.update_layout(barmode='overlay',height=220,xaxis=dict(type='date',tickformat='%H:%M'),margin=dict(l=0,r=0,t=10,b=0)); st.plotly_chart(fig,use_container_width=True)
    st.caption('Blau: Anreise ab Schwedenplatz · Grau: Anschlusszeit · Grün: Bus 515. Simulation zusätzlich zu gelieferten Zeiten. Keine Garantie für Anschluss oder Vollständigkeit.')
    st.link_button('Offizielle Fahrplanauskunft','https://anachb.vor.at/')
dashboard()
