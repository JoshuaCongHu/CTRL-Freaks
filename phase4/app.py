# app.py
# flask backend for "who waits longer in buffalo?"
# serves the page in web/ and runs the 2 saved models live, never trains
# (if models/ is missing run trainModels.py then makeCategoryData.py, both need the cleaned csv)
# run:  python app.py   then go to http://127.0.0.1:5050

import os
import json

import numpy as np
import pandas as pd
import joblib
from flask import Flask, jsonify, request, send_from_directory


scriptDir = os.path.dirname(os.path.abspath(__file__))
modelDir = os.path.join(scriptDir, "models")
webDir = os.path.join(scriptDir, "web")

# 5000 is taken on macs by airplay receiver so i went w 5050
port = 5050

# everything in web/ is served as plain files, so /style.css and /assets/... just work
app = Flask(__name__, static_folder=webDir, static_url_path="")

linearModel = joblib.load(os.path.join(modelDir, "linearModel.joblib"))
forestModel = joblib.load(os.path.join(modelDir, "forestModel.joblib"))
with open(os.path.join(modelDir, "appData.json")) as f:
    appData = json.load(f)
# per category summaries (past medians, gap by year, which dept to send the forest...)
# made by makeCategoryData.py, the models themselves only know the 25 categories
with open(os.path.join(modelDir, "categoryData.json")) as f:
    categoryData = json.load(f)

districts = categoryData["districts"]
categories = categoryData["categories"]
cats = categoryData["cats"]
monthNames = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]

seasons = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
           6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall", 10: "Fall", 11: "Fall"}

# stuff the form doesnt ask for, we predict like its a brand new request today
predictYear = 2026
afterSwitch = 1

# the year chart filter. short names bc the dropdown labels r too long for a row of 7
# i only kept the categories where districts are actually far apart, the flat ones made a boring chart
yearFilters = [
    ["All requests", "All requests"],
    ["Violations & Inspections", "Housing violations"],
    ["Traffic & Lines", "Lane lines & sweeping"],
    ["Obstruction & Hazards", "Signs & road hazards"],
    ["Vacant & Abandoned Properties", "Vacant lots"],
    ["Water Services", "Water service"],
    ["Meters & Apps", "Parking meters"],
]

# what the crowd in the hero says. each line goes w the category its complaint actually lands in,
# and the bubble shows that category's typical wait
bubbleLines = [
    ["The streetlight on my corner is still out.", "Lighting & Signals"],
    ["There's a pothole in front of my house.", "Roads & Potholes"],
    ["The sidewalk out front is all heaved up.", "Sidewalks & Curbs"],
    ["Nobody has plowed my street.", "Snow Management"],
    ["They missed my garbage again.", "Regular & Bulk Collection"],
    ["The house next door is falling apart.", "Violations & Inspections"],
    ["My recycling tote cracked in half.", "Totes & Bins"],
    ["There's a raccoon living in my shed.", "Animal & Wildlife Control"],
]


# builds one row per district for the linear model. has to look exactly like training
# (month as a string, afterSwitch as int) or the onehot quietly turns it into all zeros
def makeLinearRows(category, month):
    rows = []
    for d in districts:
        rows.append({
            "Council District": d,
            "Type": category,
            "openMonth": str(month),
            "afterSwitch": afterSwitch,
        })
    return pd.DataFrame(rows)


# forest also wants a department, i use the most common one after the 2024 switch
# (see makeCategoryData.py for why)
def makeForestRows(category, month):
    rows = []
    for d in districts:
        rows.append({
            "Council District": d,
            "Type": category,
            "Subject": cats[category]["dept"],
            "season": seasons[month],
            "openYear": str(predictYear),
            "openMonth": str(month),
            "afterSwitch": afterSwitch,
        })
    return pd.DataFrame(rows)


# sanity check at startup, every categorical column should hit exactly one onehot slot
# plus afterSwitch=1, so linear row should have 4 ones and forest row 7. if not smth got renamed
for category in categories:
    linCheck = linearModel.named_steps["prep"].transform(makeLinearRows(category, 1))
    rfCheck = forestModel.named_steps["prep"].transform(makeForestRows(category, 1))
    if np.count_nonzero(linCheck[0]) != 4 or np.count_nonzero(rfCheck[0]) != 7:
        print("WARNING:", category, "rows dont match what the models were trained on, predictions r cooked")


# runs both models for all 9 districts at once. theres only 25 x 12 possible tickets
# so i js remember each answer, the forest is kinda slow to call every click
modelCache = {}


def runModels(category, month):
    key = category + "|" + str(month)
    if key in modelCache:
        return modelCache[key]
    allDays = np.expm1(linearModel.predict(makeLinearRows(category, month)))
    slowChances = forestModel.predict_proba(makeForestRows(category, month))[:, 1]
    result = {}
    for i in range(len(districts)):
        result[districts[i]] = {
            "days": round(float(allDays[i]), 2),
            "slowChance": round(float(slowChances[i]), 3),
        }
    modelCache[key] = result
    return result


# month can come in as 12 or "12", anything else (true, 3.5, "dec") is a no
def readMonth(month):
    if isinstance(month, bool) or not isinstance(month, (int, str)):
        return None
    try:
        month = int(month)
    except ValueError:
        return None
    if month < 1 or month > 12:
        return None
    return month


@app.route("/")
def home():
    return send_from_directory(webDir, "index.html")


# everything the page needs b4 the first prediction: the form lists, the year chips,
# the crowd bubbles and the trust numbers
@app.route("/api/options")
def options():
    categoryList = []
    for category in categories:
        categoryList.append({"category": category, "label": cats[category]["label"]})

    monthList = []
    for i in range(12):
        monthList.append({"month": i + 1, "name": monthNames[i]})

    filterList = []
    for pair in yearFilters:
        if pair[0] == "All requests" or pair[0] in cats:
            filterList.append({"category": pair[0], "name": pair[1]})

    bubbles = []
    for pair in bubbleLines:
        if pair[1] in cats:
            bubbles.append({"line": pair[0], "category": pair[1], "days": cats[pair[1]]["median"]})

    # the honest line in the trust section uses real numbers for housing in north, december
    trustNote = None
    if "Violations & Inspections" in cats:
        trustNote = {
            "category": "Violations & Inspections",
            "district": "NORTH",
            "month": 12,
            "pastDays": cats["Violations & Inspections"]["pastMedians"]["NORTH"],
            "modelDays": runModels("Violations & Inspections", 12)["NORTH"]["days"],
        }

    return jsonify({
        "districts": districts,
        "months": monthList,
        "categories": categoryList,
        "yearFilters": filterList,
        "bubbles": bubbles,
        "scores": appData["scores"],
        "trustNote": trustNote,
        "closedRows": categoryData["closedRows"],
    })


@app.route("/api/predict", methods=["POST"])
def predict():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return "Send JSON like {\"district\": \"NORTH\", \"category\": \"Roads & Potholes\", \"month\": 3}", 400

    district = body.get("district")
    category = body.get("category")
    month = readMonth(body.get("month"))

    if district not in districts:
        return "Unknown district: " + str(district) + ". Pick one of " + ", ".join(districts), 400
    # isinstance first bc a list as the category would crash the dict lookup (unhashable) instead of a 400
    if not isinstance(category, str) or category not in cats:
        return "Unknown category: " + str(category) + ". /api/options has the list", 400
    if month is None:
        return "Month has to be a number from 1 to 12", 400

    preds = runModels(category, month)
    info = cats[category]

    # every district gets the model numbers + what really happened on past tickets,
    # the one they picked is js one of the 9
    allDistricts = []
    for d in districts:
        allDistricts.append({
            "district": d,
            "days": preds[d]["days"],
            "slowChance": preds[d]["slowChance"],
            "pastMedian": info["pastMedians"].get(d),
        })

    return jsonify({
        "district": district,
        "category": category,
        "label": info["label"],
        "month": month,
        "monthName": monthNames[month - 1],
        "days": preds[district]["days"],
        "slowChance": preds[district]["slowChance"],
        # under 100 tickets after the switch the slow chance is basically made up, page says so instead
        "slowReliable": info["slowReliable"],
        "recentRows": info["recentRows"],
        # slowChance is the chance of going over this one (the forest only sees the category)
        "categoryMedian": info["median"],
        "allDistricts": allDistricts,
    })


# slowest district minus fastest district on past tickets, per year. null = that year didnt count
# (some district had under 10 closed tickets of that kind)
@app.route("/api/gap")
def gap():
    category = request.args.get("category", "All requests")
    if category == "":
        category = "All requests"
    if category == "All requests":
        gaps = categoryData["allRequestsGap"]
    elif category in cats:
        gaps = cats[category]["gapByYear"]
    else:
        return "Unknown category: " + category, 400

    # all requests has every year, so its years r the x axis for every chart
    yearList = []
    for year in sorted(categoryData["allRequestsGap"].keys()):
        yearList.append({"year": int(year), "gapDays": gaps.get(year)})
    return jsonify({"category": category, "years": yearList})


if __name__ == "__main__":
    print("open http://127.0.0.1:" + str(port))
    app.run(host="127.0.0.1", port=port)
