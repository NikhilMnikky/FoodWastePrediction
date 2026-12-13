from flask import Flask, request, jsonify, make_response
from flask_cors import CORS
from bson import ObjectId
from datetime import datetime, timezone
from functools import wraps
from db import get_db
from ai import predict_surplus, explain_surplus
import csv, io, math

app = Flask(__name__)
CORS(app, origins=["http://localhost:5173"])
db = get_db()

def serialise(doc):
    if not doc: return doc
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    return doc

def user_from_request():
    email = request.headers.get("X-User-Email")
    if not email: return None
    return db.users.find_one({"email": email})

def require_user(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = user_from_request()
            if not user: return jsonify({"error":"Please sign in."}), 401
            if roles and user.get("role") not in roles: return jsonify({"error":"You do not have permission for this action."}), 403
            return fn(user, *args, **kwargs)
        return wrapper
    return decorator

@app.get("/api/health")
def health():
    try:
        db.command("ping")
        return jsonify({"status":"ok","database":"connected","app":"AI-FWIR"})
    except Exception as e:
        return jsonify({"status":"error","database":"unavailable","message":str(e)}), 503

@app.post("/api/login")
def login():
    data = request.get_json() or {}
    user = db.users.find_one({"email":data.get("email","").lower().strip(),"password":data.get("password","")})
    if not user: return jsonify({"error":"Invalid email or password."}), 401
    return jsonify({"user":{"name":user["name"],"email":user["email"],"role":user["role"],"organisation":user.get("organisation",""),"location":user.get("location",{})}})

@app.get("/api/users")
@require_user("admin")
def users(current):
    return jsonify([{"name":u["name"],"email":u["email"],"role":u["role"],"organisation":u.get("organisation","")} for u in db.users.find({},{"password":0})])

@app.get("/api/donations")
@require_user()
def donations(current):
    query = {}
    if current["role"] == "donor": query["donorEmail"] = current["email"]
    if current["role"] == "ngo": query["status"] = {"$in":["available","reserved","picked_up","delivered"]}
    docs = list(db.donations.find(query).sort("createdAt",-1))
    return jsonify([serialise(d) for d in docs])

@app.post("/api/donations")
@require_user("donor","admin")
def create_donation(current):
    data = request.get_json() or {}
    required = ["foodName","category","quantityKg","availableUntil","storage"]
    missing = [k for k in required if not data.get(k)]
    if missing: return jsonify({"error":"Missing fields: "+", ".join(missing)}), 400
    try:
        qty = float(data["quantityKg"])
        expiry = datetime.fromisoformat(data["availableUntil"].replace("Z","+00:00"))
        if qty <= 0: raise ValueError()
    except Exception:
        return jsonify({"error":"Enter a valid positive quantity and availability date/time."}), 400
    doc = {
      "donorEmail":current["email"],"donorName":current.get("organisation",current["name"]),
      "foodName":data["foodName"],"category":data["category"],"quantityKg":qty,
      "availableUntil":expiry.isoformat(),"storage":data["storage"],"allergens":data.get("allergens",[]),
      "notes":data.get("notes",""),"status":"available",
      "location":data.get("location",current.get("location",{})),
      "createdAt":datetime.now(timezone.utc).isoformat()
    }
    result = db.donations.insert_one(doc)
    doc["_id"] = result.inserted_id
    return jsonify(serialise(doc)), 201

@app.patch("/api/donations/<donation_id>/status")
@require_user("admin","donor","volunteer","ngo")
def update_status(current, donation_id):
    data = request.get_json() or {}
    status = data.get("status")
    allowed = ["available","reserved","picked_up","delivered","cancelled"]
    if status not in allowed: return jsonify({"error":"Invalid status."}), 400
    try: oid = ObjectId(donation_id)
    except: return jsonify({"error":"Invalid donation ID."}), 400
    donation = db.donations.find_one({"_id":oid})
    if not donation: return jsonify({"error":"Donation not found."}), 404
    if current["role"] == "donor" and donation["donorEmail"] != current["email"]:
        return jsonify({"error":"You can only update your own donations."}), 403
    db.donations.update_one({"_id":oid},{"$set":{"status":status,"updatedAt":datetime.now(timezone.utc).isoformat()}})
    return jsonify({"success":True,"status":status})

@app.get("/api/requests")
@require_user()
def get_requests(current):
    query = {"ngoEmail":current["email"]} if current["role"] == "ngo" else {}
    return jsonify([serialise(x) for x in db.requests.find(query).sort("createdAt",-1)])

@app.post("/api/requests")
@require_user("ngo","admin")
def create_request(current):
    data = request.get_json() or {}
    try:
        qty = float(data.get("quantityKg",0))
        if qty <= 0: raise ValueError()
    except: return jsonify({"error":"Enter a valid positive quantity."}), 400
    doc = {"ngoEmail":current["email"],"ngoName":current.get("organisation",current["name"]),
           "category":data.get("category","Any"),"quantityKg":qty,
           "neededBy":data.get("neededBy",""),"peopleServed":int(data.get("peopleServed",0) or 0),
           "notes":data.get("notes",""),"status":"open","location":data.get("location",current.get("location",{})),
           "createdAt":datetime.now(timezone.utc).isoformat()}
    res=db.requests.insert_one(doc); doc["_id"]=res.inserted_id
    return jsonify(serialise(doc)),201

def distance_km(a,b):
    try:
        lat1,lon1=float(a["lat"]),float(a["lng"]); lat2,lon2=float(b["lat"]),float(b["lng"])
        r=6371
        p1,p2=math.radians(lat1),math.radians(lat2)
        dp=math.radians(lat2-lat1); dl=math.radians(lon2-lon1)
        h=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
        return round(2*r*math.asin(math.sqrt(h)),1)
    except: return None

@app.get("/api/matches")
@require_user()
def matches(current):
    donations=list(db.donations.find({"status":"available"}))
    requests=list(db.requests.find({"status":"open"}))
    output=[]
    for d in donations:
        for r in requests:
            category_match = r.get("category") in ["Any",d.get("category")]
            if not category_match: continue
            qty_fit = min(float(d.get("quantityKg",0)),float(r.get("quantityKg",0)))
            if qty_fit <= 0: continue
            dist=distance_km(d.get("location",{}),r.get("location",{}))
            expiry=d.get("availableUntil","")
            try:
                hours=(datetime.fromisoformat(expiry.replace("Z","+00:00"))-datetime.now(timezone.utc)).total_seconds()/3600
            except: hours=24
            urgency=max(0,min(1,1-hours/24))
            qty_ratio=min(float(d["quantityKg"]),float(r["quantityKg"]))/max(float(d["quantityKg"]),float(r["quantityKg"]))
            proximity=max(0,1-(dist or 25)/50)
            score=round(100*(.40*qty_ratio+.35*urgency+.25*proximity),1)
            reasons=[]
            reasons.append("Food category matches the NGO request.")
            reasons.append(f"{qty_fit:g} kg can be matched against the request.")
            reasons.append(f"Expiry urgency contributes {round(urgency*100)}% to the urgency factor.")
            if dist is not None: reasons.append(f"Estimated straight-line distance is {dist} km; actual road distance may differ.")
            output.append({"donation":serialise(d),"request":serialise(r),"score":score,"matchedKg":qty_fit,"distanceKm":dist,"reasons":reasons})
    output.sort(key=lambda x:x["score"],reverse=True)
    if current["role"]=="donor": output=[x for x in output if x["donation"]["donorEmail"]==current["email"]]
    if current["role"]=="ngo": output=[x for x in output if x["request"]["ngoEmail"]==current["email"]]
    return jsonify(output)

@app.post("/api/ai/predict-surplus")
@require_user("donor","admin")
def ai_predict(current):
    data=request.get_json() or {}
    result=predict_surplus(data)
    result["explanations"]=explain_surplus(data)
    return jsonify(result)

@app.get("/api/dashboard")
@require_user()
def dashboard(current):
    dons=list(db.donations.find({}))
    if current["role"]=="donor": dons=[d for d in dons if d.get("donorEmail")==current["email"]]
    reqs=list(db.requests.find({}))
    if current["role"]=="ngo": reqs=[r for r in reqs if r.get("ngoEmail")==current["email"]]
    total=sum(float(d.get("quantityKg",0)) for d in dons if d.get("status") in ["picked_up","delivered"])
    available=sum(float(d.get("quantityKg",0)) for d in dons if d.get("status")=="available")
    return jsonify({"donations":len(dons),"availableKg":round(available,1),"redistributedKg":round(total,1),
                    "requests":len(reqs),"delivered":sum(1 for d in dons if d.get("status")=="delivered"),
                    "statusCounts":{s:sum(1 for d in dons if d.get("status")==s) for s in ["available","reserved","picked_up","delivered","cancelled"]}})

@app.get("/api/export/donations.csv")
@require_user("admin","donor")
def export_csv(current):
    query={} if current["role"]=="admin" else {"donorEmail":current["email"]}
    docs=list(db.donations.find(query))
    out=io.StringIO(); writer=csv.writer(out)
    writer.writerow(["Food","Category","Quantity kg","Available until","Storage","Status","Donor"])
    for d in docs: writer.writerow([d.get("foodName"),d.get("category"),d.get("quantityKg"),d.get("availableUntil"),d.get("storage"),d.get("status"),d.get("donorName")])
    response=make_response(out.getvalue()); response.headers["Content-Type"]="text/csv"
    response.headers["Content-Disposition"]="attachment; filename=aifwir-donations.csv"
    return response

if __name__=="__main__":
    app.run(debug=True,port=5000)
