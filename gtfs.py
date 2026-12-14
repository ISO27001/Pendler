import pandas as pd
import zipfile, io, datetime as dt

def read_feed(raw,day):
    z=zipfile.ZipFile(io.BytesIO(raw)); names=z.namelist()
    def read(n): return pd.read_csv(z.open(n+'.txt'),dtype=str,keep_default_na=False)
    date=day.strftime('%Y%m%d'); active=set()
    if 'calendar.txt' in names:
        c=read('calendar'); active=set(c.loc[(c.start_date<=date)&(c.end_date>=date)&(c[day.strftime('%A').lower()]=='1'),'service_id'])
    if 'calendar_dates.txt' in names:
        c=read('calendar_dates'); c=c[c.date==date]; active.update(c.loc[c.exception_type=='1','service_id']); active.difference_update(c.loc[c.exception_type=='2','service_id'])
    if not active: raise ValueError('GTFS: keine aktiven Verkehrstage am heutigen Datum')
    stops=read('stops'); trips=read('trips'); routes=read('routes'); trips=trips[trips.service_id.isin(active)].merge(routes,on='route_id'); ids=set(trips.trip_id)
    def group(n):
        n=n.lower()
        if 'riedenthal' in n and 'hausgartenweg' in n:return 'Ziel'
        if 'wolkersdorf' in n and ('bahnhof' in n or 'wolkersdorf im weinviertel'==n or n=='wolkersdorf'):return 'Wolkersdorf'
        if 'schleinbach' in n and ('bahnhof' in n or n=='schleinbach'):return 'Schleinbach'
        if 'schwedenplatz' in n:return 'Start'
        if 'leopoldau' in n:return 'Leopoldau'
        if 'wien mitte' in n or 'landstra' in n:return 'Mitte'
        if 'praterstern' in n:return 'Praterstern'
    stops['group']=stops.stop_name.map(group); mapping=dict(zip(stops.stop_id,stops.group)); mapping={k:v for k,v in mapping.items() if v}
    chunks=[]
    for c in pd.read_csv(z.open('stop_times.txt'),dtype=str,keep_default_na=False,chunksize=200000):
        c=c[c.stop_id.isin(mapping)&c.trip_id.isin(ids)]; chunks.append(c)
    if not chunks:return []
    c=pd.concat(chunks); c['group']=c.stop_id.map(mapping); c['seq']=c.stop_sequence.astype(int); c=c.merge(trips[['trip_id','route_short_name','route_type']],on='trip_id')
    def time(v):
        h,m,s=map(int,v.split(':')); return dt.datetime.combine(day,dt.time())+dt.timedelta(hours=h,minutes=m,seconds=s)
    out=[]
    for tid,g in c.groupby('trip_id'):
        g=g.sort_values('seq'); line=g.route_short_name.iloc[0]; typ=g.route_type.iloc[0]; events=[]
        for r in g.itertuples():
            if r.arrival_time and r.departure_time: events.append((r.group,time(r.arrival_time),time(r.departure_time),getattr(r,'pickup_type','0')!='1',getattr(r,'drop_off_type','0')!='1'))
        out.append((tid,line,typ,events))
    return out

def build(feeds,now):
    import re
    buses={n:[] for n in ('Wolkersdorf','Schleinbach')}; trains={}; metros=[]; rails=[]
    for tid,line,typ,ev in feeds:
        for i,(a,ar,dep,pick,drop) in enumerate(ev):
            if not pick:continue
            for b,arr,_,_,drop2 in ev[i+1:]:
                if not drop2 or arr<dep:continue
                if re.fullmatch(r'(?:Bus\s*)?515',line) and a in buses and b=='Ziel': buses[a].append(dict(start=dep,end=arr,line=line))
                if line in ('U1','U4') and a=='Start' and b in ('Leopoldau','Mitte','Praterstern'):metros.append((b,dep,arr,line))
        if typ=='2' or typ.startswith('1') and len(typ)==3:
            rails.append((tid,line,ev))
    start=max(now,now.replace(hour=15,minute=0,second=0,microsecond=0)); end=now.replace(hour=19,minute=0,second=0,microsecond=0)
    for tid,line,ev in rails:
        for i,(a,_,dep,pick,_) in enumerate(ev):
            if not pick:continue
            arrivals={b:arr for b,arr,_,_,drop in ev[i+1:] if b in buses and drop}
            if not arrivals:continue
            options=[m for m in metros if m[0]==a and start<=m[1]<=end and m[2]+dt.timedelta(minutes=5)<=dep]
            if not options:continue
            m=max(options,key=lambda x:x[1]); old=trains.get(tid)
            if not old or m[1]>old['dep']:trains[tid]=dict(line=line,dep=m[1],arrivals=arrivals,legs=[])
    return trains,buses
