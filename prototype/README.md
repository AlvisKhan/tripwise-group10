# Tripwise panel prototype
Run from the project directory:

```sh
python3 prototype/app.py
```
Open http://localhost:8765. Requires Python 3 and NumPy (`python3 -m pip install numpy` if absent).

## 3-minute panel demo
1. Use a new profile, 2 days, 4 travellers, ₹7,000 each. Set beach and culture interests high; generate.
2. Show the cost breakdown, opening windows, travel time and reserved meals. Explain that rules enforce feasibility before the bandit ranks activities.
3. Keep a recommendation; rate another. Expand “How this recommendation works”, then regenerate to show saved feedback and updated coefficients. Exploration means results can vary; do not claim one rejection instantly learns a complete preference.
4. Choose Rainy and generate again: outdoor activities are excluded in this conservative demo scenario.
5. Set budget to ₹500: the system reports infeasibility rather than inventing an affordable trip.
6. Print / Save PDF exports the itinerary through the browser print dialog.

## What is implemented
Working Python/NumPy Linear Contextual Thompson Sampling, questionnaire prior, budget/time/opening-window/rain filters, travel-time-aware greedy activity scheduling, meal reservations, persisted per-profile SQLite feedback, local web interface and print export.

## Honest boundaries
Twenty demo entries with real Goa names; all prices, hours, durations and travel times are illustrative assumptions, not sourced live travel data. Group interests are entered as one aggregate profile. Stay and transport costs are fixed tiers, not learned bandits. No booking, APIs, simulator benchmark, user study or proven performance claim. This is a functional demonstrator of the proposed method, not completion of the entire FYP scope.

Data lives in prototype/learning.sqlite3. Reset affects only the selected profile. Do not enter personal or sensitive information; use demo profile names.

## IEEE Travel Recommendation Dataset

The bundled upload supplies 1,000 user profiles, 500 destinations, and 50,000 ratings. The prototype joins ratings to both profiles and destinations. For each interest category it computes a smoothed historical rating among users who prefer that category and rated a destination tagged with it. The difference from the global average contributes to the itinerary model's cold-start prior. Profile feedback updates the online model in SQLite.

The IEEE panel ranks actual destination IDs from the upload by questionnaire match, historical ratings and popularity, filtered by country and price tier. Comfort accepts Budget and Mid-range records. Destination names such as `Destination_42` are provided by the dataset. The Part 1 report references Foursquare; this prototype uses the supplied IEEE archive. Its destination records lack venue-level scheduling fields, so the Goa itinerary uses the local catalogue and the estimates described above.

## Group 10 diagram walkthrough

Open the app root. Enter a new local profile, set interests and a trip request, and click **Find destinations**. The server filters IEEE destinations and uses Linear Thompson Sampling to produce a diversified top-five slate. Like, Save, and Reject update the selected profile's model using the logged feature vector. Choose **Build itinerary** on a destination to schedule its recorded activities. The **Saved places and itineraries** view reads the profile's saved results. Ingestion keeps the latest rating for each user–destination pair.

The proposed architecture also specifies React, FastAPI/JWT, and an admin evaluation dashboard. The local demo uses a named SQLite profile, plain JavaScript and the Python HTTP server. Itineraries use suggested time blocks because the IEEE records lack opening hours and travel times. The previous Goa planner is available at /goa.html.
