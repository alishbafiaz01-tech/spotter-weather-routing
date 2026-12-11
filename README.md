# Weather-Aware Truck Routing

A React + Django web app that helps a truck driver choose the safest route using
**weather, load weight and travel time**.

- Enter origin, destination, departure date/time and load weight
- Get **3 truck route options** (TomTom Routing API)
- Weather is sampled along each route every **10 / 25 / 50 miles** at the truck's **estimated arrival time** (Open-Meteo)
- Each checkpoint gets a risk level (Low, Moderate, High, Severe, No Travel) from the assignment's rules, including the load-weight rules
- The app **recommends the best route** and explains why
- Map shows all routes, checkpoints, risk colors and ETAs, plus a **weather heatmap with a 0-48 hour slider**

## How it works

```
Browser (React + Leaflet)
   |  POST /api/analyze/
   v
Django REST API
   1. TomTom: up to 3 truck routes
   2. geo.py: checkpoints every 10/25/50 miles + ETA at each one
   3. Open-Meteo: ONE batched weather request for all checkpoints (cached 15 min)
   4. risk.py: risk level per checkpoint (weather + load rules)
   5. recommend.py: summary per route and best route
   6. heatmap: risk for each corridor point for each of 49 hours (sent once)
```

The heatmap slider only switches between hours that were already sent, so
moving it makes **no network requests** and stays smooth.

## Risk rules (backend/routing/services/risk.py)

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind (mph) | <25 | 25-34 | 35-44 | 45-54 | >=55 |
| Rain (in/hr) | <0.10 | 0.10-0.25 | 0.25-0.50 | 0.50-1.00 | >1.00 |
| Snow (in/hr) | <0.5 | 0.5-1.0 | 1.0-2.0 | 2.0-3.0 | >3.0 |

Load rules: wind >=55 is No Travel for any load; wind 45-54 with load >30,000 lb is
No Travel; wind 35-44 with load >40,000 lb is at least Severe.
A checkpoint's level is the **worst** of wind, rain and snow, then the load rules are applied.

## Route recommendation

Routes are compared in this order (first difference decides):

1. Fewest **No Travel** miles (worse than Severe, so it is checked first)
2. Fewest **Severe** miles
3. Fewest **High** miles
4. Lowest **average risk** (miles-weighted, Low=0 ... No Travel=4)
5. **Shortest travel time**

## Assumptions and decisions

- **Boundaries:** the lower number of a range belongs to the higher level (rain of exactly 0.25 in/hr is High). The top of Severe is inclusive (exactly 1.00 in/hr rain or 3.0 in/hr snow is still Severe).
- **Wind** uses Open-Meteo's sustained 10 m wind speed (mph), not gusts.
- **Rain** = rain + showers (mm/hour converted to in/hr). **Snow** = snowfall (cm/hour converted to in/hr of snow).
- **Checkpoint spacing** is chosen from trip length: under 150 mi every 10 mi, under 500 mi every 25 mi, otherwise every 50 mi.
- **Miles per risk level:** each checkpoint covers half the gap before it and half the gap after it.
- **ETA** assumes a constant average speed along each route (route duration spread evenly over distance).
- **Forecast range:** 7 days. Times beyond that use the nearest available hour and are flagged in the popup.
- **Times** are shown in the browser's local time; the backend works in UTC.
- Weather is looked up on a ~1 km grid and cached for 15 minutes.

## Run locally (Windows)

```
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      (then put your TomTom key in .env)
python manage.py runserver 8000
```

In a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

Run the tests:

```
cd backend
python manage.py test
```

## Deploy

**Backend (Render, Web Service):**
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn config.wsgi --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
- Note: a free Render service sleeps when idle, so the first request after a pause can take about a minute.
- Environment variables: `TOMTOM_KEY`, `DJANGO_SECRET_KEY` (any long random text), `DJANGO_DEBUG=0`,
  `CORS_ALLOWED_ORIGINS` (your frontend URL, no trailing slash), `PYTHON_VERSION=3.12.8`

**Frontend (Vercel):**
- Root directory: `frontend` (framework: Vite)
- Environment variable: `VITE_API_BASE_URL` = your Render backend URL (no trailing slash)

## Tech

React 18, TypeScript, Vite, Leaflet, Django 5, Django REST Framework,
TomTom Routing and Search APIs, Open-Meteo forecast API.

## Limitations / next steps

- ETA uses one average speed per route (no per-segment speeds, rest breaks or traffic).
- Truck dimensions (height, length) are not sent to the routing API.
- The heatmap is built from the route checkpoints (colored, blurred risk zones per hour), so it is a corridor sample, not a full weather grid.
