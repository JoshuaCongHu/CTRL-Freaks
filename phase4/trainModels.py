# trainModels.py
# retrains the 2 phase 2 models (my linear regression + jayda's random forest) on the cleaned csv
# and saves them so app.py never has to train anything. graders dont have the csv so the
# saved files in models/ are what actually ships
# run:  python trainModels.py            (uses ../data/cleaned_311.csv)
#       python trainModels.py some.csv   (any other cleaned csv)

import sys
import os
import json

import numpy as np
import pandas as pd
import joblib
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, accuracy_score


# paths are based off where this file lives so it works no matter where u run it from
scriptDir = os.path.dirname(os.path.abspath(__file__))
csvPath = os.path.join(scriptDir, "..", "data", "cleaned_311.csv")
if len(sys.argv) > 1:
    csvPath = sys.argv[1]
modelDir = os.path.join(scriptDir, "models")
os.makedirs(modelDir, exist_ok=True)


# the 25 request categories, copied straight from phase2_A / phase2_C (theyre the same in both, i checked)
# notebooks had these as separate lists, i js put them in one dict
typeGroups = {
    "Totes & Bins": [
        "Totes Audit", "Totes Deliver", "Tote Pickup", "Totes Pickup", "Totes Replace",
        "Totes Combo", "Totes Abandon Pickup", "Totes Report of Removed Broken Tote",
        "Special Even Totes", "Order Additional or Change Current Totes",
        "Replacement Garbage Totes Request", "Recycling Tote Replace", "Recycyling Tote Deliver",
        "Recycling Tote Pickup", "Recycling Tote Abandon Pickup", "Recycling Tote Combo",
        "Recycling Tote Combo (Exchange Size)", "Impact Bill Inquiry or Concern",
        "Special Event Totes"
    ],
    "Regular & Bulk Collection": [
        "Garbage Missed Pick Up", "Recycling Missed Pick Up", "Missed Pickup 2_Piece Large Trash",
        "Missed Pickup; 2 Piece Large Trash", "Missed Pickup; 3 Piece Large Trash", "Bulk Trash",
        "Bulk Trash Issue", "Scrap_It Curbside", "Senior or Disabled Citizen, TV Pickup Request",
        "Senior or Disabled Citizen, TV/Electronics Pickup Request", "Electronic Waste",
        "TV and Electronic Waste at Curb", "Fridge", "Fridge Removal", "Christmas Tree",
        "Christmas Tree Removal", "Leaves / Lawn Debris", "High Grass/Weeds",
        "Shopping Carts (Impact Team)", "Trash Ordinance Violation", "Rain Barrels"
    ],
    "Illegal Dumping & Debris": [
        "Excess Trash", "Illegal Dumping Curb", "Illegal Dumping PrivateProperty",
        "Illegal Dumping", "OSP Illegal Dumping", "QRT Illegal Dumping on Viaduct",
        "Illegal Dumping Private Property / Vacant Lot", "Great American Clean-Up",
        "Neighborhood CleanUp", "Neighborhood CleanUp Request",
        "Weather Emergency Trash Pick Up - 9/3/2026 Event", "Illegal Dumping Street"
    ],
    "Roads & Potholes": [
        "Pot Hole", "Other Hole in Road", "Pothole Issue", "Paving", "Street Paving Request",
        "Cave In", "PW Ongoing Construction", "PW Ongoing Construction Issue", "PW Engineering",
        "Obscene PW Engineering", "Engineering Operational", "Damage from Street Worker",
        "CityHall_CityCourt Maintenance"
    ],
    "Sidewalks & Curbs": [
        "Sidewalks", "New Sidewalk/Ramp", "Sidewalk(s) Repair Request", "Sidewalk(s) Issue",
        "Curbs", "Curbs Replacement Request", "Curb - Metal Protruding",
        "Curb - Metal Protruding Issue", "Bike Rack", "Bike Rack Issue", "Bike Rack Request"
    ],
    "Lighting & Signals": [
        "Streetlights", "Streetlight(s) Issues", "Damaged Street Light Pole",
        "Damaged or Missing Street Light Pole", "Signal Out or Flashing", "Signal Issue DoT",
        "Signal Other Issue", "Signal Issue", "Signal Timing Issue City",
        "Signal Timing Issue in City of Buffalo"
    ],
    "Traffic & Lines": [
        "Pavement Marking Lines", "Pavement Marking Issue", "Buffalo Traffic Violations",
        "PVB School-Zone Camera Citations", "PW Traffic", "Obscene PW Traffic",
        "PW Neighborhood Traffic Calming", "Neighborhood Traffic Calming", "Speeding Issue(s)",
        "Bridge Issue", "Report Bridge Flooding", "Weather Event Damage to ROW Infrastructure",
        "Report Snow on Bridge or Viaduct", "Sweeper", "Sweeper Request", "Seweeper Issue",
        "ROW Bike Lane ; on-road or cycle tracks Issue"
    ],
    "Obstruction & Hazards": [
        "Basketball Hoop in RoW", "Basketball Hoop in Street", "Right of Way Issue",
        "Sign Hazards", "Sign Maintenance", "Sign Issue", "Down Wire(s)"
    ],
    "Tree Maintenance": [
        "Tree Removal", "Tree Removal (Req_SERV)", "Tree Trimming Request",
        "Fallen Tree Blocking RoW", "Tree Other", "Fallen Tree Inspection",
        "Tree Removal Quality Issue (Req_serv)", "Tree Removal Challenge", "Stump Removal",
        "Tree Planting Request", "Tree Removal per Inspector", "Tree Pruning Request",
        "Tree Pruning Private Property", "Tree Planting Quality Issue",
        "Stump Removal Quality Issue", "Tree Trimming Quality Issue", "City Park Tree Issue",
        "Fallen Tree, split tree, hanging limb", "Fallen Tree Inspection on Private Property"
    ],
    "Parks & Recreation": [
        "City Parks", "City Parks Issue", "Parks City", "Olmsted Parks", "Olmsted Parks Issue",
        "Parks Olmsted", "RalphWilson Park Construction", "Ralph Wilson Park Issue",
        "Pools and Splashpads", "Pools and Splashpads Issue", "Recreation Center",
        "Recreation Center Issue", "Youth Bureau Issue", "Buffalo Place Park Issue",
        "Naval Park Issue", "Erie Basin Marina Issue",
        "Shoreline Trail, North Buffalo Rails to Trails, Jesse Kregal Pathway Issue",
        "Circles Medians Triangles Issues (Contractor)", "Obscene Parks City",
        "Obscene Parks Olmsted", "Parks Buildings Maintenance",
        "Tifft Nature Preserve Issue  (Buffalo Museum of Science)",
        "Pat Sole Park (Peace Bridge Authority)", "Ice Rink Issue"
    ],
    "Water Services": [
        "Water Issue", "Water_Billing_Meter", "Buffalo Water Service Request",
        "Buffalo Water Service Issue", "Buffalo Water Billing Request",
        "Buffalo Water Testing Request", "Water Tested"
    ],
    "Drainage & Sewers": [
        "Sewer", "Sewer Issue", "Report Flooding", "Street Flooding", "Basement Flooding",
        "Basement Flooding Issue", "PW Missing Manhole Cover"
    ],
    "Violations & Inspections": [
        "Housing Violations", "Open311 Housing", "Rental Registration",
        "Healthy Homes / PRI Inspection", "Housing or Building Violations(Exterior)",
        "Housing or Building Violations(Interior)", "Electrical Issue",
        "Electrical Violation (Interior)", "Electrical Violation (Exterior)",
        "Heating or A/C Issues(Exterior)", "Heating or A/C Issues(Interior)",
        "Property Issue(s)  (Quality of Life Issue)", "Short Term Rental Issue",
        "Zoning Board of Appeals Concern", "Lead Paint Inspection", "Building Maintenance",
        "License Concern", "Rodents", "Rodent Control Issue"
    ],
    "Vacant & Abandoned Properties": [
        "PW Vacant Lot", "Vacant Lot Cutting", "Inrem Real Estate", "Real Estate Issue",
        "Boarding request", "Board Up request", "Abandoned Property",
        "BPD Request Board Up/Cleanup Task, For Impact Team"
    ],
    "Graffiti & Obscenity": [
        "Open311 Graffiti", "Graffiti issue", "Graffiti Private Property", "Obscene City Property",
        "Obscene Parks City", "Obscene Private Property", "Obscene Other",
        "Graffiti, City Property or Right of Way (Impact Team)"
    ],
    "Parking Enforcement & Rules": [
        "Parking Issues", "General Parking Issue(s)", "Illegal Parking (Quality of Life Issue)",
        "Unlicensed Street Vendor", "Parking Pay Station Issue(s)", "Parking Mobile App Issue(s)",
        "Parking Single Meter Issue(s)"
    ],
    "Meters & Apps": [
        "User Fee", "Public Works User Fee Issue", "PVB Mobile App Issue", "PVB Mobile App Ticket",
        "PVB Single Meter", "PVB Pay Station"
    ],
    "Abandoned Vehicles": [
        "Abandoned Vehicles", "Abandoned Vehicle Inspection",
        "Privately Owned Property, Abandoned Vehicle", "Unregistered Vehicle",
        "Abandoned Vehicles (Parking Dept)", "Vehicle Immobilized in Street (Parking Dept)"
    ],
    "Animal & Wildlife Control": [
        "Animals", "Dead Animal Removal", "Dead Animal Removal Request", "Dog License Issue",
        "Dog Animal Control Issue", "Wildlife Control Issue",
        "Bees and Hornets Animal Control Issue", "Personal Wildlife Trap Report", "Pest",
        "Pest_Private Trap", "Chicken Coop", "Chicken Issue", "Dog Licensing Issue",
        "Livestock Issue"
    ],
    "Nuisance & Quality of Life": [
        "Excessive Noise", "Noise Nuisance (Loud Music)", "Loitering", "Panhandling",
        "Homeless Concern (Quality of Life Issue)", "Juvenile / Youth Concern",
        "Quality of Life Issue", "Quality of Life Issue (Other)", "Good Neighbor",
        "Sneakers Hanging", "ATV and or Dirt Bike", "Unlicensed Business"
    ],
    "Fire Safety & Police": [
        "Fire", "BFD Fire Prevention", "Buffalo Fire Prevention Request", "General Fire Issue",
        "Police Issue", "Police Issue (Other)", "Public Safety Support - (BFD)"
    ],
    "Snow Management": [
        "Street Snow Plowing Issue", "Street Snow Plowing", "Street Snow Plowing Request",
        "Street Salting", "Street Salting Issue", "Street Salting Request", "QRT Snow Removal",
        "Snow Removal", "Snow Removal Inspection", "Sidewalk Snow Removal Inspection",
        "Sidewalk Snow/Ice Removal Inspection", "Snow Removal Bus Stop/Shelter",
        "Damage from Snow Removal", "Vehicle Blocking Snow Plow", "Snow Removal Concern",
        "Snow-Bank Removal", "BFD Snow on Hydrant", "Buffalo Fire Department Snow on Hydrant"
    ],
    "Administrative & Records": [
        "FOIL Records EDPIS", "FOIL Records Citizens Services", "FOIL Records Board of Ethics",
        "City Clerk Issue", "General City Clerk Issue", "Taxation Issue", "Assessment Issue",
        "2020 Reassessment", "Compensation & Benefits", "New Americans Request"
    ],
    "Internal & Operations": [
        "BMHA Issue", "Pick and Pay", "Open311 APP Issues",
        "Report Technical Issue for Buff311 App", "Telecommunications",
        "General Impact Team Request", "Johnnie B Wiley Issue (BPS)", "Schools",
        "Save Our Streets Program", "Other Adjudication Issue",
        "Outer Harbor Parkway (Empire State Development Corp)", "CBO", "Fair Housing Issue",
        "FairHsg Other", "Security Deposit", "Union Ship Canal Issue (BUDC)",
        "DPIS Department Operational Complaint", "Obscene Schools", "DPIS Personnel Complaint"
    ],
}

# same department rename as the notebooks so old + new system names line up
deptMap = {
    "Mayor's Office": "Office of the Mayor",
    "Parking": "Parking Department",
    "Dept of Parking": "Parking Department",
    "Dept of Public Works": "Public Works, Parks, & Streets Department",
    "Public Works, Parks & Streets": "Public Works, Parks, & Streets Department",
    "Community Services & Rec. Program.": "Community Service & Recreational Programming",
    "Community Services & Recreational Programming": "Community Service & Recreational Programming",
    "DPIS": "Permit & Inspection Services",
    "Dept of Law": "Law Department",
}

seasons = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring", 5: "Spring",
           6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall", 10: "Fall", 11: "Fall"}


# same as assign_grouping in the notebook, first list that has it wins, else Other
# (Obscene Parks City is in 2 lists, first one is Parks & Recreation same as notebook)
def groupType(typeName):
    for group in typeGroups:
        if typeName in typeGroups[group]:
            return group
    return "Other"


# slowest district median minus fastest district median for each year
# only counts a year if every district has at least 10 closed requests that year,
# otherwise one weird ticket makes a huge fake gap (and old system types dont exist after 2024 anyway)
def makeGap(rows, numDistricts):
    gapList = []
    for year in sorted(rows["openYear"].unique()):
        yearRows = rows[rows["openYear"] == year]
        counts = yearRows.groupby("Council District")["resolutionDays"].count()
        if len(counts) < numDistricts or counts.min() < 10:
            continue
        medians = yearRows.groupby("Council District")["resolutionDays"].median()
        gapList.append({
            "year": int(year),
            "slowest": medians.idxmax(),
            "slowestDays": round(float(medians.max()), 2),
            "fastest": medians.idxmin(),
            "fastestDays": round(float(medians.min()), 2),
            "gapDays": round(float(medians.max() - medians.min()), 2),
        })
    return gapList


print("reading", csvPath)
df = pd.read_csv(csvPath, low_memory=False)
print("rows in csv:", len(df))

# csv is camelCase, notebooks use the old portal names so i rename to those
df = df.rename(columns={"councilDistrict": "Council District", "type": "Type", "department": "Subject"})
df["Open Date"] = pd.to_datetime(df["createdDate"])
df["Closed Date"] = pd.to_datetime(df["closedDate"])

# same row filters as the notebooks (cleaned csv should already pass these but js in case)
df = df[df["Subject"] != "Test"]
df = df[df["Council District"].notna()]
df = df.reset_index(drop=True)
print("rows after filters:", len(df))

# keep the raw name bc the app shows raw types, then do the notebook type cleanup
df["rawType"] = df["Type"]
df["Type"] = df["Type"].str.replace(" (Req_Serv)", "", regex=False)
df["Type"] = df["Type"].apply(groupType)
print("type categories:", df["Type"].nunique())

df["Subject"] = df["Subject"].replace(deptMap)
df["Subject"] = df["Subject"].fillna("Unknown")
print("departments:", df["Subject"].nunique())

# feature stuff from phase2 (same cell in both notebooks)
df["resolutionDays"] = (df["Closed Date"] - df["Open Date"]).dt.total_seconds() / 86400
df["openYear"] = df["Open Date"].dt.year
df["openMonth"] = df["Open Date"].dt.month
df["season"] = df["openMonth"].map(seasons)
df["afterSwitch"] = df["Open Date"] >= "2024-05-11"

# slow = slower than the median for its category, median is over all closed rows b4 the split like the notebook
typeMedianCol = df.groupby("Type")["resolutionDays"].transform("median")
df["isSlow"] = (df["resolutionDays"] > typeMedianCol).where(df["resolutionDays"].notna())

print("closed rows:", df["resolutionDays"].notna().sum())
print("negative durations (closed b4 opened??):", (df["resolutionDays"] < 0).sum())
print("share slow:", round(df["isSlow"].mean(), 3))


# ---------- model 1: linear regression on log days (phase2_A) ----------
# notebook used get_dummies with drop_first, here the onehot lives inside the pipeline so the app
# can js hand it raw values. no drop_first but predictions come out the same since theres an intercept
lrDf = df[df["resolutionDays"].notna()].copy()
linX = pd.DataFrame({
    "Council District": lrDf["Council District"],
    "Type": lrDf["Type"],
    "openMonth": lrDf["openMonth"].astype(str),
    "afterSwitch": lrDf["afterSwitch"].astype(int),
})
linY = lrDf["resolutionDays"]

linXTrain, linXTest, linYTrain, linYTest = train_test_split(linX, linY, test_size=0.2, random_state=42)

linPrep = ColumnTransformer([
    ("oneHot", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["Council District", "Type", "openMonth"]),
], remainder="passthrough")
linearModel = Pipeline([("prep", linPrep), ("model", LinearRegression())])

print("\ntraining linear model on", len(linXTrain), "rows...")
linearModel.fit(linXTrain, np.log1p(linYTrain))
logPred = linearModel.predict(linXTest)
linR2Log = r2_score(np.log1p(linYTest), logPred)
linR2Days = r2_score(linYTest, np.expm1(logPred))
print("linear features:", len(linearModel.named_steps["prep"].get_feature_names_out()))
print("linear R2 (log days):", round(linR2Log, 3), "  (phase 2 got 0.29)")
print("linear R2 (days):", round(linR2Days, 3), "  (phase 2 got 0.028)")


# ---------- model 2: random forest slow or not (phase2_C final model) ----------
rfDf = df[df["isOpen"] == False].copy()
rfX = pd.DataFrame({
    "Council District": rfDf["Council District"],
    "Type": rfDf["Type"],
    "Subject": rfDf["Subject"],
    "season": rfDf["season"],
    "openYear": rfDf["openYear"].astype(str),
    "openMonth": rfDf["openMonth"].astype(str),
    "afterSwitch": rfDf["afterSwitch"].astype(int),
})
rfY = rfDf["isSlow"].astype(int)

rfXTrain, rfXTest, rfYTrain, rfYTest = train_test_split(rfX, rfY, test_size=0.2, random_state=0, stratify=rfY)

rfPrep = ColumnTransformer([
    ("oneHot", OneHotEncoder(handle_unknown="ignore", sparse_output=False),
     ["Council District", "Type", "Subject", "season", "openYear", "openMonth"]),
], remainder="passthrough")
forestModel = Pipeline([
    ("prep", rfPrep),
    ("model", RandomForestClassifier(n_estimators=100, max_depth=20, n_jobs=-1, random_state=0)),
])

print("\ntraining random forest on", len(rfXTrain), "rows... (takes a min)")
forestModel.fit(rfXTrain, rfYTrain)
rfAcc = accuracy_score(rfYTest, forestModel.predict(rfXTest))
print("forest features:", len(forestModel.named_steps["prep"].get_feature_names_out()))
print("forest accuracy:", round(rfAcc, 3), "  (phase 2 got 0.66)")


# ---------- save models ----------
linPath = os.path.join(modelDir, "linearModel.joblib")
rfPath = os.path.join(modelDir, "forestModel.joblib")
joblib.dump(linearModel, linPath, compress=3)
joblib.dump(forestModel, rfPath, compress=3)
print("\nsaved", linPath, round(os.path.getsize(linPath) / 1e6, 2), "MB")
print("saved", rfPath, round(os.path.getsize(rfPath) / 1e6, 2), "MB")


# ---------- appData.json, all the lookup tables the app needs ----------
districts = sorted(df["Council District"].unique().tolist())
topTypes = df["rawType"].value_counts().head(25).index.tolist()
closed = df[df["resolutionDays"].notna()]

typeDept = {}
typeGroup = {}
typeMedian = {}
for t in topTypes:
    tRows = df[df["rawType"] == t]
    # most common department for that type, already renamed so it matches what the forest saw
    typeDept[t] = tRows["Subject"].value_counts().idxmax()
    typeGroup[t] = tRows["Type"].iloc[0]
    typeMedian[t] = round(float(closed[closed["rawType"] == t]["resolutionDays"].median()), 2)

# the models only know the 25 categories not raw types, so the app also needs the category median
# (thats the line isSlow is measured against, not the raw type median)
categoryMedian = {}
groupMedians = closed.groupby("Type")["resolutionDays"].median()
for g in groupMedians.index:
    categoryMedian[g] = round(float(groupMedians[g]), 2)

# median days per district, for each type plus everything together
byDistrict = {}
gapByYear = {}
numDistricts = len(districts)
for t in ["All requests"] + topTypes:
    if t == "All requests":
        tRows = closed
    else:
        tRows = closed[closed["rawType"] == t]
    medians = tRows.groupby("Council District")["resolutionDays"].median()
    byDistrict[t] = {}
    for d in medians.index:
        byDistrict[t][d] = round(float(medians[d]), 2)
    gapByYear[t] = makeGap(tRows, numDistricts)

appData = {
    "districts": districts,
    "types": topTypes,
    "typeDept": typeDept,
    "typeGroup": typeGroup,
    "typeMedian": typeMedian,
    "categoryMedian": categoryMedian,
    "byDistrict": byDistrict,
    "gapByYear": gapByYear,
    "rowCounts": {
        "csvRows": int(len(df)),
        "closedRows": int(len(closed)),
        "linearTrain": int(len(linXTrain)),
        "linearTest": int(len(linXTest)),
        "forestTrain": int(len(rfXTrain)),
        "forestTest": int(len(rfXTest)),
    },
    "scores": {
        "linearR2Log": round(float(linR2Log), 3),
        "linearR2Days": round(float(linR2Days), 3),
        "forestAccuracy": round(float(rfAcc), 3),
    },
}

# allow_nan=False so it crashes here instead of writing NaN, which breaks JSON.parse in the browser
dataPath = os.path.join(modelDir, "appData.json")
with open(dataPath, "w") as f:
    json.dump(appData, f, indent=2, allow_nan=False)
print("saved", dataPath)
print("gg!")
