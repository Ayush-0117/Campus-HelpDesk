MATCH_VERSION = "match-v1"
MATCH_WEIGHTS = {"text": 0.50, "category": 0.15, "subcategory": 0.15, "location": 0.10, "time": 0.10}

PRIORITY_VERSION = "priority-v2"
PRIORITY_WEIGHTS = {"severity": 0.30, "criticality": 0.25, "impact": 0.25, "urgency": 0.10, "age": 0.10}
SEVERITY = {"minor": 20, "degraded": 50, "blocked": 80, "outage": 100}
SERVICES = {"ordinary": 30, "shared_lab": 60, "campus_identity": 100, "live_exam": 100}
URGENCY = {"routine": 20, "day": 60, "active": 100}
BANDS = ("Low", "Medium", "High", "Urgent")


def service_for(category, subtype):
    if category == "Accounts & Access":
        return "campus_identity"
    return {"Examination portal": "live_exam", "Lab workstation": "shared_lab",
            "Lab applications": "shared_lab", "Shared services": "shared_lab"}.get(subtype, "")
