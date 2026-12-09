# Phase 4: Who Waits Longer in Buffalo?

A small web app that answers one question for a Buffalo resident: "When is my 311 ticket going to get done?"

You pick your council district, what you reported and the month. The app shows:

- the predicted wait in days (from our Phase 2 linear regression)
- the chance the ticket runs slower than usual for that kind of request (from our Phase 2 Random Forest)
- the same ticket in all 9 council districts, as a clickable map and bars, next to what really happened on past tickets
- the gap between the slowest and fastest district for each year from 2020 to 2026, so you can see if it is shrinking
- a plain note on how much to trust the numbers

It is a Flask backend that loads the two saved models and a plain HTML/CSS/JavaScript page (no React, no build step). Everything the page needs (fonts, drawings, the map, rough.js) is saved in the project, so it runs with no internet.

## How to run

You need Python 3 (we tested with Python 3.13 on macOS; the pinned pandas and numpy need 3.11 or newer).

```
cd phase4
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

On Windows, activate with `.venv\Scripts\activate` instead of the `source` line.

Then open http://127.0.0.1:5050 in a browser. Stop the server with Ctrl+C.

You do not need the cleaned CSV to run the app. The trained models and the summaries it needs are already in `models/`.

## How to retrain on a different CSV

The CSV has to have the same columns as `data/cleaned_311.csv` (createdDate, closedDate, type, department, councilDistrict, ...).

```
python trainModels.py path/to/your.csv
python makeCategoryData.py path/to/your.csv
```

`trainModels.py` retrains both models and rewrites `models/linearModel.joblib`, `models/forestModel.joblib` and `models/appData.json` (scores and row counts). `makeCategoryData.py` rewrites `models/categoryData.json` (past medians, gap by year, labels). Run both, in that order, then restart `app.py`. With no argument they use `../data/cleaned_311.csv`.

## Which Phase 2 models are used, and how

| Phase 2 model | Used? | What it does here |
| --- | --- | --- |
| Linear regression on log(days) | Yes | Predicts the wait in days. Inputs: council district, request category, month, and "after the May 2024 switch to the new 311 system" (always yes, since we predict a ticket filed today). We predict log(1 + days) and turn it back into days. |
| Random Forest classifier | Yes | Predicts the chance the ticket is "slow", meaning slower than the median for its category. Inputs: district, category, department, season, year (2026), month, after the switch. |
| Logistic regression | No | Tested in Phase 2, not used. |
| Naive Bayes | No | Tested in Phase 2, not used. |

Scores on a held-out 20% test set (about 102,000 tickets each):

- Linear regression: R² of 0.289 on log days. That means it explains about 29% of the variation in waits.
- Random Forest: accuracy 0.662, so it is right about 66% of the time on slow or not.

Both models were trained on about 408,000 of the roughly 510,000 closed requests. The app never trains anything; it only loads the saved files and predicts.

The models only know the 25 request categories from Phase 2 (for example "Violations & Inspections"), not the raw request names. The page shows plain labels for them (for example "Housing & building violations"). For the Random Forest's department input, the app uses the department that handled that category most often after the May 2024 switch.

## What the user can enter

- Council district: one of the 9 (Delaware, Ellicott, Fillmore, Lovejoy, Masten, Niagara, North, South, University)
- What you reported: one of the 25 categories, shown with plain labels
- Month: January to December

Clicking a district on the map or a bar in the chart moves the ticket to that district. The year chart has filter chips for all requests and six common kinds of request.

## API

All answers are JSON. Bad input gets a 400 with a short plain-text message.

- `GET /api/options`: districts, months, the 25 categories with labels, the year chart filters, the crowd speech bubbles, and the model scores
- `POST /api/predict` with `{"district": "NORTH", "category": "Violations & Inspections", "month": 12}`: model days and slow chance for that district and all 9, the category's typical wait, each district's past median, and `slowReliable` (false when the category had fewer than 100 tickets after the switch, in which case the page says "not enough recent data" instead of a percent)
- `GET /api/gap?category=Roads%20%26%20Potholes`: slowest minus fastest district by year (leave out `category` for all requests). A year is `null` when some district closed fewer than 10 of that kind of request that year.

## Files

| File | What it is |
| --- | --- |
| `app.py` | Flask server. Serves `web/` and the API on port 5050. |
| `trainModels.py` | Retrains the two models from a CSV and saves them to `models/`. |
| `makeCategoryData.py` | Writes `models/categoryData.json` (per category summaries) from a CSV. Does not train. |
| `models/linearModel.joblib` | Saved linear regression pipeline. |
| `models/forestModel.joblib` | Saved Random Forest pipeline (about 25 MB). |
| `models/appData.json` | District list, model scores, row counts. Written by `trainModels.py`. |
| `models/categoryData.json` | Labels, past medians, gap by year, department per category. Written by `makeCategoryData.py`. |
| `web/index.html`, `web/style.css`, `web/app.js` | The page. |
| `web/assets/` | Fonts, people drawings, rough.js and the district map (see below). |
| `requirements.txt` | Python packages. |

## Asset sources and licences

| Asset | Source | Licence |
| --- | --- | --- |
| Walking crowd + speech bubbles at the top of the page (`startCrowd()` in `web/app.js`, crowd section of `web/style.css`) | Adapted from the "Cold Email Crowd Hero" component by floodesign on 21st.dev (https://21st.dev/@floodesign/components/cold-email-crowd-hero), turned into plain JavaScript | Component library, credited here |
| `web/assets/peeps/*.svg` (20 people drawings) | Open Peeps by Pablo Stanley (openpeeps.com) | CC0 (public domain) |
| `web/assets/fonts/inter-latin.woff2` | Inter, latin subset as served by Google Fonts | SIL Open Font License 1.1 (`fonts/Inter-OFL.txt`) |
| `web/assets/fonts/source-serif-4-latin.woff2`, `source-serif-4-italic-latin.woff2` | Source Serif 4 (Adobe), latin subset as served by Google Fonts | SIL Open Font License 1.1 (`fonts/SourceSerif4-OFL.txt`) |
| `web/assets/rough.js` | roughjs 4.6.6 by Preet Shihn, `bundled/rough.esm.js` from npm (via jsDelivr) | MIT (`rough-LICENSE.txt`) |
| `web/assets/districts.geojson` | "Council Districts 2022", City of Buffalo Open Data (data.buffalony.gov, dataset 39p9-wqs6) | Public domain (listed as "Public Domain U.S. Government") |

## Honest limits

- The request type explains most of the wait. Where you live explains much less, and the models are modest (29% of variation explained, 66% accuracy). Read the numbers as typical waits, not promises.
- The linear model understates district gaps. It gives each district the same percentage effect for every kind of request, so a gap that only shows up for some requests gets flattened. Housing violations in North really took about 20 days on past tickets; the model says 13 days for December. That is why the page shows past tickets (map and long bars) next to the model (small green ticks).
- Buffalo switched to a new 311 system in May 2024. Request names and departments changed, some old categories almost disappear after the switch, and the years before and after are not perfectly comparable. Some categories have too few tickets after the switch for the slow chance to mean much, and the page says so.
- The data has no demographics, so the app can show that districts differ, not why. It is not a discrimination detector.
- Past medians and the gap chart are summaries of the training CSV. They only change when you rerun `makeCategoryData.py`.
