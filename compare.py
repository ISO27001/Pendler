from datetime import timedelta

def station(name):
    for n in ('Wolkersdorf','Schleinbach'):
        if n.lower() in name.lower(): return n

def choose(arrivals,buses,buffer=5,delay=0):
    result=[]
    for n in ('Wolkersdorf','Schleinbach'):
        o={'station':n,'status':'Zughalt nicht bestätigt'}
        if n in arrivals:
            a=arrivals[n]+timedelta(minutes=delay); o['arrival']=a
            if n not in buses: o['status']='Busdaten fehlen'
            else:
                valid=[b for b in buses[n] if b['start']>=a+timedelta(minutes=buffer)]
                if valid:
                    b=min(valid,key=lambda b:b['end']); o.update(bus=b,wait=(b['start']-a).total_seconds()/60,status='Anschluss gefunden')
                else: o['status']='Kein passender Bus gefunden'
        result.append(o)
    return result
