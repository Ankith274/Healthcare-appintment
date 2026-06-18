# Smart Healthcare Appointment No-Show Prediction & Hospital Resource Optimization

A real-world, end-to-end Data Science + Machine Learning + Deep Learning + MLOps project suitable for a BCA/MCA final-year project or a professional data science portfolio.

This intelligent healthcare system predicts appointment no-shows, optimizes doctor scheduling dynamically to prevent idle slots, forecasts ICU/general bed capacity, and explains AI predictions to medical practitioners using Explainable AI (XAI) feature contributions.

---

## 🌟 Key Features

1. **AI-Based No-Show Risk Predictor**: Evaluates patient age, booking delays (waiting days), historical cancellations, weather, distance to hospital, and traffic levels using a **Random Forest Classifier** to output show/no-show probabilities and risk tags.
2. **Explainable AI (XAI)**: Renders feature impact charts (simulating SHAP values) showing exactly *why* a patient is flagged as high-risk, enabling doctors to understand the underlying prediction factors.
3. **Smart Reminder Engine**: Generates personalized reminder texts based on patient profiles, prompting manual calls/WhatsApp alerts for high-risk profiles and standard emails for low-risk ones.
4. **Dynamic Doctor Schedule Optimizer**: Identifies high-risk slots on a doctor's schedule, suggests double-booking standby/walk-in patients, and calculates recovered revenue and reduced doctor idle time.
5. **Hospital Resource Workload Forecaster**: Integrates 7-day predictive workload analytics for general bed count, ICU occupancy, and nursing/medical staff requirements using simulated time-series algorithms.
6. **AI Speech Assistant & Chatbot**: Provides an interactive conversation interface allowing users to query patient wait times, check no-show policies, or simulate bookings using text or voice synthesis.

---

## 🛠️ Technology Stack

- **Backend Framework**: Python, Flask (RESTful APIs)
- **Data Science & ML**: Pandas, NumPy, Scikit-learn, Joblib
- **Database Engine**: SQLite (SQL query-driven analytics)
- **Frontend Interface**: HTML5, Vanilla CSS3 (Custom Glassmorphism, animations, responsive grid), Vanilla JavaScript (Tab management, dynamic UI states)
- **Charts & Visualizations**: Chart.js (Real-time analytics graphs)
- **Speech Engine**: Web Speech Synthesis API

---

## 📁 Project Structure

```
Healthcare Appointment/
│
├── static/
│   ├── index.html         # Main dashboard markup
│   ├── style.css          # Premium glassmorphic stylesheet
│   └── app.js             # API communications & Chart.js rendering
│
├── models/                # Trained ML classifiers & scalers (.joblib)
├── requirements.txt       # Python project dependencies
├── ml_engine.py           # Database creation, mock generator & ML training
├── app.py                 # Flask server & backend API endpoints
├── run.py                 # Application bootstrap & runner
└── README.md              # Project documentation
```

---

## 🛢️ SQLite Database Schema

The system initializes a lightweight SQLite database (`hospital.db`) with three relational tables:
- **`patients`**: Stores patient profile fields including age, gender, medical history (diabetes, hypertension, heart disease, pregnancy), and calculated reliability scores.
- **`doctors`**: Tracks doctor names, specialties, experience, and patient consultation speeds.
- **`appointments`**: Logs booking dates, appointment times, waiting delays, consultation types, weather conditions, distance, and final attendance status (`Show`, `No-Show`, `Cancelled`).

---

## 🚀 How to Run the Project

### 1. Clone the repository and navigate to the project directory:
```bash
cd "Healthcare Appointment"
```

### 2. Install Python dependencies:
Make sure you have Python installed, then run:
```bash
py -m pip install -r requirements.txt
```

### 3. Run the bootstrap launcher:
```bash
py run.py
```

This bootstrap script will:
- Initialize the SQLite database.
- Seed the database with 1,500+ realistic appointment records.
- Train the `RandomForestClassifier` (No-show prediction) and `RandomForestRegressor` (Queue delay prediction).
- Launch the Flask local server at `http://127.0.0.1:5000`.

### 4. Open the interface:
Open `http://127.0.0.1:5000` in any modern web browser to access the interactive dashboard.
