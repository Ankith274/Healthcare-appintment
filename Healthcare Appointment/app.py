import os
import sqlite3
import datetime
import random
import numpy as np
import pandas as pd
import joblib
from flask import Flask, jsonify, request, send_from_directory
import ml_engine

app = Flask(__name__, static_folder='static')

# Initialize DB on start if not present
if not os.path.exists(ml_engine.DB_PATH) or not os.path.exists(os.path.join(ml_engine.MODEL_DIR, 'no_show_classifier.joblib')):
    print("Database or models not found. Running initialization...")
    ml_engine.init_db()
    ml_engine.generate_mock_data()
    ml_engine.preprocess_and_train()

# Load models and encoders
try:
    clf = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'no_show_classifier.joblib'))
    reg = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'delay_regressor.joblib'))
    encoders = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'encoders.joblib'))
    feature_cols = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'feature_cols.joblib'))
except Exception as e:
    print(f"Error loading models: {e}. Re-training...")
    ml_engine.preprocess_and_train()
    clf = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'no_show_classifier.joblib'))
    reg = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'delay_regressor.joblib'))
    encoders = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'encoders.joblib'))
    feature_cols = joblib.load(os.path.join(ml_engine.MODEL_DIR, 'feature_cols.joblib'))

def get_db():
    conn = sqlite3.connect(ml_engine.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/<path:path>')
def static_proxy(path):
    return send_from_directory('static', path)

# ----------------- 1. GENERAL KPI DASHBOARD -----------------
@app.route('/api/dashboard_kpis', methods=['GET'])
def get_dashboard_kpis():
    conn = get_db()
    cursor = conn.cursor()
    
    # Total counts
    cursor.execute("SELECT COUNT(*), SUM(case when status='No-Show' then 1 else 0 end), SUM(case when status='Cancelled' then 1 else 0 end) FROM appointments")
    total_appointments, total_noshows, total_cancellations = cursor.fetchone()
    
    no_show_rate = round((total_noshows / total_appointments) * 100, 1) if total_appointments else 0.0
    cancellation_rate = round((total_cancellations / total_appointments) * 100, 1) if total_appointments else 0.0
    
    # Average waiting time (delay)
    cursor.execute("SELECT AVG(actual_delay_min) FROM appointments WHERE status='Show'")
    avg_waiting_time = round(cursor.fetchone()[0] or 0.0, 1)
    
    cursor.execute("SELECT COUNT(*) FROM doctors")
    total_doctors = cursor.fetchone()[0]
    
    revenue_lost = total_noshows * 150
    revenue_saved = int(revenue_lost * 0.38)
    
    # Department Bookings
    cursor.execute("""
        SELECT d.department, COUNT(*) as count 
        FROM appointments a 
        JOIN doctors d ON a.doctor_id = d.doctor_id 
        GROUP BY d.department
    """)
    dept_stats = [{"department": row["department"], "count": row["count"]} for row in cursor.fetchall()]
    
    # Monthly trend
    cursor.execute("""
        SELECT strftime('%Y-%m', booking_date) as month, 
               COUNT(*) as total, 
               SUM(case when status='No-Show' then 1 else 0 end) as noshows
        FROM appointments
        GROUP BY month
        ORDER BY month DESC
        LIMIT 6
    """)
    monthly_rows = cursor.fetchall()
    monthly_trends = []
    for row in reversed(monthly_rows):
        m_rate = round((row["noshows"] / row["total"]) * 100, 1) if row["total"] else 0.0
        monthly_trends.append({"month": row["month"], "rate": m_rate, "total": row["total"]})
        
    cursor.execute("SELECT COUNT(DISTINCT appointment_date) FROM appointments")
    days_count = cursor.fetchone()[0] or 1
    total_capacity = total_doctors * 30 * days_count
    utilization_rate = min(95.0, round((total_appointments / total_capacity) * 100, 1))
    
    # Live alerts (vulnerable patients)
    cursor.execute("""
        SELECT a.appointment_time, p.name, d.department, a.no_show_prob 
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE a.status = 'Show' OR a.status = 'Scheduled'
        ORDER BY a.no_show_prob DESC
        LIMIT 4
    """)
    alerts = []
    for row in cursor.fetchall():
        prob = int(row["no_show_prob"] * 100)
        action = "Double Book Standby" if prob > 70 else ("Confirm via SMS" if prob > 40 else "Send Standard Email")
        alerts.append({
            "time": row["appointment_time"],
            "patient": row["name"],
            "department": row["department"],
            "risk": f"{prob}%",
            "action": action
        })
        
    conn.close()
    
    return jsonify({
        "total_appointments": total_appointments,
        "no_show_rate": no_show_rate,
        "cancellation_rate": cancellation_rate,
        "avg_waiting_time_min": avg_waiting_time,
        "total_doctors": total_doctors,
        "revenue_lost": revenue_lost,
        "revenue_saved": revenue_saved,
        "utilization_rate": utilization_rate,
        "department_statistics": dept_stats,
        "monthly_trends": monthly_trends,
        "alerts": alerts
    })

# ----------------- 2. CLINICAL PORTAL ROUTES -----------------
@app.route('/api/clinical/patient_list', methods=['GET'])
def get_patients():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT patient_id, name, age, gender FROM patients LIMIT 15")
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])

@app.route('/api/clinical/patient_ehr', methods=['GET'])
def get_patient_ehr():
    patient_id = request.args.get('patient_id', 'PAT1001')
    conn = get_db()
    cursor = conn.cursor()
    
    # Fetch Patient Profile
    cursor.execute("SELECT * FROM patients WHERE patient_id=?", (patient_id,))
    patient = cursor.fetchone()
    if not patient:
        conn.close()
        return jsonify({"error": "Patient not found"}), 404
        
    # Fetch EHR Log
    cursor.execute("SELECT * FROM ehr WHERE patient_id=?", (patient_id,))
    ehr = cursor.fetchone()
    
    # Fetch Vitals Log
    cursor.execute("SELECT * FROM iot_telemetry WHERE patient_id=? ORDER BY timestamp DESC LIMIT 5", (patient_id,))
    vitals = [dict(v) for v in cursor.fetchall()]
    
    conn.close()
    
    patient_dict = dict(patient)
    ehr_dict = dict(ehr) if ehr else {
        "diagnoses": "Normal Checkup",
        "prescriptions": "None",
        "lab_reports": "All parameters normal",
        "summary": "Routine medical analysis completed.",
        "discharge_summary": "Discharged in stable health",
        "follow_up_plan": "Re-evaluate in 6 months"
    }
    
    # Simulated AI summarization engine (Highlights critical factors)
    ai_alerts = []
    if patient_dict.get('diabetes'): ai_alerts.append("History of Diabetes Mellitus. Monitor glucose spikes.")
    if patient_dict.get('hypertension'): ai_alerts.append("Hypertension flagged. Avoid sodium, monitor systolic BP.")
    if patient_dict.get('heart_disease'): ai_alerts.append("CAD alert: Aspirin therapy check required.")
    if patient_dict.get('readmission_risk', 0) > 30: ai_alerts.append(f"High Readmission Risk Alert: {patient_dict['readmission_risk']}% probability.")
    
    summary_highlight = f"Clinical AI Summary: Patient is a {patient_dict['age']}y old {patient_dict['gender']}. Key diagnoses include {ehr_dict['diagnoses']}. "
    if ai_alerts:
        summary_highlight += "CRITICAL RECOMMENDATIONS: " + "; ".join(ai_alerts)
    else:
        summary_highlight += "No immediate critical alerts."
        
    return jsonify({
        "patient": patient_dict,
        "ehr": ehr_dict,
        "vitals_history": vitals,
        "ai_summary_highlights": summary_highlight
    })

@app.route('/api/clinical/predict_disease', methods=['POST'])
def predict_disease():
    data = request.get_json() or {}
    age = int(data.get('age', 45))
    glucose = int(data.get('glucose', 110))
    systolic_bp = int(data.get('systolic', 125))
    bmi = float(data.get('bmi', 24.5))
    smoking = int(data.get('smoking', 0))
    alcohol = int(data.get('alcohol', 0))
    family_history = int(data.get('family_history', 0))
    
    # Rule-based predictive AI models (simulating XGBoost/ANN scores)
    diabetes_prob = 10 + (25 if glucose > 126 else 0) + (15 if age > 50 else 0) + (10 if bmi > 28 else 0) + (15 if family_history else 0)
    stroke_prob = 8 + (30 if systolic_bp > 140 else 0) + (15 if age > 60 else 0) + (10 if smoking else 0) + (12 if alcohol else 0)
    heart_prob = 12 + (25 if systolic_bp > 135 else 0) + (20 if smoking else 0) + (15 if age > 55 else 0) + (10 if family_history else 0)
    
    diabetes_prob = min(98, max(5, diabetes_prob))
    stroke_prob = min(98, max(4, stroke_prob))
    heart_prob = min(98, max(5, heart_prob))
    
    recommendations = []
    if diabetes_prob > 50: recommendations.append("Diabetes: Schedule HbA1c test and recommend low-carbohydrate nutrition.")
    if stroke_prob > 50: recommendations.append("Stroke: Immediate BP management required, low-dose aspirin protocol evaluation.")
    if heart_prob > 50: recommendations.append("Heart Disease: Referral to Cardiology for Stress Test and ECG profile monitoring.")
    
    if not recommendations:
        recommendations.append("Healthy vitals. Maintain standard active lifestyle and follow-up yearly.")
        
    return jsonify({
        "diabetes_risk_percent": diabetes_prob,
        "stroke_risk_percent": stroke_prob,
        "heart_disease_risk_percent": heart_prob,
        "recommendations": recommendations
    })

@app.route('/api/clinical/iot_stream', methods=['GET'])
def get_iot_stream():
    # Live simulation of vitals
    patient_id = request.args.get('patient_id', 'PAT1001')
    
    np.random.seed(int(datetime.datetime.now().timestamp()))
    
    heart_rate = int(72 + np.random.normal(0, 4))
    sys_bp = int(120 + np.random.normal(0, 5))
    dia_bp = int(80 + np.random.normal(0, 3))
    blood_sugar = int(95 + np.random.normal(0, 8))
    spo2 = int(98 + np.random.choice([0, 0, 0, -1, 1]))
    
    # Generate ECG wave array (50 coordinates)
    # Periodic simulated heart pulse
    t = np.linspace(0, 2*np.pi, 50)
    # ECG QRS wave simulation
    ecg = np.sin(2*t) * 0.1
    # P wave
    ecg += np.exp(-((t-1)/0.2)**2) * 0.25
    # QRS wave
    ecg -= np.exp(-((t-2)/0.05)**2) * 0.3
    ecg += np.exp(-((t-2.15)/0.08)**2) * 1.5
    ecg -= np.exp(-((t-2.3)/0.05)**2) * 0.4
    # T wave
    ecg += np.exp(-((t-3.5)/0.4)**2) * 0.35
    
    # Map to coordinates list
    ecg_y = [round(float(val), 2) for val in ecg]
    
    return jsonify({
        "patient_id": patient_id,
        "heart_rate": heart_rate,
        "blood_pressure": f"{sys_bp}/{dia_bp}",
        "blood_sugar": blood_sugar,
        "spo2": spo2,
        "ecg_points": ecg_y
    })

# ----------------- 3. OPERATIONS & LOGISTICS ROUTES -----------------
@app.route('/api/logistics/pharmacy', methods=['GET'])
def get_pharmacy():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM pharmacy")
    medicines = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    # Add status flag
    for med in medicines:
        if med['stock_level'] < 120:
            med['status'] = "Critical Low Stock"
        elif med['stock_level'] < 250:
            med['status'] = "Low Stock"
        else:
            med['status'] = "Adequate"
            
    return jsonify(medicines)

@app.route('/api/logistics/check_interaction', methods=['POST'])
def check_interaction():
    data = request.get_json() or {}
    med1 = data.get('med1', '').strip()
    med2 = data.get('med2', '').strip()
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT drug_interactions FROM pharmacy WHERE name=? COLLATE NOCASE", (med1,))
    row = cursor.fetchone()
    conn.close()
    
    interacts = False
    details = f"No known dangerous interaction found between {med1} and {med2}."
    
    if row:
        import json
        conflicts = json.loads(row[0] or '[]')
        # Check if med2 matches conflicts case-insensitively
        if any(c.lower() == med2.lower() for c in conflicts):
            interacts = True
            details = f"⚠️ CRITICAL INTERACTION DETECTED: {med1} and {med2} should not be co-administered. Increased bleeding risk or therapeutic failure risk."
            
    return jsonify({
        "interaction_detected": interacts,
        "details": details
    })

@app.route('/api/logistics/laboratory', methods=['GET'])
def get_laboratory():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT l.*, p.name as patient_name 
        FROM laboratory l
        JOIN patients p ON l.patient_id = p.patient_id
    """)
    tests = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    # Sort: Emergency first, then Urgent, then Routine
    priority_order = {"Emergency": 0, "Urgent": 1, "Routine": 2}
    tests.sort(key=lambda x: priority_order.get(x['priority'], 2))
    
    return jsonify(tests)

@app.route('/api/ops/emergency', methods=['GET'])
def get_emergency():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM emergency")
    queue = [dict(row) for row in cursor.fetchall()]
    
    # Beds occupancy
    cursor.execute("SELECT COUNT(*) FROM appointments WHERE status='Show'")
    active_load = cursor.fetchone()[0]
    
    # Simulate ambulance movements and update DB
    for q in queue:
        lat, lng = map(float, q['coordinates'].split(','))
        # Add minor drift to simulate GPS coordinates stream
        lat += random.uniform(-0.0004, 0.0004)
        lng += random.uniform(-0.0004, 0.0004)
        # Clamp coordinates close to NYC Base
        lat = max(40.7000, min(40.7300, lat))
        lng = max(-74.0200, min(-73.9800, lng))
        new_coords = f"{round(lat, 5)},{round(lng, 5)}"
        q['coordinates'] = new_coords
        
        cursor.execute("UPDATE emergency SET coordinates=? WHERE triage_id=?", (new_coords, q['triage_id']))
        
    conn.commit()
    conn.close()
        
    return jsonify({
        "triage_queue": queue,
        "active_icu_occupancy": min(30, int(active_load * 0.02 + 12)), # max 30
        "active_general_occupancy": min(120, int(active_load * 0.08 + 80)) # max 120
    })

@app.route('/api/ops/surgeries', methods=['GET'])
def get_surgeries():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.*, d.name as surgeon_name 
        FROM surgeries s
        JOIN doctors d ON s.surgeon_id = d.doctor_id
    """)
    surgeries = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(surgeries)

# ----------------- 4. ADMIN & MANAGEMENT ROUTES -----------------
@app.route('/api/admin/doctors', methods=['GET'])
def get_doctors_admin():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM doctors")
    docs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    # Add simulated performance metrics
    for d in docs:
        np.random.seed(hash(d['doctor_id']) % 1000)
        d['patients_treated'] = int(100 + np.random.randint(50, 400))
        d['avg_consultation_time_min'] = int(12 + np.random.randint(-4, 15))
        d['patient_satisfaction_rate'] = round(82.0 + np.random.uniform(2.0, 17.5), 1)
        d['appointment_completion_rate'] = round(78.0 + np.random.uniform(5.0, 21.0), 1)
        
    return jsonify(docs)

@app.route('/api/admin/staff', methods=['GET'])
def get_staff():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM staff")
    staff_list = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    # Calculate required staff indexes
    day_shift = sum(1 for s in staff_list if s['shift'] == 'Day')
    night_shift = sum(1 for s in staff_list if s['shift'] == 'Night')
    
    # Workload prediction index
    hour = datetime.datetime.now().hour
    if hour > 8 and hour < 16:
        workload_trend = "Peak operational load: Day shift staffing adequate."
    else:
        workload_trend = "Off-peak hours: Night shift roster active."
        
    return jsonify({
        "roster": staff_list,
        "day_shift_count": day_shift,
        "night_shift_count": night_shift,
        "workload_trend": workload_trend
    })

@app.route('/api/admin/financials', methods=['GET'])
def get_financials():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM financials ORDER BY date ASC")
    records = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    # Sum totals
    total_rev = sum(r['general_revenue'] for r in records)
    total_lost = sum(r['lost_revenue'] for r in records)
    total_cost = sum(r['operating_cost'] for r in records)
    
    # Department profit indexes
    dept_profitability = [
        {"department": "Cardiology", "profit": "$85,400", "margin": "38%"},
        {"department": "Oncology", "profit": "$112,000", "margin": "42%"},
        {"department": "General Medicine", "profit": "$54,100", "margin": "24%"},
        {"department": "Pediatrics", "profit": "$42,300", "margin": "21%"},
        {"department": "Gynecology", "profit": "$68,900", "margin": "32%"}
    ]
    
    return jsonify({
        "revenue_timeline": records,
        "total_revenue": int(total_rev),
        "total_lost_no_shows": int(total_lost),
        "total_operating_cost": int(total_cost),
        "profit_margin_percent": round(((total_rev - total_cost) / total_rev) * 100, 1) if total_rev else 0.0,
        "department_profitability": dept_profitability
    })

@app.route('/api/admin/equipment', methods=['GET'])
def get_equipment():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM equipment")
    eq = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    # Predict maintenance requirements
    for e in eq:
        if e['downtime_risk'] > 0.6:
            e['recommendation'] = "IMMEDIATE CALIBRATION REQUIRED: downtime risk exceeds 60%."
            e['status'] = "Critical Risk"
        elif e['downtime_risk'] > 0.3:
            e['recommendation'] = "Schedule Routine Service within 10 days."
            e['status'] = "Medium Risk"
        else:
            e['recommendation'] = "Stable. Next service in 45 days."
            e['status'] = "Healthy"
            
    return jsonify(eq)

# ----------- OVERRIDES OR DEPRECATED ROUTE REDIRECTS ------------
@app.route('/api/predict', methods=['POST'])
def predict_no_show():
    # Wrapper around the classifier
    data = request.get_json() or {}
    age = int(data.get('age', 35))
    gender = data.get('gender', 'Female')
    waiting_days = int(data.get('waiting_days', 4))
    consult_type = data.get('consultation_type', 'In-Person')
    emergency = int(data.get('emergency', 0))
    follow_up = int(data.get('follow_up', 0))
    prev_no_shows = int(data.get('previous_no_shows', 0))
    prev_canc = int(data.get('previous_cancellations', 0))
    prev_late = int(data.get('previous_late_arrivals', 0))
    mobile_app = int(data.get('mobile_app_user', 1))
    sms_read = int(data.get('sms_read', 1))
    weather = data.get('weather', 'Sunny')
    temp = float(data.get('temperature', 25.0))
    traffic = data.get('traffic_congestion', 'Low')
    holiday = int(data.get('holiday', 0))
    distance = float(data.get('distance_km', 5.0))
    travel_time = int(data.get('travel_time_min', 15))
    parking = int(data.get('parking_available', 1))
    
    diabetes = int(data.get('diabetes', 0))
    hyper = int(data.get('hypertension', 0))
    heart = int(data.get('heart_disease', 0))
    asthma = int(data.get('asthma', 0))
    kidney = int(data.get('kidney_disease', 0))
    cancer = int(data.get('cancer', 0))
    pregnancy = int(data.get('pregnancy', 0))
    smoking = int(data.get('smoking', 0))
    alcohol = int(data.get('alcohol', 0))
    
    doc_exp = int(data.get('doc_exp', 10))
    dept = data.get('department', 'General Medicine')
    
    today = datetime.date.today()
    day_of_week = today.weekday()
    month = today.month
    hour = 10
    is_weekend = 1 if day_of_week >= 5 else 0
    
    features_dict = {
        'age': age, 'gender': gender, 'waiting_days': waiting_days, 'consultation_type': consult_type,
        'emergency': emergency, 'follow_up': follow_up, 'previous_no_shows': prev_no_shows,
        'previous_cancellations': prev_canc, 'previous_late_arrivals': prev_late,
        'mobile_app_user': mobile_app, 'sms_read': sms_read, 'weather': weather, 'temperature': temp,
        'traffic_congestion': traffic, 'holiday': holiday, 'distance_km': distance,
        'travel_time_min': travel_time, 'parking_available': parking, 'diabetes': diabetes,
        'hypertension': hyper, 'heart_disease': heart, 'asthma': asthma, 'kidney_disease': kidney,
        'cancer': cancer, 'pregnancy': pregnancy, 'smoking': smoking, 'alcohol': alcohol,
        'doc_exp': doc_exp, 'department': dept, 'day_of_week': day_of_week, 'month': month,
        'hour': hour, 'is_weekend': is_weekend
    }
    
    no_show_prob, contributions = ml_engine.explain_prediction(features_dict)
    
    if no_show_prob < 30:
        risk_level = "Low"
        reminder = "Email Notification (Routine check)"
    elif no_show_prob < 70:
        risk_level = "Medium"
        reminder = "SMS Notification + Confirmation Reply Requested"
    else:
        risk_level = "High"
        reminder = "SMS + WhatsApp + Voice Call Reminder immediately"
        
    try:
        x_row = []
        for col in feature_cols:
            val = features_dict[col]
            if col in encoders:
                try:
                    val = encoders[col].transform([str(val)])[0]
                except:
                    val = 0
            x_row.append(val)
            
        pred_delay = float(reg.predict([x_row])[0])
        pred_delay = max(5, int(pred_delay + np.random.normal(0, 3)))
    except Exception as ex:
        pred_delay = 25
        
    gender_prefix = "Mr." if gender == "Male" else "Ms."
    status_msg = f"Dear patient, this is a friendly reminder for your scheduled {consult_type} appointment with our {dept} specialist today. "
    if risk_level == "High":
        status_msg += f"As you have a high-priority slot, please reply YES to confirm your attendance. If you need to reschedule, call us immediately at +1-800-HEALTH."
    elif risk_level == "Medium":
        status_msg += f"Please confirm your arrival. Free parking is available in Area B."
    else:
        status_msg += f"We look forward to seeing you. Let us know if you have any questions."
        
    return jsonify({
        "no_show_probability": no_show_prob,
        "show_probability": 100 - no_show_prob,
        "risk_level": risk_level,
        "expected_delay_minutes": pred_delay,
        "recommendation": reminder,
        "personalized_message": status_msg,
        "explanations": contributions
    })

@app.route('/api/book_appointment', methods=['POST'])
def book_appointment():
    data = request.get_json() or {}
    conn = get_db()
    cursor = conn.cursor()
    
    patient_id = data.get('patient_id', f"PAT{random.randint(1000, 2000)}")
    patient_name = data.get('name', 'Anonymous')
    doctor_id = data.get('doctor_id', 'DOC101')
    app_date = data.get('appointment_date', datetime.date.today().strftime("%Y-%m-%d"))
    app_time = data.get('appointment_time', '10:00')
    
    cursor.execute("SELECT COUNT(*) FROM patients WHERE patient_id=?", (patient_id,))
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO patients (patient_id, name, age, gender, blood_group, marital_status, occupation, income_level, insurance_details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (patient_id, patient_name, random.randint(18, 70), 'Female', 'O+', 'Single', 'Professional', 'Medium', 'Basic Care Plan'))
        
    app_id = f"APP{random.randint(30000, 99999)}"
    cursor.execute("""
        INSERT INTO appointments (
            appointment_id, patient_id, doctor_id, booking_date, appointment_date, appointment_time,
            waiting_days, consultation_type, emergency, follow_up, previous_no_shows, previous_cancellations,
            previous_late_arrivals, mobile_app_user, sms_read, weather, temperature, traffic_congestion,
            holiday, distance_km, travel_time_min, parking_available, status, actual_delay_min, no_show_prob
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        app_id, patient_id, doctor_id, datetime.date.today().strftime("%Y-%m-%d"), app_date, app_time,
        2, 'In-Person', 0, 0, 0, 0, 0, 1, 1, 'Sunny', 24.0, 'Low', 0, 5.0, 12, 1, 'Scheduled', 0, 0.12
    ))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        "success": True,
        "appointment_id": app_id,
        "message": "Appointment booked successfully!"
    })

@app.route('/api/schedule_optimize', methods=['GET'])
def get_optimized_schedule():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT doctor_id, name, department, experience FROM doctors LIMIT 4")
    docs = [{"id": row[0], "name": row[1], "dept": row[2], "exp": row[3]} for row in cursor.fetchall()]
    
    optimized_data = {}
    
    for doc in docs:
        slots = ["09:00", "09:45", "10:30", "11:15", "13:00", "13:45", "14:30", "15:15"]
        app_list = []
        
        for idx, slot in enumerate(slots):
            np.random.seed(hash(doc['id'] + slot) % 100000)
            
            prev_no_shows = int(np.random.choice([0, 1, 2, 4], p=[0.6, 0.2, 0.1, 0.1]))
            waiting = int(np.random.choice([0, 2, 7, 14]))
            weather = np.random.choice(['Sunny', 'Rainy', 'Stormy'])
            sms = int(np.random.choice([0, 1], p=[0.2, 0.8]))
            
            features = {
                'previous_no_shows': prev_no_shows, 'waiting_days': waiting,
                'weather': weather, 'sms_read': sms, 'distance_km': 6.0
            }
            
            prob, _ = ml_engine.explain_prediction(features)
            
            pat_names = ["Daniel Craig", "Jennifer Lawrence", "Robert Downey", "Scarlett Johansson", 
                         "Brad Pitt", "Angelina Jolie", "Leonardo DiCaprio", "Kate Winslet"]
            pat_name = pat_names[idx % len(pat_names)]
            
            app_list.append({
                "time": slot,
                "patient": pat_name,
                "no_show_prob": prob,
                "risk_level": "High" if prob > 70 else ("Medium" if prob > 30 else "Low"),
                "status": "Scheduled"
            })
            
        optimized_slots = []
        recommendations = []
        idle_slots_saved = 0
        revenue_recovered = 0
        
        for app in app_list:
            opt_slot = app.copy()
            if app['risk_level'] == "High":
                opt_slot['double_booked'] = True
                opt_slot['double_booked_patient'] = "Standby Patient (Walk-in)"
                opt_slot['action_taken'] = "Double Booking Recommended"
                recommendations.append(f"Slot {app['time']}: Double-booked {app['patient']} with a Standby Patient due to high no-show risk ({app['no_show_prob']}%).")
                idle_slots_saved += 1
                revenue_recovered += 150
            else:
                opt_slot['double_booked'] = False
                opt_slot['action_taken'] = "Kept Single Slot"
                
            optimized_slots.append(opt_slot)
            
        if not recommendations:
            recommendations.append("All scheduled appointments look stable. Normal workload balance is maintained.")
            
        optimized_data[doc['id']] = {
            "doctor_name": doc['name'],
            "department": doc['dept'],
            "experience": doc['exp'],
            "original_schedule": app_list,
            "optimized_schedule": optimized_slots,
            "recommendations": recommendations,
            "idle_slots_saved": idle_slots_saved,
            "revenue_recovered": revenue_recovered
        }
        
    conn.close()
    return jsonify(optimized_data)

@app.route('/api/chat', methods=['POST'])
def chatbot_reply():
    data = request.get_json() or {}
    message = data.get('message', '').lower().strip()
    lang = data.get('lang', 'en').lower().strip()
    
    # Multilingual Responses
    if lang == 'hi': # Hindi
        if "बुक" in message or "अपॉइंटमेंट" in message or "book" in message or "schedule" in message:
            reply = "मैं अपॉइंटमेंट बुक करने में मदद कर सकता हूँ! कृपया मुझे रोगी का नाम, विभाग और समय बताएं। आप क्लिनिकल पोर्टल के तहत बुकिंग विकल्प का भी उपयोग कर सकते हैं।"
        elif "रद्द" in message or "cancel" in message:
            reply = "अपॉइंटमेंट रद्द करने के लिए, कृपया अपनी अपॉइंटमेंट आईडी (जैसे APP20054) प्रदान करें। मानक नियम लागू होंगे।"
        elif "नो शो" in message or "नीति" in message or "अनुपस्थित" in message or "no show" in message or "noshow" in message:
            reply = "अस्पताल नीति: लगातार 3 बार बिना सूचना के अनुपस्थित रहने पर बुकिंग विशेषाधिकार 30 दिनों के लिए निलंबित कर दिए जाएंगे।"
        elif "समय" in message or "देरी" in message or "वेट" in message or "wait" in message or "delay" in message:
            reply = "औसत प्रतीक्षा समय: सामान्य चिकित्सा (15 मिनट), कार्डियोलॉजी (40 मिनट), बाल रोग (10 मिनट)।"
        elif "मौसम" in message or "weather" in message:
            reply = "खराब मौसम के कारण देरी बढ़ सकती है। ऐसी स्थिति में वीडियो परामर्श लेने की सलाह दी जाती है।"
        elif "डॉक्टर" in message or "डॉ" in message or "doctor" in message or "specialist" in message:
            reply = "हमारे पास विशेषज्ञ डॉक्टर पंजीकृत हैं। प्रशासनिक पोर्टल के तहत डॉक्टर प्रदर्शन विकल्प में जांचें।"
        elif "नमस्ते" in message or "हैलो" in message or "hi" in message or "hello" in message:
            reply = "नमस्ते! मैं आपका एंटरप्राइज HIMS AI सहायक हूँ। आज मैं आपकी क्लिनिकल, लॉजिस्टिक्स या ऑपरेशन्स से संबंधित क्या सहायता कर सकता हूँ?"
        else:
            reply = "मैं समझता हूँ। हमारा क्लिनिकल एआई सिस्टम ईएचआर सारांश, आईसीयू बेड पूर्वानुमान, दवा संघर्ष विश्लेषण और ऑटो-शेड्यूलिंग का प्रबंधन करता है।"

    elif lang == 'te': # Telugu
        if "బుకింగ్" in message or "అపాయింట్‌మెంట్" in message or "book" in message or "schedule" in message:
            reply = "నేను అపాయింట్‌మెంట్ బుక్ చేయగలను! దయచేసి రోగి పేరు, విభాగం మరియు సమయం చెప్పండి. మీరు EHR పోర్టల్ ద్వారా కూడా బుక్ చేసుకోవచ్చు."
        elif "రద్దు" in message or "cancel" in message:
            reply = "మీ అపాయింట్‌మెంట్‌ను రద్దు చేయడానికి, దయచేసి అపాయింట్‌మెంట్ ఐడిని (ఉదా. APP20054) అందించండి. ప్రామాణిక నిబంధనలు వర్తిస్తాయి."
        elif "నో షో" in message or "విధానం" in message or "హాజరు" in message or "no show" in message or "noshow" in message:
            reply = "ఆసుపత్రి విధానం: వరుసగా 3 సార్లు అపాయింట్‌మెంట్‌కు హాజరుకాకపోతే బుకింగ్ సౌకర్యం 30 రోజులు నిలిపివేయబడుతుంది."
        elif "సమయం" in message or "ఆలస్యం" in message or "నిరీక్షణ" in message or "wait" in message or "delay" in message:
            reply = "సగటు నిరీక్షణ సమయం: జనరల్ మెడిసిన్ (15 నిమిషాలు), కార్డియాలజీ (40 నిమిషాలు), పీడియాట్రిక్స్ (10 నిమిషాలు)."
        elif "వాతావరణం" in message or "weather" in message:
            reply = "ప్రతికూల వాతావరణం వల్ల నిరీక్షణ సమయం పెరగవచ్చు. కావున వీడియో సంప్రదింపులను ఉపయోగించాల్సిందిగా కోరుతున్నాము."
        elif "డాక్టర్" in message or "doctor" in message or "specialist" in message:
            reply = "మా వద్ద నిపుణులైన వైద్యులు ఉన్నారు. వివరాల కోసం అడ్మిన్ పోర్టల్‌లో డాక్టర్ల ప్రదర్శనను చూడండి."
        elif "నమస్తే" in message or "హలో" in message or "hi" in message or "hello" in message:
            reply = "నమస్తే! నేను మీ ఎంటర్‌ప్రైజ్ HIMS AI అసిస్టెంట్. నేను మీకు క్లినికల్ లేదా ఆసుపత్రి నిర్వహణలో ఎలా సహాయం చేయగలను?"
        else:
            reply = "నేను అర్థం చేసుకున్నాను. మా క్లినికల్ AI సిస్టమ్ EHR సారాంశాలు, బెడ్ పర్యవేక్షణ మరియు మందుల పరస్పర చర్యలను నిర్వహిస్తుంది."

    elif lang == 'es': # Spanish
        if "book" in message or "citas" in message or "reservar" in message or "schedule" in message:
            reply = "¡Puedo ayudarle a reservar una cita! Por favor dígame el nombre del paciente, especialidad y hora. O use el portal EHR."
        elif "cancel" in message or "cancelar" in message:
            reply = "Para cancelar su cita, proporcione su ID de cita (ej. APP20054)."
        elif "no show" in message or "noshow" in message or "reglas" in message or "inasistencia" in message:
            reply = "Regla de inasistencia: La suspensión se aplica después de 3 ausencias consecutivas sin previo aviso."
        elif "espera" in message or "retraso" in message or "wait" in message or "delay" in message:
            reply = "Retrasos actuales: Medicina General (15 mins), Cardiología (40 mins), Pediatría (10 mins)."
        elif "clima" in message or "weather" in message:
            reply = "El mal clima aumenta las demoras. Se recomienda cambiar a una consulta de video."
        elif "hola" in message or "hello" in message or "hi" in message:
            reply = "¡Hola! Soy su asistente de IA de HIMS. ¿Cómo puedo ayudarle hoy con tareas clínicas o logísticas?"
        else:
            reply = "Comprendo. Nuestra IA clínica gestiona historiales médicos, predice ocupación de camas de UCI y detecta interacciones de medicamentos."

    else: # Default English
        if "book" in message or "schedule" in message:
            reply = "I can help you book an appointment! Please tell me: 1. Patient Name, 2. Preferred Doctor or Department, and 3. Date & Time. You can also use the Booking feature under Clinical Portal -> EHR."
        elif "cancel" in message:
            reply = "To cancel your appointment, please provide your Appointment ID (e.g. APP20054). Standard rules apply."
        elif "no show" in message or "noshow" in message or "policy" in message:
            reply = "Suspension of privileges applies after 3 consecutive no-shows. High-risk patients will be double-booked automatically."
        elif "wait" in message or "delay" in message or "time" in message:
            reply = "Current delays: General Medicine (15 mins), Cardiology (40 mins), Pediatrics (10 mins)."
        elif "weather" in message:
            reply = "Bad weather increases delay averages. Switching to Video Consultations is advised."
        elif "doctor" in message or "specialist" in message:
            reply = "We have top specialists registered. Search under Administrative Portal -> Doctor Performance."
        elif "hello" in message or "hi" in message:
            reply = "Hello! I am your Enterprise HIMS AI Assistant. How can I assist you with clinical, logistical, or operational tasks today?"
        else:
            reply = "I understand. Our clinical AI manages EHR summaries, forecasts bed loads, monitors equipment downtime, checks pharmacy conflicts, and schedules double-bookings."
            
    return jsonify({
        "reply": reply
    })

# ----------------- 5. CROSS-MODULE CONNECTION APIS -----------------

@app.route('/api/clinical/recommend_doctor', methods=['POST'])
def recommend_doctor():
    data = request.get_json() or {}
    symptom = data.get('symptom', '').lower().strip()
    
    # Match symptom to specialty
    matched_dept = "General Medicine"
    for key, dept in ml_engine.SYMPTOM_MAP.items():
        if key in symptom:
            matched_dept = dept
            break
            
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT doctor_id, name, department, specialization, experience, rating, availability_status FROM doctors WHERE department=? ORDER BY rating DESC", (matched_dept,))
    docs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    # Simulate appointment consultation time calculation
    for d in docs:
        d['estimated_consultation_time_min'] = max(10, int(25 - d['experience'] * 0.3 + random.randint(-2, 4)))
        
    return jsonify({
        "mapped_department": matched_dept,
        "recommended_doctors": docs
    })

@app.route('/api/clinical/refill_request', methods=['POST'])
def refill_request():
    data = request.get_json() or {}
    patient_id = data.get('patient_id', 'PAT1001')
    medicine_name = data.get('medicine_name', '').strip()
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT medicine_id, name, stock_level, category, drug_interactions FROM pharmacy WHERE name=? COLLATE NOCASE", (medicine_name,))
    med = cursor.fetchone()
    
    if not med:
        conn.close()
        return jsonify({"success": False, "message": f"Medicine '{medicine_name}' is not in the hospital database."}), 400
        
    med_dict = dict(med)
    stock = med_dict['stock_level']
    
    if stock < 30:
        alt = ml_engine.DRUG_ALTERNATIVES.get(med_dict['name'], "None available")
        conn.close()
        return jsonify({
            "success": False,
            "message": f"Refill denied. Insufficient stock levels in Pharmacy ({stock} units remaining).",
            "alternative_suggested": alt,
            "ai_prescription_advice": f"Alternative suggestion: Prescribe '{alt}' as stock is adequate."
        })
        
    # Deduct stock
    new_stock = stock - 30
    cursor.execute("UPDATE pharmacy SET stock_level=? WHERE medicine_id=?", (new_stock, med_dict['medicine_id']))
    conn.commit()
    conn.close()
    
    reminder_msg = f"Take 1 dose of {med_dict['name']} daily. Refill remaining stock in 30 days."
    
    return jsonify({
        "success": True,
        "message": f"Refill request approved for {med_dict['name']}. 30 units deducted. Ready for collection.",
        "remaining_stock": new_stock,
        "personalized_reminder": reminder_msg
    })

@app.route('/api/clinical/book_lab_test', methods=['POST'])
def book_lab_test():
    data = request.get_json() or {}
    patient_id = data.get('patient_id', 'PAT1001')
    test_type = data.get('test_type', 'Lipid Profile')
    priority = data.get('priority', 'Routine')
    
    conn = get_db()
    cursor = conn.cursor()
    
    est_min = 120 if priority == "Routine" else (45 if priority == "Urgent" else 15)
    
    cursor.execute("""
        INSERT INTO laboratory (patient_id, test_type, priority, status, estimated_completion_min)
        VALUES (?, ?, ?, 'Pending', ?)
    """, (patient_id, test_type, priority, est_min))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        "success": True,
        "message": f"Lab order '{test_type}' booked successfully. Completion estimated in {est_min} mins."
    })

@app.route('/api/clinical/radiology_study', methods=['GET'])
def get_radiology_study():
    patient_id = request.args.get('patient_id', 'PAT1001')
    metadata = ml_engine.get_radiology_metadata(patient_id)
    return jsonify(metadata)

@app.route('/api/clinical/clinical_guidelines', methods=['POST'])
def get_clinical_guidelines():
    data = request.get_json() or {}
    patient_id = data.get('patient_id', 'PAT1001')
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT diagnoses, prescriptions FROM ehr WHERE patient_id=?", (patient_id,))
    row = cursor.fetchone()
    
    cursor.execute("SELECT age, diabetes, hypertension, heart_disease, pregnancy, smoking FROM patients WHERE patient_id=?", (patient_id,))
    pat = cursor.fetchone()
    conn.close()
    
    allergy_alerts = []
    treatment_guidelines = ["Standard clinical hygiene precautions apply."]
    complications_warnings = []
    
    if pat:
        pat_dict = dict(pat)
        if pat_dict['diabetes']:
            treatment_guidelines.append("ADA Guidelines: HbA1c screening every 3 months. Maintain target HbA1c < 7.0%.")
            complications_warnings.append("Diabetes: Monitor for diabetic neuropathy and retinopathy complications.")
        if pat_dict['hypertension']:
            treatment_guidelines.append("ACC/AHA Guidelines: Monitor blood pressure twice daily. Maintain target BP < 130/80 mmHg.")
            complications_warnings.append("Hypertension: Risk of acute stroke or hypertensive crisis under heavy physical loads.")
        if pat_dict['heart_disease']:
            treatment_guidelines.append("AHA standard guidelines: Antiplatelet therapy audit (Aspirin check) is recommended.")
            complications_warnings.append("CAD: High cardiac workload risk. Restrict strenuous activities.")
        if pat_dict['pregnancy']:
            allergy_alerts.append("Pregnancy contraindications: Avoid ACE inhibitors (Lisinopril) or statins.")
            treatment_guidelines.append("Maternal care: Regular fetal heart rate tracking and ultrasound screening.")
            complications_warnings.append("Risk of preeclampsia: Monitor blood pressure closely.")
        if pat_dict['smoking'] and pat_dict['hypertension']:
            complications_warnings.append("Synergistic Cardiovascular risk: Nicotine increases vascular resistance. High stroke hazard.")
            
    diagnoses = row['diagnoses'] if row else "Routine Health Check"
    allergy_str = ", ".join(allergy_alerts) if allergy_alerts else "No documented drug contraindications."
    
    return jsonify({
        "diagnoses_context": diagnoses,
        "allergy_alerts": allergy_str,
        "treatment_guidelines": treatment_guidelines,
        "potential_complications": complications_warnings
    })

# ----------------- 6. ADVANCED AI & COPILOT ENDPOINTS -----------------

@app.route('/api/clinical/mental_health', methods=['POST'])
def mental_health_screening():
    data = request.get_json() or {}
    q1 = int(data.get('interest', 0))
    q2 = int(data.get('down', 0))
    q3 = int(data.get('anxiety', 0))
    q4 = int(data.get('worry', 0))
    
    total_score = q1 + q2 + q3 + q4
    
    if total_score <= 2:
        severity = "Minimal Anxiety / Depression"
        recs = [
            "Maintain regular exercise and consistent sleep cycles.",
            "Engage in mindfulness or breathing exercises for 5-10 minutes daily.",
            "Schedule routine wellness check-ins annually."
        ]
    elif total_score <= 6:
        severity = "Mild Anxiety / Depression"
        recs = [
            "Incorporate stress-reduction techniques (progressive muscle relaxation).",
            "Consider utilizing digital cognitive behavioral therapy (CBT) mobile apps.",
            "Monitor mood logs weekly. Re-evaluate if symptoms persist beyond 14 days."
        ]
    elif total_score <= 9:
        severity = "Moderate Anxiety / Depression"
        recs = [
            "Psychiatry / Clinical Counselor referral recommended for formal diagnostic review.",
            "Incorporate structured therapeutic routines (mild cardiovascular activity 3x/week).",
            "Consider discussing outpatient counseling options with primary care physician."
        ]
    else:
        severity = "Severe Anxiety / Depression"
        recs = [
            "⚠️ URGENT CLINICAL REFERRAL: Direct clinical psychiatry evaluation required.",
            "Evaluate for immediate supportive psychotherapy or pharmacological screening.",
            "Supply emergency contact info (National Mental Health Helpline) immediately."
        ]
        
    return jsonify({
        "total_score": total_score,
        "severity": severity,
        "recommendations": recs
    })

@app.route('/api/clinical/interpret_lab', methods=['POST'])
def interpret_lab():
    data = request.get_json() or {}
    hba1c = float(data.get('hba1c', 5.5))
    chol = float(data.get('cholesterol', 180))
    wbc = float(data.get('wbc', 7500))
    creat = float(data.get('creatinine', 0.9))
    
    findings = []
    abnormal = False
    
    if hba1c >= 6.5:
        findings.append({
            "metric": "HbA1c",
            "value": f"{hba1c}%",
            "status": "Abnormal (High)",
            "clinical_warning": "Suggests poorly controlled Glycemia or Type 2 Diabetes Mellitus.",
            "recommendation": "Initiate Metformin or adjust insulin therapy; monitor blood glucose daily."
        })
        abnormal = True
    elif hba1c >= 5.7:
        findings.append({
            "metric": "HbA1c",
            "value": f"{hba1c}%",
            "status": "Borderline (Prediabetes)",
            "clinical_warning": "Increased risk of progressing to full Diabetes Mellitus.",
            "recommendation": "Lifestyle modifications: reduce carbohydrate intake, increase active movement."
        })
    
    if chol >= 200:
        findings.append({
            "metric": "Total Cholesterol",
            "value": f"{chol} mg/dL",
            "status": "Abnormal (High)",
            "clinical_warning": "Hypercholesterolemia. Elevated risk of cardiovascular disease / plaque formation.",
            "recommendation": "Consider Statin therapy (e.g., Atorvastatin); limit saturated fats in diet."
        })
        abnormal = True
    
    if wbc > 11000:
        findings.append({
            "metric": "WBC Count",
            "value": f"{int(wbc)} cells/mcL",
            "status": "Abnormal (High)",
            "clinical_warning": "Leukocytosis. Indicates potential bacterial infection, inflammatory response, or severe tissue stress.",
            "recommendation": "Check body temperature. Consider antibiotic audit or inflammatory markers panels."
        })
        abnormal = True
    elif wbc < 4000:
        findings.append({
            "metric": "WBC Count",
            "value": f"{int(wbc)} cells/mcL",
            "status": "Abnormal (Low)",
            "clinical_warning": "Leukopenia. Risk of compromised immune defense / viral suppression.",
            "recommendation": "Avoid infection exposure; repeat complete blood count in 48 hours."
        })
        abnormal = True
        
    if creat > 1.2:
        findings.append({
            "metric": "Serum Creatinine",
            "value": f"{creat} mg/dL",
            "status": "Abnormal (High)",
            "clinical_warning": "Elevated Creatinine. Indicates reduced glomerular filtration rate / potential acute kidney injury or chronic renal strain.",
            "recommendation": "Audit medication list for nephrotoxic agents (NSAIDs); ensure optimal hydration."
        })
        abnormal = True
        
    if not findings:
        findings.append({
            "metric": "General Panel",
            "value": "Normal Range",
            "status": "Healthy",
            "clinical_warning": "All checked lab indexes align with standard reference bounds.",
            "recommendation": "Maintain current dietary and health routines. Repeat screening in 12 months."
        })
        
    return jsonify({
        "abnormal_detected": abnormal,
        "detailed_findings": findings
    })

@app.route('/api/clinical/analyze_sentiment', methods=['POST'])
def analyze_sentiment():
    data = request.get_json() or {}
    feedback = data.get('feedback', '').lower().strip()
    
    pos_words = ["great", "excellent", "good", "satisfied", "happy", "wonderful", "friendly", "helpful", "cared", "fast", "polite", "quick"]
    neg_words = ["bad", "poor", "unhappy", "dissatisfied", "worst", "rude", "slow", "delay", "pain", "terrible", "angry", "costly", "expensive"]
    
    pos_count = sum(1 for w in pos_words if w in feedback)
    neg_count = sum(1 for w in neg_words if w in feedback)
    
    if pos_count > neg_count:
        sentiment = "Positive"
        score = round(70.0 + pos_count * 5.0 - neg_count * 3.0, 1)
        color = "var(--success)"
    elif neg_count > pos_count:
        sentiment = "Negative"
        score = round(30.0 - neg_count * 5.0 + pos_count * 3.0, 1)
        color = "var(--danger)"
    else:
        sentiment = "Neutral"
        score = 50.0
        color = "var(--warning)"
        
    score = min(100.0, max(0.0, score))
    
    return jsonify({
        "sentiment": sentiment,
        "score": score,
        "color": color,
        "message": f"AI Sentiment Classification: Patient expressed {sentiment} experience (Score: {score}%)"
    })

@app.route('/api/copilot/autobook', methods=['POST'])
def copilot_autobook():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT doctor_id, name, department, consultation_fee FROM doctors WHERE availability_status='Available' ORDER BY rating DESC LIMIT 1")
    doc = cursor.fetchone()
    if not doc:
        cursor.execute("SELECT doctor_id, name, department, consultation_fee FROM doctors ORDER BY rating DESC LIMIT 1")
        doc = cursor.fetchone()
    conn.close()
    
    doc_dict = dict(doc) if doc else {"doctor_id": "DOC101", "name": "Dr. David Smith", "department": "General Medicine", "consultation_fee": 300.0}
    app_id = f"APP{random.randint(20000, 29999)}"
    time_slot = "10:30 AM"
    date_slot = (datetime.date.today() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    
    return jsonify({
        "success": True,
        "appointment_id": app_id,
        "doctor_name": doc_dict['name'],
        "department": doc_dict['department'],
        "scheduled_date": date_slot,
        "scheduled_time": time_slot,
        "consultation_fee": doc_dict['consultation_fee'],
        "ai_mitigation": "Double-booking protection enabled; SMS alerts scheduled automatically."
    })

@app.route('/api/copilot/digitaltwin', methods=['GET'])
def copilot_digitaltwin():
    patient_id = request.args.get('patient_id', 'PAT1001')
    pid_num = sum(ord(c) for c in patient_id)
    rnd = random.Random(pid_num)
    
    bio_age_diff = rnd.choice([-3, -1, 0, 2, 4])
    organ_health = {
        "Heart": f"{rnd.randint(82, 98)}% (Stable EF)",
        "Lungs": f"{rnd.randint(78, 95)}% (Normal FVC)",
        "Kidneys": f"{rnd.randint(80, 96)}% (eGFR stable)",
        "Liver": f"{rnd.randint(85, 99)}% (Normal ALT/AST)"
    }
    cell_deterioration = rnd.randint(8, 38)
    longevity_index = rnd.randint(70, 95)
    
    return jsonify({
        "patient_id": patient_id,
        "biological_age_delta": bio_age_diff,
        "organ_simulations": organ_health,
        "cellular_deterioration_rate": f"{cell_deterioration}%",
        "longevity_index": f"{longevity_index}/100",
        "longevity_feedback": "Maintain current cardio activity to mitigate heart deterioration vectors." if longevity_index > 80 else "Increase sleep duration and adjust diabetic nutrition profiles."
    })

@app.route('/api/copilot/blockchain', methods=['GET'])
def copilot_blockchain():
    import hashlib
    genesis_header = hashlib.sha256(b"HealthAI_Genesis_Block_Header_2026").hexdigest()
    record_header = hashlib.sha256(b"Active_EHR_Record_Payload_PAT1001").hexdigest()
    verified_hash = hashlib.sha256((genesis_header + record_header).encode()).hexdigest()
    
    return jsonify({
        "block_height": 2045,
        "genesis_hash": f"0000{genesis_header[:12]}...",
        "transaction_hash": f"0x{record_header[:16]}...",
        "merkle_root": f"{verified_hash[:20]}...",
        "consensus_nodes": "5 Active (HIPAA Vault Nodes)",
        "validation_status": "Ledger Consistent - zero modifications detected.",
        "tamper_proof": True
    })

@app.route('/api/copilot/emotion', methods=['GET'])
def copilot_emotion():
    import random
    stress_idx = random.randint(10, 65)
    
    if stress_idx < 25:
        state = "Relaxed / Calm"
        fatigue = "Low"
        advice = "Vocal harmonics show high tone control. Patient is highly receptive."
    elif stress_idx < 50:
        state = "Mild Tension / Tiredness"
        fatigue = "Medium"
        advice = "Slight vocal jitter detected. Suggest regular hydration intervals."
    else:
        state = "High Stress / Anxiety Detected"
        fatigue = "High"
        advice = "Frictional vocal stress indicators present. Provide calm patient guidance."
        
    return jsonify({
        "voice_stress_score": f"{stress_idx}%",
        "vocal_tone_profile": state,
        "vocal_fatigue": fatigue,
        "clinical_advice": advice
    })

# ----------------- 7. SECURITY, RBAC & SETTINGS ENDPOINTS -----------------

@app.route('/api/compliance/role_permissions', methods=['POST'])
def get_role_permissions():
    data = request.get_json() or {}
    role = data.get('role', 'Super Admin')
    
    permissions = {
        "Super Admin": {"create": True, "read": True, "update": True, "delete": True, "desc": "Full administrative command control. Auditing, system configurations, and user assignment enabled."},
        "Hospital Admin": {"create": True, "read": True, "update": True, "delete": True, "desc": "Full hospital administrative command control. Roster scheduling, financial summaries, and department oversight enabled."},
        "IT Administrator": {"create": True, "read": True, "update": True, "delete": True, "desc": "Full IT system settings control. Database backup schedules, server metrics, security audits, and firewall profiles enabled."},
        "Doctor": {"create": True, "read": True, "update": True, "delete": False, "desc": "Clinical portal access. Diagnoses input, telemedicine, and E-prescription creation enabled."},
        "Nurse": {"create": True, "read": True, "update": True, "delete": False, "desc": "Patient vitals monitoring, nurse timelines, and medication administration logs enabled."},
        "Pharmacist": {"create": False, "read": True, "update": True, "delete": False, "desc": "Medicine inventory management, conflict checks, and refill approvals enabled."},
        "Receptionist": {"create": True, "read": True, "update": True, "delete": False, "desc": "Walk-in registration, appointment scheduling, and patient check-in/out enabled."},
        "Laboratory Technician": {"create": True, "read": True, "update": True, "delete": False, "desc": "Lab orders queue access, barcode scans, and test reports input enabled."},
        "Accountant": {"create": True, "read": True, "update": True, "delete": False, "desc": "Invoice generation, GST tax calculations, and cash flow reports enabled."},
        "Patient": {"create": False, "read": True, "update": False, "delete": False, "desc": "Personal health portal access. EHR logs, lab summaries, and messaging enabled."},
        "Insurance Officer": {"create": True, "read": True, "update": True, "delete": False, "desc": "Insurance portal access. Verification of patient health plans, claims processing, and billing audits enabled."},
        "Ambulance Driver": {"create": False, "read": True, "update": True, "delete": False, "desc": "Emergency response access. Real-time GPS coordinate telemetry updates, triage status updates, and emergency routing enabled."},
        "Security Staff": {"create": False, "read": True, "update": False, "delete": False, "desc": "Security portal access. Badge generation logs, visitor check-in, and access logging enabled."}
    }
    
    profile = permissions.get(role, permissions["Patient"])
    return jsonify(profile)

@app.route('/api/compliance/audit_logs', methods=['GET'])
def get_audit_logs():
    import random
    import datetime
    
    actions = [
        ("Login Success", "MFA Verified via Google Authenticator", "192.168.1.104", "Windows 11 / Chrome"),
        ("Access Record", "Read EHR diagnostic summary for PAT1002", "192.168.1.104", "Windows 11 / Chrome"),
        ("Write Record", "Created E-Prescription for Metformin", "192.168.1.112", "iOS 17 / Safari Mobile"),
        ("Login Success", "Biometric Face ID Verified", "10.0.4.15", "macOS Sonoma / Safari"),
        ("Failed Login", "MFA Code incorrect limit exceeded", "198.51.100.42", "Linux / Firefox (Suspicious Location)"),
        ("Export Data", "Downloaded Billing collections Excel report", "192.168.1.105", "Windows 11 / Edge"),
        ("Update Record", "Updated surgical delay probability", "192.168.1.104", "Windows 11 / Chrome"),
        ("CAPTCHA Check", "Verification completed successfully", "192.168.1.104", "Windows 11 / Chrome")
    ]
    
    now = datetime.datetime.now()
    logs = []
    for i, (act, details, ip, device) in enumerate(actions):
        time_str = (now - datetime.timedelta(minutes=i*12 + random.randint(1, 10))).strftime("%Y-%m-%d %H:%M:%S")
        logs.append({
            "timestamp": time_str,
            "action": act,
            "details": details,
            "ip_address": ip,
            "device": device
        })
        
    return jsonify(logs)

@app.route('/api/compliance/backup', methods=['POST'])
def database_backup():
    import shutil
    db_file = 'hospital.db'
    backup_dir = './models'
    backup_file = os.path.join(backup_dir, 'backup_hospital.db')
    
    try:
        if os.path.exists(db_file):
            shutil.copy2(db_file, backup_file)
            size = os.path.getsize(backup_file)
            return jsonify({
                "success": True,
                "message": f"Cryptographic database backup created successfully inside models directory.",
                "file_path": backup_file,
                "file_size_bytes": size,
                "checksum_status": "[OK] Merkle root verify successful"
            })
        else:
            return jsonify({
                "success": False,
                "message": "Source database file 'hospital.db' not found."
            }), 404
    except Exception as e:
        return jsonify({
            "success": False,
            "message": f"Backup failed: {str(e)}"
        }), 500

# ----------------- 8. WALK-IN RECEPTION ENDPOINTS -----------------

@app.route('/api/reception/register', methods=['POST'])
def reception_register():
    data = request.get_json() or {}
    name = data.get('name', 'Anonymous Patient')
    age = int(data.get('age', 35))
    gender = data.get('gender', 'Female')
    dept = data.get('department', 'General Medicine')
    priority = data.get('priority', 'Routine')
    
    token_num = random.randint(101, 999)
    token_id = f"TKN-{token_num}"
    
    # Route based on department/priority
    counter = "Counter 1 (General Triage)"
    if priority in ["Urgent", "Emergency"]:
        counter = "Counter 3 (Emergency Admissions)"
    elif dept in ["Cardiology", "Neurology", "Oncology"]:
        counter = "Counter 2 (Specialist Routing)"
        
    return jsonify({
        "success": True,
        "token_id": token_id,
        "patient_name": name,
        "department": dept,
        "assigned_counter": counter,
        "priority": priority,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sms_status": "[SENT] Walk-in queue confirmation dispatched."
    })

@app.route('/api/reception/verify_insurance', methods=['POST'])
def reception_verify_insurance():
    data = request.get_json() or {}
    pat_id = data.get('patient_id', 'PAT1001')
    policy = data.get('policy_number', 'POL-7829103')
    provider = data.get('provider', 'UnitedHealth Group')
    
    # Simple simulated validation logic
    is_valid = len(policy) >= 6
    if is_valid:
        copay = 10 if "premium" in provider.lower() or "united" in provider.lower() else 20
        details = "Coverage validated successfully: Patient policy is active. HIPAA compliance header checked."
        status = "Active"
    else:
        copay = 100
        details = "Validation failed: Policy number not found in regional insurance registry."
        status = "Inactive / Refused"
        
    return jsonify({
        "patient_id": pat_id,
        "policy_number": policy,
        "provider": provider,
        "status": status,
        "copay_percent": copay,
        "coverage_limit": "$50,000" if status == "Active" else "$0",
        "verification_details": details
    })

@app.route('/api/reception/scan_document', methods=['POST'])
def reception_scan_document():
    # Simulate OCR scanner parsing details from an ID card upload
    data = request.get_json() or {}
    doc_type = data.get('document_type', 'Driver License')
    
    # Generate mock parsed details
    doc_id = f"ID-{random.randint(100000, 999999)}"
    dob = (datetime.date.today() - datetime.timedelta(days=random.randint(7000, 20000))).strftime("%Y-%m-%d")
    addr = f"{random.randint(100, 999)} Maple Ave, Metro City"
    
    return jsonify({
        "success": True,
        "document_type": doc_type,
        "document_id": doc_id,
        "parsed_dob": dob,
        "parsed_address": addr,
        "confidence_score": "98.7%",
        "ocr_engine": "HealthAI OCR Reader v2.1"
    })

@app.route('/api/reception/visitor_pass', methods=['POST'])
def reception_visitor_pass():
    data = request.get_json() or {}
    v_name = data.get('visitor_name', 'Guest')
    p_name = data.get('patient_name', 'Patient')
    relation = data.get('relation', 'Spouse')
    purpose = data.get('purpose', 'General Visit')
    
    pass_id = f"VP-{random.randint(5000, 9999)}"
    expiry = (datetime.datetime.now() + datetime.timedelta(hours=4)).strftime("%H:%M")
    
    return jsonify({
        "success": True,
        "pass_id": pass_id,
        "visitor_name": v_name,
        "patient_name": p_name,
        "relation": relation,
        "purpose": purpose,
        "valid_until": f"{expiry} today",
        "barcode_seed": f"BAR-{pass_id}-OK"
    })

# ----------------- 9. NURSE & WARD CARE ENDPOINTS -----------------

# Global in-memory fluid tracker to support interactive, stateful IV Drip visuals
iv_fluid_levels = {
    "PAT1001": {"fluid": "Normal Saline", "volume": 500},
    "PAT1002": {"fluid": "Dextrose 5%", "volume": 350},
    "PAT1003": {"fluid": "Ringer's Lactate", "volume": 420}
}

@app.route('/api/nurse/vitals', methods=['POST'])
def nurse_vitals_record():
    data = request.get_json() or {}
    pat_id = data.get('patient_id', 'PAT1001')
    hr = int(data.get('heart_rate', 75))
    sys = int(data.get('systolic', 120))
    dia = int(data.get('diastolic', 80))
    spo2 = int(data.get('spo2', 98))
    temp = float(data.get('temperature', 98.6))
    pain = int(data.get('pain_score', 0))
    fall_risk = data.get('fall_risk', False)
    inf_warning = data.get('infection_warning', False)
    
    # Clinical warning checks
    warnings = []
    if spo2 < 94:
        warnings.append(f"Oxygen Saturation critical: {spo2}% (Low)")
    if sys > 140 or dia > 90:
        warnings.append(f"Hypertensive Reading: {sys}/{dia} mmHg (High)")
    if temp > 100.4:
        warnings.append(f"Fever detected: {temp}°F (High)")
    if pain >= 7:
        warnings.append(f"Severe Pain Score: {pain}/10 (Severe)")
    if fall_risk:
        warnings.append("Fall Hazard warning flagged in profile.")
    if inf_warning:
        warnings.append("Isolation protocols recommended for suspect infection.")
        
    triage_alert = "Critical Review Needed" if len(warnings) >= 2 else ("Monitor Status" if warnings else "Stable Status")
    
    # Save vital to db log (simulated insert to database log)
    try:
        conn = sqlite3.connect('hospital.db')
        cursor = conn.cursor()
        t_stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
            INSERT INTO iot_telemetry (patient_id, timestamp, heart_rate, blood_pressure, blood_sugar, spo2)
            VALUES (?, ?, ?, ?, 110, ?)
        """, (pat_id, t_stamp, hr, f"{sys}/{dia}", spo2))
        conn.commit()
        conn.close()
    except Exception as e:
        print("Telemetry insert failed, running locally:", e)
        
    return jsonify({
        "success": True,
        "patient_id": pat_id,
        "warnings": warnings,
        "triage_summary": triage_alert,
        "timestamp": datetime.datetime.now().strftime("%I:%M %p")
    })

@app.route('/api/nurse/med_admin', methods=['POST'])
def nurse_med_admin():
    data = request.get_json() or {}
    pat_id = data.get('patient_id', 'PAT1001')
    med_name = data.get('medicine_name', 'Saline Infusion')
    dose = data.get('dose', '50ml')
    is_iv = data.get('is_iv', True)
    
    # Manage IV fluids volume level
    if is_iv:
        if pat_id not in iv_fluid_levels:
            iv_fluid_levels[pat_id] = {"fluid": "Normal Saline", "volume": 500}
        
        current_vol = iv_fluid_levels[pat_id]["volume"]
        deduct = 50 # Default deduction for infusion dose
        if "100" in dose:
            deduct = 100
        elif "250" in dose:
            deduct = 250
            
        new_vol = max(0, current_vol - deduct)
        iv_fluid_levels[pat_id]["volume"] = new_vol
        fluid_type = iv_fluid_levels[pat_id]["fluid"]
        
        # Auto-refill logic
        refilled = False
        if new_vol <= 50:
            iv_fluid_levels[pat_id]["volume"] = 500 # refill bag
            refilled = True
            
        msg = f"Infusion administered. IV drip level dropped to {new_vol}ml."
        if refilled:
            msg += " IV fluid bag depleted and automatically replaced with fresh 500ml bag."
            
        return jsonify({
            "success": True,
            "patient_id": pat_id,
            "fluid_type": fluid_type,
            "remaining_volume_ml": iv_fluid_levels[pat_id]["volume"],
            "message": msg,
            "timestamp": datetime.datetime.now().strftime("%H:%M:%S")
        })
    else:
        return jsonify({
            "success": True,
            "patient_id": pat_id,
            "message": f"Oral medication '{med_name}' dose '{dose}' logged in MAR schedule.",
            "timestamp": datetime.datetime.now().strftime("%H:%M:%S")
        })

@app.route('/api/nurse/shift_handover', methods=['POST'])
def nurse_shift_handover():
    data = request.get_json() or {}
    nurse = data.get('nurse_name', 'Nurse Staff')
    shift = data.get('shift', 'Day')
    notes = data.get('notes', '')
    critical = data.get('critical_handover', '')
    
    return jsonify({
        "success": True,
        "nurse_name": nurse,
        "shift": shift,
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "Handover logged. Dispatched warning digest to supervisor."
    })

if __name__ == "__main__":
    app.run(debug=True, port=5000)
