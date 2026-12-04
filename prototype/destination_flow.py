"""Destination recommendation, feedback, and itinerary services for the demo."""

import json
import uuid

import numpy as np

if __package__:
    from .travel_data import DATA, PRICE_TIERS, TAGS, categories
else:
    from travel_data import DATA, PRICE_TIERS, TAGS, categories

REWARDS = {'Like': 1, 'Save': 1, 'Reject': -1}


def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS destination_profiles (profile TEXT PRIMARY KEY, preferences TEXT, a TEXT, b TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS destination_slates (id TEXT PRIMARY KEY, profile TEXT, destination INTEGER, x TEXT, action TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS destination_itineraries (id TEXT PRIMARY KEY, profile TEXT, destination INTEGER, plan TEXT)')


def recommend(db, request):
    profile = request['profile'].strip()
    preferences = request['preferences']
    if not profile or set(preferences) != set(TAGS) or any(not 0 <= float(v) <= 100 for v in preferences.values()):
        raise ValueError('Enter a profile and valid interest scores.')
    country = request['country']
    ceiling = PRICE_TIERS.index(request['stay'])
    schema(db)
    db.execute('BEGIN IMMEDIATE')
    state = db.execute('SELECT a,b FROM destination_profiles WHERE profile=?', (profile,)).fetchone()
    size = len(TAGS) + 3
    a, b = map(lambda v: np.array(json.loads(v)), state) if state else (np.eye(size), np.zeros(size))
    prior = np.array([0] + [0.7 + DATA.category_effect[tag] for tag in TAGS] + [0.25, 0.15])
    inverse = np.linalg.inv(a)
    theta = np.random.default_rng().multivariate_normal(inverse @ (b + prior), 0.08 * inverse)
    seen = dict(db.execute(
        'SELECT destination,COUNT(*) FROM destination_slates WHERE profile=? GROUP BY destination', (profile,)
    ))
    rejected = {row[0] for row in db.execute(
        "SELECT DISTINCT destination FROM destination_slates WHERE profile=? AND action='Reject'", (profile,)
    )}
    candidates = []
    for key, row in DATA.destinations.items():
        if key in rejected or (country != 'All countries' and row['country'] != country):
            continue
        if PRICE_TIERS.index(row['price_level']) > ceiling:
            continue
        tags = DATA.categories[key]
        relevance = [float(preferences[tag]) / (100 * max(1, len(tags))) if tag in tags else 0 for tag in TAGS]
        votes = DATA.ratings[key]
        x = np.array([1, *relevance, DATA.smoothed_rating(votes), row['popularity']])
        candidates.append((float(x @ theta) - 0.03 * min(seen.get(key, 0), 5), key, x))
    db.execute('INSERT INTO destination_profiles VALUES (?,?,?,?) ON CONFLICT(profile) DO UPDATE SET preferences=excluded.preferences',
               (profile, json.dumps(preferences), json.dumps(a.tolist()), json.dumps(b.tolist())))
    slate = []
    used_tags = set()
    while candidates and len(slate) < 5:
        index = max(range(len(candidates)), key=lambda i:
                    candidates[i][0] - 0.035 * len(used_tags.intersection(DATA.categories[candidates[i][1]])))
        score, key, x = candidates.pop(index)
        used_tags.update(DATA.categories[key])
        rec_id = uuid.uuid4().hex
        db.execute('INSERT INTO destination_slates VALUES (?,?,?,?,NULL)', (rec_id, profile, key, json.dumps(x.tolist())))
        votes = DATA.ratings[key]
        slate.append(dict(DATA.destinations[key], rec_id=rec_id, rating_count=len(votes),
                          rating=round(1 + 4 * sum(votes) / len(votes), 2) if votes else None))
    count = db.execute('SELECT COUNT(*) FROM destination_slates WHERE profile=? AND action IS NOT NULL', (profile,)).fetchone()[0]
    return dict(results=slate, feedback=count, cold_start=count == 0, stats=DATA.stats)


def feedback(db, request):
    schema(db)
    action = request['action']
    if action not in REWARDS:
        raise ValueError('Choose Like, Save, or Reject.')
    db.execute('BEGIN IMMEDIATE')
    row = db.execute('SELECT profile,x,action FROM destination_slates WHERE id=? AND profile=?',
                     (request['rec_id'], request['profile'])).fetchone()
    if not row:
        raise ValueError('Recommendation not found for this profile.')
    profile, vector, previous = row
    if previous:
        if previous != action:
            raise ValueError('Feedback has already been recorded for this recommendation.')
        return {'saved': True}
    a, b = (np.array(json.loads(value)) for value in db.execute(
        'SELECT a,b FROM destination_profiles WHERE profile=?', (profile,)).fetchone())
    x = np.array(json.loads(vector))
    discount = 0.98
    a = np.eye(len(x)) + discount * (a - np.eye(len(x))) + np.outer(x, x)
    b = discount * b + REWARDS[action] * x
    db.execute('UPDATE destination_profiles SET a=?,b=? WHERE profile=?',
               (json.dumps(a.tolist()), json.dumps(b.tolist()), profile))
    db.execute('UPDATE destination_slates SET action=? WHERE id=?', (action, request['rec_id']))
    return {'saved': True}


def itinerary(db, request):
    schema(db)
    days = int(request['days'])
    if not 1 <= days <= 5:
        raise ValueError('Choose 1 to 5 days.')
    row = db.execute('SELECT destination,action FROM destination_slates WHERE id=? AND profile=?',
                     (request['rec_id'], request['profile'])).fetchone()
    if not row or row[1] == 'Reject':
        raise ValueError('Select a current recommendation.')
    destination = DATA.destinations[row[0]]
    preferences = json.loads(db.execute('SELECT preferences FROM destination_profiles WHERE profile=?',
                                       (request['profile'],)).fetchone()[0])
    activities = sorted(dict.fromkeys(destination['activities']), key=lambda activity:
                        -max((preferences[tag] for tag in categories([activity])), default=0))
    slots = ('09:30–11:30', '14:00–16:00')
    schedule = [{'day': day + 1, 'activities': [
        {'time': time, 'name': activity}
        for time, activity in zip(slots, activities[day * 2:day * 2 + 2])
    ]} for day in range(days)]
    result = dict(id=uuid.uuid4().hex, name=destination['name'], country=destination['country'],
                  price_level=destination['price_level'], days=schedule)
    db.execute('INSERT INTO destination_itineraries VALUES (?,?,?,?)',
               (result['id'], request['profile'], row[0], json.dumps(result)))
    return result


def history(db, profile):
    schema(db)
    saved = db.execute("SELECT DISTINCT destination FROM destination_slates WHERE profile=? AND action='Save'", (profile,))
    plans = db.execute('SELECT plan FROM destination_itineraries WHERE profile=? ORDER BY rowid DESC', (profile,))
    return dict(saved=[DATA.destinations[key] for key, in saved], plans=[json.loads(plan) for plan, in plans])
