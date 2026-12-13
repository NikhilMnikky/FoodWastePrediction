# AI-FWIR — Food Waste Prediction & Intelligent Redistribution

A complete software-only MVP for coordinating surplus-food donations between food businesses and recipient organisations.

## Stack
- Frontend: React + Vite
- Backend: Python Flask REST API
- Database: MongoDB (PyMongo)
- ML: scikit-learn RandomForestRegressor (demo-ready training on seeded operational records)
- Maps: OpenStreetMap links (no API key required)

## Features
- Role-based demo login: Admin, Donor, NGO, Volunteer
- Donation creation and tracking
- NGO food requests
- AI surplus quantity estimate (trained model, with transparent fallback)
- Matching recommendations using urgency, quantity fit, distance and expiry
- Donation status workflow: available → reserved → picked_up → delivered
- Impact dashboard and CSV export
- SHAP-style transparent feature reasons (rule-based explanation for matching; model feature importances for prediction)
- Seed data for local demonstration

## Run locally

### 1. Requirements
- Python 3.10+
- Node.js 18+
- MongoDB Community Server or MongoDB Atlas connection string

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
python seed.py
python app.py
```
Backend runs at http://127.0.0.1:5000

### 3. Frontend (new terminal)
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

## Demo accounts
Password for all seeded accounts: `demo123`
- admin@aifwir.local
- donor@aifwir.local
- ngo@aifwir.local
- volunteer@aifwir.local

The app includes a demo-login selector, so you can choose a role without typing credentials.

## Important real-world limitations
This is a working MVP, not a certified food-safety or logistics system. Do not distribute food based solely on an AI score. Donors and recipients must verify food type, storage temperature, handling, allergens, expiry/use-by date and applicable local regulations. Demo seed records are fictional. Replace them with verified partner data before a live pilot.
