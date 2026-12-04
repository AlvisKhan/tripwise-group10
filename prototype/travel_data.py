"""Use the supplied IEEE travel records for cold-start recommendation signals."""

import json
import os
from functools import lru_cache
from io import BytesIO
from urllib.request import urlopen
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

TAGS = {
    'beach': {'Beach', 'Island', 'Surfing', 'Swimming'},
    'culture': {'Cultural', 'Historical', 'City', 'Museum visits', 'Cultural experiences', 'Sightseeing'},
    'adventure': {'Adventure', 'Mountain', 'Diving', 'Hiking', 'Skiing'},
    'nature': {'Nature', 'Wildlife', 'Camping', 'Safari', 'Photography'},
    'food': {'Food', 'Food tours'},
    'nightlife': {'Nightlife'},
}
PRICE_TIERS = ['Budget', 'Mid-range', 'Premium', 'Luxury', 'Ultra Luxury']


def categories(tags):
    return tuple(category for category, values in TAGS.items() if values.intersection(tags))


class TravelData:
    def __init__(self, archive):
        with ZipFile(archive) as source:
            users, destinations, ratings = (
                json.loads(source.read(f'Travel/{name}.json'))
                for name in ('users', 'destinations', 'ratings')
            )
        user_categories = {
            row['userId']: set(categories(row['preferred_activities'])) for row in users
        }
        self.destinations = {row['destinationId']: row for row in destinations}
        destination_categories = {
            key: categories(row['types'] + row['activities'])
            for key, row in self.destinations.items()
        }
        latest_ratings = {}
        for row in ratings:
            pair = (row['userId'], row['destinationId'])
            previous = latest_ratings.get(pair)
            if previous is None or row['timestamp'] >= previous['timestamp']:
                latest_ratings[pair] = row
        per_destination = defaultdict(list)
        per_interest = defaultdict(list)
        for row in latest_ratings.values():
            key = row['destinationId']
            reward = (row['rating'] - 1) / 4
            per_destination[key].append(reward)
            for category in user_categories[row['userId']].intersection(destination_categories[key]):
                per_interest[category].append(reward)
        self.average = sum(map(sum, per_destination.values())) / len(latest_ratings)
        self.category_effect = {
            category: self.smoothed_rating(per_interest[category]) - self.average
            for category in TAGS
        }
        self.ratings = per_destination
        self.categories = destination_categories
        self.stats = dict(users=len(users), destinations=len(destinations), ratings=len(ratings), unique_ratings=len(latest_ratings))

    def smoothed_rating(self, rewards):
        return (sum(rewards) + 20 * self.average) / (len(rewards) + 20)

    def recommend(self, preferences, stay, country):
        if country != 'All countries' and country not in self.countries:
            raise ValueError('Choose a country in the dataset.')
        ceiling = PRICE_TIERS.index(stay)
        candidates = []
        for key, row in self.destinations.items():
            if country != 'All countries' and row['country'] != country:
                continue
            if PRICE_TIERS.index(row['price_level']) > ceiling:
                continue
            tags = self.categories[key]
            match = sum(float(preferences[tag]) / 100 for tag in tags) / max(1, len(tags))
            rewards = self.ratings[key]
            score = 0.65 * match + 0.25 * self.smoothed_rating(rewards) + 0.10 * row['popularity']
            candidates.append(dict(
                id=key, name=row['name'], country=row['country'], price_level=row['price_level'],
                activities=row['activities'], score=round(score, 4), rating_count=len(rewards),
                rating=round(1 + 4 * sum(rewards) / len(rewards), 2) if rewards else None,
            ))
        return sorted(candidates, key=lambda row: (-row['score'], row['id']))[:5]

    @property
    def countries(self):
        return sorted({row['country'] for row in self.destinations.values()})


@lru_cache(maxsize=1)
def load_data():
    local = Path(__file__).with_name('ieee-travel.zip')
    if local.exists():
        return TravelData(local)
    url = os.environ.get('TRIPWISE_DATASET_URL', '')
    if not url.startswith('https://'):
        raise RuntimeError('Configure TRIPWISE_DATASET_URL with an authorized HTTPS archive URL.')
    with urlopen(url, timeout=10) as response:
        archive = response.read(8 * 1024 * 1024 + 1)
    if len(archive) > 8 * 1024 * 1024:
        raise RuntimeError('The dataset archive exceeds 8 MB.')
    return TravelData(BytesIO(archive))


class LazyTravelData:
    def __getattr__(self, name):
        return getattr(load_data(), name)


DATA = LazyTravelData()
