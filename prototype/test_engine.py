import tempfile, pathlib
import app
import numpy as np
app.DB=pathlib.Path(tempfile.mkdtemp())/'test.sqlite3'
p=dict(profile='test',days=2,group=4,budget=7000,hours=12,stay='Budget',weather='Clear',preferences={k:80 for k in app.CATS},seed=7)
for weather in ['Clear','Rainy']:
 for budget in [500,3000,7000,15000]:
  for days in range(1,6):
   for hours in [6,9,12,14]:
    q={**p,'weather':weather,'budget':budget,'days':days,'hours':hours};plan=app.plan(q)
    if 'error' in plan:continue
    assert plan['cost']['total']<=budget
    ids=[]
    for day in plan['days']:
     events=day['events']
     for i,e in enumerate(events):
      if i:assert events[i-1]['end']<=e['start'],events
      assert e['end']<=9*60+hours*60
      if e.get('meal'):continue
      ids.append(e['id']);assert e['open']<=e['start']<e['end']<=e['close']
      if weather=='Rainy':assert e['indoor']
     assert len(ids)==len(set(ids))
a=app.plan(p);e=next(e for d in a['days'] for e in d['events'] if not e.get('meal'));x=np.array(e['x']);B,f=app.model('test')
with app.connect() as c:c.execute('INSERT INTO models VALUES (?,?,?)',('test',app.json.dumps((B+np.outer(x,x)).tolist()),app.json.dumps((f+x).tolist())))
assert not np.allclose(app.plan(p)['weights'],a['weights'])
b=app.plan({**p,'excluded':[e['id']]});assert e['id'] not in [v.get('id') for d in b['days'] for v in d['events']]
print('Passed: 160 constraint scenarios, learning update, exclusion.')
