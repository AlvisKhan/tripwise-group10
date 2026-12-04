import json, sqlite3, pathlib, math
from contextvars import ContextVar
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import numpy as np
if __package__:
 from .travel_data import DATA
 from . import destination_flow
else:
 from travel_data import DATA
 import destination_flow
ROOT=pathlib.Path(__file__).parent
CATS=['beach','culture','adventure','nature','food','nightlife']
RAW=[('Calangute Beach','beach','North',0,120,6,19,False),('Baga Beach','beach','North',0,120,6,19,False),('Anjuna Beach','beach','North',0,90,6,19,False),('Candolim Beach','beach','North',0,90,6,19,False),('Colva Beach','beach','South',0,120,6,19,False),('Palolem Beach','beach','South',0,120,6,19,False),('Fort Aguada','culture','North',100,90,9,17,False),('Chapora Fort','culture','North',0,90,9,18,False),('Basilica of Bom Jesus','culture','Old Goa',0,60,9,17,True),('Goa State Museum','culture','Panaji',100,90,10,17,True),('Fontainhas walk','culture','Panaji',0,90,9,18,False),('Museum of Goa','culture','North',300,90,10,17,True),('Kayaking session','adventure','North',1000,120,9,17,False),('Water sports session','adventure','North',1500,120,9,17,False),('Guided nature walk','nature','South',250,120,8,17,False),('Birdwatching excursion','nature','Old Goa',300,120,8,17,False),('Goan cooking workshop','food','Panaji',900,120,10,19,True),('Local market tasting','food','Panaji',400,90,10,19,True),('Evening live music','nightlife','North',600,120,18,23,True),('Cafe music evening','nightlife','Panaji',400,90,18,23,True)]
ITEMS=[dict(id=i,name=r[0],category=r[1],area=r[2],price=r[3],duration=r[4],open=r[5]*60,close=r[6]*60,indoor=r[7]) for i,r in enumerate(RAW)]
DB=ROOT/'learning.sqlite3'; D=10
storage=ContextVar('storage',default=None)

def connect():
 if storage.get() is not None:return storage.get()()
 c=sqlite3.connect(DB); c.execute('CREATE TABLE IF NOT EXISTS models (profile TEXT PRIMARY KEY, B TEXT, f TEXT)'); c.execute('CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY, profile TEXT, item TEXT, reward REAL)'); return c

def model(profile):
 with connect() as c:r=c.execute('SELECT B,f FROM models WHERE profile=?',(profile,)).fetchone()
 return (np.array(json.loads(r[0])),np.array(json.loads(r[1]))) if r else (np.eye(D),np.zeros(D))

def features(item,p):
 return np.array([1]+[float(p['preferences'][k])/100 if item['category']==k else 0 for k in CATS]+[1-item['price']/2000,float(item['indoor']),float(p['weather']=='Rainy' and item['indoor'])])

def travel(a,b):return 0 if a==b else (20 if {a,b}<={'Panaji','Old Goa','North'} else 60)

def plan(p):
 days=int(p['days']); group=int(p['group']); budget=float(p['budget']); hours=int(p['hours']);
 if not 1<=days<=5 or not 1<=group<=12 or budget<0 or not 6<=hours<=14:raise ValueError('Please use 1–5 days, 1–12 people, non-negative budget and 6–14 hours.')
 prefs=p['preferences'];
 if set(prefs)!=set(CATS) or any(not 0<=float(v)<=100 for v in prefs.values()):raise ValueError('Invalid preferences')
 B,f=model(p['profile']); inv=np.linalg.inv(B); mu=inv@f
 # Questionnaire supplies a transparent initial prior; learned evidence updates it.
 prior=np.array([.1]+[.65 + DATA.category_effect[category] for category in CATS]+[.15,.05,.15]); mean=mu+inv@prior
 rng=np.random.default_rng(int(p.get('seed',7))); theta=rng.multivariate_normal(mean,.12**2*inv)
 stay=700 if p['stay']=='Budget' else 1500; transport=250 if group<3 else 180
 fixed=days*(stay+transport+500); remaining=budget-fixed
 if remaining<0:return dict(error='Budget cannot cover estimated stay, transport and meals. Increase it or choose Budget stay.',minimum=fixed)
 selected=set(); result=[]; spent=0; rejected={'budget':0,'hours':0,'weather':0}; startarea='Panaji'
 for day in range(days):
  now=9*60; end=min(23*60,now+hours*60); area=startarea; events=[]; cats=[]
  # Reserve a fixed lunch and dinner cost above. Lunch is scheduled even on short days.
  blocks=[(now,min(12*60,end)),(13*60,min(18*60,end)),(19*60,end)]
  for lo,hi in blocks:
   now=max(now,lo)
   while now<hi:
    options=[]
    for item in ITEMS:
     if item['id'] in selected or item['id'] in p.get('excluded',[]) or cats.count(item['category'])>=2:continue
     if p['weather']=='Rainy' and not item['indoor']:rejected['weather']+=1;continue
     if item['price']>remaining:rejected['budget']+=1;continue
     transit=travel(area,item['area']); begin=max(now+transit,item['open']); finish=begin+item['duration']
     if finish>min(hi,item['close']):rejected['hours']+=1;continue
     x=features(item,p); score=float(x@theta)-(.18 if item['category'] in cats else 0)-transit/300
     options.append((score,item,x,begin,finish,transit))
    if not options:break
    score,item,x,begin,finish,transit=max(options,key=lambda a:a[0]); selected.add(item['id']); cats.append(item['category']); remaining-=item['price'];spent+=item['price']
    events.append(dict(**item,start=begin,end=finish,travel=transit,x=x.tolist(),expected=round(float(x@mean),3),uncertainty=round(math.sqrt(float(x@inv@x)),3),reason=f"{item['category'].title()} interest {prefs[item['category']]}% · fits this time window"));now=finish;area=item['area']
  events += [dict(name='Lunch & rest',start=720,end=780,meal=True)]
  if end>=1140:events += [dict(name='Dinner',start=1080,end=1140,meal=True)]
  events.sort(key=lambda a:a['start']);result.append(dict(day=day+1,events=events))
 with connect() as c:count=c.execute('SELECT COUNT(*) FROM feedback WHERE profile=?',(p['profile'],)).fetchone()[0]
 return dict(days=result,cost=dict(stay=days*stay,transport=days*transport,meals=days*500,activities=spent,total=fixed+spent,budget=budget,remaining=remaining,groupTotal=(fixed+spent)*group),feedback=count,weights=mean.tolist(),categories=CATS,checks=['Within estimated budget','Opening windows respected','Travel time included','Rain filter applied' if p['weather']=='Rainy' else 'Clear-weather scenario'],catalogue=len(ITEMS))

def dispatch(path,p):
   if path=='/api/plan':out=plan(p)
   elif path in ('/recommendations','/feedback','/itineraries','/history'):
    with connect() as c:
     handlers={'/recommendations':destination_flow.recommend,'/feedback':destination_flow.feedback,
               '/itineraries':destination_flow.itinerary,'/history':lambda db,p:destination_flow.history(db,p['profile'])}
     out=handlers[path](c,p)
   elif path=='/api/destinations':
    preferences=p['preferences']
    if set(preferences)!=set(CATS) or any(not 0<=float(v)<=100 for v in preferences.values()):
     raise ValueError('Invalid preferences')
    out=dict(stats=DATA.stats, countries=DATA.countries,
             results=DATA.recommend(preferences,p['stay'],p['country']))
   elif path=='/api/feedback':
    x=np.array(p['x'],dtype=float);r=float(p['reward']);profile=p['profile']
    if x.shape!=(D,) or not np.isfinite(x).all() or not 0<=r<=1:raise ValueError('Invalid feedback')
    with connect() as c:
     row=c.execute('SELECT B,f FROM models WHERE profile=?',(profile,)).fetchone();B,f=(np.array(json.loads(row[0])),np.array(json.loads(row[1]))) if row else (np.eye(D),np.zeros(D)); B+=np.outer(x,x);f+=r*x
     c.execute('INSERT INTO models VALUES (?,?,?) ON CONFLICT(profile) DO UPDATE SET B=excluded.B,f=excluded.f',(profile,json.dumps(B.tolist()),json.dumps(f.tolist())));c.execute('INSERT INTO feedback(profile,item,reward) VALUES(?,?,?)',(profile,p['name'],r))
    out={'saved':True}
   elif path=='/api/reset':
    with connect() as c:c.execute('DELETE FROM models WHERE profile=?',(p['profile'],));c.execute('DELETE FROM feedback WHERE profile=?',(p['profile'],))
    out={'reset':True}
   else:raise ValueError('Unknown endpoint')
   return out

class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT/'static'),**kw)
 def do_POST(self):
  try:
   p=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
   out=dispatch(self.path,p)
   data=json.dumps(out).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(data)
  except Exception as e:
   self.send_response(400);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps({'error':str(e)}).encode())
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description='Run the local Tripwise prototype.')
 parser.add_argument('--port',type=int,default=8765)
 port=parser.parse_args().port
 with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
  print(f'Tripwise demo: http://localhost:{port}',flush=True)
  server.serve_forever()
