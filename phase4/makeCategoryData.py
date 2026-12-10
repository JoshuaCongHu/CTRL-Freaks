# makeCategoryData.py
# writes models/categoryData.json, the per category stuff the web page needs that appData.json doesnt have
# (appData.json is keyed by raw request type, but the page + models work on the 25 categories)
# reads the cleaned csv, never trains and never touches the .joblib files
# run:  python makeCategoryData.py            (uses ../data/cleaned_311.csv)
#       python makeCategoryData.py some.csv   (any other cleaned csv, run it right after trainModels.py)
#
# no model stuff in here bc app.py runs the models live. i didnt import trainModels.py bc it
# trains + saves the second u import it, so the lists below r copied from there, keep them in sync

import sys
import os
import json

import pandas as pd


scriptDir = os.path.dirname(os.path.abspath(__file__))
csvPath = os.path.join(scriptDir, "..", "data", "cleaned_311.csv")
if len(sys.argv) > 1:
    csvPath = sys.argv[1]
modelDir = os.path.join(scriptDir, "models")
outPath = os.path.join(modelDir, "categoryData.json")

# if a category barely shows up after the may 2024 switch the forest never really saw it w afterSwitch=1,
# so its slow chance is kinda made up. 100 post switch tickets felt like a fair line (admin & records only has 10)
minRecentRows = 100


# ---------- copied from trainModels.py ----------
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

def groupType(typeName):
    for group in typeGroups:
        if typeName in typeGroups[group]:
            return group
    return "Other"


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
            "gapDays": round(float(medians.max() - medians.min()), 2),
        })
    return gapList
# ---------- end of copied stuff ----------


# what people actually see in the dropdown. the model names r kinda office-speak so i made plain ones
# (rodents live inside violations & inspections in the og lists, pests are under animals)
plainLabels = {
    "Violations & Inspections": "Housing & building violations",
    "Roads & Potholes": "Potholes & road repair",
    "Lighting & Signals": "Streetlights & signals",
    "Snow Management": "Snow plowing & salting",
    "Regular & Bulk Collection": "Missed garbage & bulk pickup",
    "Totes & Bins": "Garbage & recycling totes",
    "Illegal Dumping & Debris": "Illegal dumping",
    "Sidewalks & Curbs": "Sidewalks & curbs",
    "Traffic & Lines": "Lane lines & street sweeping",
    "Obstruction & Hazards": "Signs, wires & road hazards",
    "Tree Maintenance": "Trees",
    "Parks & Recreation": "Parks & rec centers",
    "Water Services": "Water service & billing",
    "Drainage & Sewers": "Sewers & flooding",
    "Vacant & Abandoned Properties": "Vacant lots & empty houses",
    "Graffiti & Obscenity": "Graffiti",
    "Parking Enforcement & Rules": "Parking problems",
    "Meters & Apps": "Parking meters & pay apps",
    "Abandoned Vehicles": "Abandoned cars",
    "Animal & Wildlife Control": "Animals, pests & wildlife",
    "Nuisance & Quality of Life": "Noise & nuisances",
    "Fire Safety & Police": "Police & fire issues",
    "Administrative & Records": "City records & taxes",
    "Internal & Operations": "Housing authority & schools",
    "Other": "Something else",
}


print("reading", csvPath)
df = pd.read_csv(csvPath, low_memory=False)
# same cleanup steps as trainModels.py so the categories + medians line up w what the models saw
df = df.rename(columns={"councilDistrict": "Council District", "type": "Type", "department": "Subject"})
df["Open Date"] = pd.to_datetime(df["createdDate"])
df["Closed Date"] = pd.to_datetime(df["closedDate"])
df = df[df["Subject"] != "Test"]
df = df[df["Council District"].notna()]
df = df.reset_index(drop=True)
df["Type"] = df["Type"].str.replace(" (Req_Serv)", "", regex=False)
df["Type"] = df["Type"].apply(groupType)
df["Subject"] = df["Subject"].replace(deptMap)
df["Subject"] = df["Subject"].fillna("Unknown")
df["resolutionDays"] = (df["Closed Date"] - df["Open Date"]).dt.total_seconds() / 86400
df["openYear"] = df["Open Date"].dt.year
df["afterSwitch"] = df["Open Date"] >= "2024-05-11"
closed = df[df["resolutionDays"].notna()]

districts = sorted(df["Council District"].unique().tolist())

# biggest categories first, the page sorts them by label anyway
categories = df["Type"].value_counts().index.tolist()
print("categories:", len(categories))


# the forest wants a department too. the most common dept overall is wrong for some categories
# (lighting is "Utilities" which only exists in the old system) and we predict a 2026 ticket,
# so i use the most common dept AFTER the switch instead (national grid for streetlights)
def pickDept(cat):
    recent = df[(df["Type"] == cat) & (df["afterSwitch"])]
    if len(recent) > 0:
        return recent["Subject"].value_counts().idxmax(), len(recent)
    allRows = df[df["Type"] == cat]
    return allRows["Subject"].value_counts().idxmax(), 0


cats = {}
for cat in categories:
    catRows = closed[closed["Type"] == cat]
    dept, recentCount = pickDept(cat)

    pastMedians = {}
    medians = catRows.groupby("Council District")["resolutionDays"].median()
    for d in medians.index:
        pastMedians[d] = round(float(medians[d]), 2)

    gaps = {}
    for g in makeGap(catRows, len(districts)):
        gaps[str(g["year"])] = g["gapDays"]

    cats[cat] = {
        "label": plainLabels.get(cat, cat),
        "median": round(float(catRows["resolutionDays"].median()), 2),
        "pastMedians": pastMedians,
        "gapByYear": gaps,
        "dept": dept,
        "recentRows": int(recentCount),
        "slowReliable": recentCount >= minRecentRows,
    }
    if len(pastMedians) != len(districts):
        print("WARNING:", cat, "is missing past medians for some districts")

# "All requests" is only for the year chart, theres no model for it
allGaps = {}
for g in makeGap(closed, len(districts)):
    allGaps[str(g["year"])] = g["gapDays"]

roads = cats["Roads & Potholes"]["pastMedians"]
print("roads max/min past median:", round(max(roads.values()) / min(roads.values()), 2), "(page says barely matters if under 1.5x or under a day apart)")

categoryData = {
    "districts": districts,
    "categories": categories,
    "cats": cats,
    "allRequestsGap": allGaps,
    "closedRows": int(len(closed)),
}

# allow_nan=False so it crashes here instead of writing NaN, which breaks JSON.parse in the browser
with open(outPath, "w") as f:
    json.dump(categoryData, f, indent=2, allow_nan=False)
print("wrote", outPath, round(os.path.getsize(outPath) / 1000, 1), "KB")
print("gg!")
