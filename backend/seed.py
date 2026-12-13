from datetime import datetime, timedelta, timezone
from db import get_db
from ai import train_model

db = get_db()
db.users.delete_many({})
db.donations.delete_many({})
db.requests.delete_many({})

users = [
 {"name":"AI-FWIR Admin","email":"admin@aifwir.local","role":"admin","organisation":"Platform"},
 {"name":"Green Basket Supermarket","email":"donor@aifwir.local","role":"donor","organisation":"Green Basket Supermarket","location":{"city":"Bengaluru","lat":12.9716,"lng":77.5946}},
 {"name":"Hope Community Kitchen","email":"ngo@aifwir.local","role":"ngo","organisation":"Hope Community Kitchen","location":{"city":"Bengaluru","lat":12.9352,"lng":77.6245}},
 {"name":"Volunteer One","email":"volunteer@aifwir.local","role":"volunteer","organisation":"Community Volunteers","location":{"city":"Bengaluru","lat":12.9600,"lng":77.6100}}
]
for u in users: u["password"]="demo123"
db.users.insert_many(users)

now = datetime.now(timezone.utc)
donations = [
 {"donorEmail":"donor@aifwir.local","donorName":"Green Basket Supermarket","foodName":"Fresh vegetables","category":"Produce","quantityKg":35,"availableUntil":(now+timedelta(hours=8)).isoformat(),"storage":"Refrigerated","allergens":[],"notes":"Washed vegetables, kept chilled.","status":"available","location":{"city":"Bengaluru","lat":12.9716,"lng":77.5946},"createdAt":now.isoformat()},
 {"donorEmail":"donor@aifwir.local","donorName":"Green Basket Supermarket","foodName":"Bread and bakery items","category":"Bakery","quantityKg":18,"availableUntil":(now+timedelta(hours=5)).isoformat(),"storage":"Room temperature, covered","allergens":["gluten"],"notes":"Packed today; inspect before acceptance.","status":"available","location":{"city":"Bengaluru","lat":12.9716,"lng":77.5946},"createdAt":now.isoformat()},
 {"donorEmail":"donor@aifwir.local","donorName":"Green Basket Supermarket","foodName":"Packaged dairy products","category":"Dairy","quantityKg":12,"availableUntil":(now+timedelta(hours=3)).isoformat(),"storage":"Refrigerated","allergens":["milk"],"notes":"Cold-chain maintained; verify labels and use-by dates.","status":"available","location":{"city":"Bengaluru","lat":12.9716,"lng":77.5946},"createdAt":now.isoformat()}
]
db.donations.insert_many(donations)
requests = [
 {"ngoEmail":"ngo@aifwir.local","ngoName":"Hope Community Kitchen","category":"Produce","quantityKg":25,"neededBy":(now+timedelta(hours=6)).isoformat(),"peopleServed":80,"notes":"Fresh vegetables for evening meal.","status":"open","location":{"city":"Bengaluru","lat":12.9352,"lng":77.6245},"createdAt":now.isoformat()},
 {"ngoEmail":"ngo@aifwir.local","ngoName":"Hope Community Kitchen","category":"Bakery","quantityKg":10,"neededBy":(now+timedelta(hours=4)).isoformat(),"peopleServed":50,"notes":"Bread for distribution.","status":"open","location":{"city":"Bengaluru","lat":12.9352,"lng":77.6245},"createdAt":now.isoformat()}
]
db.requests.insert_many(requests)
try:
    mae = train_model()
    print("ML model trained. Validation MAE:", round(mae, 2))
except Exception as e:
    print("Model training skipped:", e)
print("Seed complete. Demo password: demo123")
