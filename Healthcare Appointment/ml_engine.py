import os
import sqlite3
import random
import datetime
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import LabelEncoder
import joblib

random.seed(42)
np.random.seed(42)

DB_PATH = 'hospital.db'
MODEL_DIR = 'models'

os.makedirs(MODEL_DIR, exist_ok=True)

FIRST_NAMES = ["John", "Mary", "David", "Sarah", "James", "Emily", "Michael", "Jessica", "Robert", "Karen", 
               "William", "Lisa", "Richard", "Nancy", "Thomas", "Betty", "Charles", "Sandra", "Matthew", "Ashley"]
LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", 
              "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin"]
DEPARTMENTS = ["General Medicine", "Cardiology", "Neurology", "Orthopedics", "Pediatrics", "Oncology", "Gynecology", 
               "Dermatology", "ENT", "Ophthalmology", "Urology", "Nephrology", "Psychiatry", "Emergency", "ICU"]
WEATHERS = ["Sunny", "Cloudy", "Rainy", "Stormy"]
TRAFFIC_LEVELS = ["Low", "Medium", "High"]
BRANCHES = ["North Wing", "East Wing", "City Center Clinic", "Metro Hospital"]
LANGUAGES = ["English", "Spanish", "French", "Hindi", "Mandarin", "Arabic"]

# List of common medicines and stock levels
MEDICINES = [
    ("Metformin", 500, "Diabetes"),
    ("Lisinopril", 300, "Hypertension"),
    ("Atorvastatin", 450, "Cholesterol"),
    ("Albuterol", 120, "Asthma"),
    ("Aspirin", 800, "Heart Disease"),
    ("Warfarin", 150, "Anticoagulant"),
    ("Ibuprofen", 600, "Pain Relief"),
    ("Amoxicillin", 200, "Antibiotic"),
    ("Levothyroxine", 400, "Thyroid"),
    ("Omeprazole", 350, "Acid Reflux"),
    ("Insulin Glargine", 80, "Diabetes"),
    ("Gabapentin", 250, "Nerve Pain"),
    ("Losartan", 280, "Hypertension"),
    ("Sertraline", 180, "Antidepressant"),
    ("Furosemide", 220, "Edema/Kidney")
]

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes all 12 HIMS database tables."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # Drop existing tables to ensure clean rebuild
    tables_to_drop = [
        "appointments", "ehr", "pharmacy", "laboratory", "emergency", 
        "surgeries", "financials", "equipment", "staff", "iot_telemetry", 
        "patients", "doctors"
    ]
    for t in tables_to_drop:
        cursor.execute(f"DROP TABLE IF EXISTS {t};")
        
    # 1. Patients Table
    cursor.execute("""
    CREATE TABLE patients (
        patient_id TEXT PRIMARY KEY,
        name TEXT,
        age INTEGER,
        gender TEXT,
        blood_group TEXT,
        address TEXT,
        contact_number TEXT,
        emergency_contact TEXT,
        insurance_details TEXT,
        diabetes INTEGER,
        hypertension INTEGER,
        heart_disease INTEGER,
        asthma INTEGER,
        kidney_disease INTEGER,
        cancer INTEGER,
        pregnancy INTEGER,
        smoking INTEGER,
        alcohol INTEGER,
        reliability_score REAL DEFAULT 100.0,
        readmission_risk REAL DEFAULT 15.0
    );
    """)
    
    # 2. Doctors Table
    cursor.execute("""
    CREATE TABLE doctors (
        doctor_id TEXT PRIMARY KEY,
        name TEXT,
        department TEXT,
        specialization TEXT,
        qualification TEXT,
        experience INTEGER,
        license_number TEXT,
        consultation_fee REAL,
        working_hours TEXT,
        hospital_branch TEXT,
        contact_information TEXT,
        languages_spoken TEXT,
        availability_status TEXT
    );
    """)
    
    # 3. Appointments Table
    cursor.execute("""
    CREATE TABLE appointments (
        appointment_id TEXT PRIMARY KEY,
        patient_id TEXT,
        doctor_id TEXT,
        booking_date TEXT,
        appointment_date TEXT,
        appointment_time TEXT,
        waiting_days INTEGER,
        consultation_type TEXT,
        emergency INTEGER,
        follow_up INTEGER,
        previous_no_shows INTEGER,
        previous_cancellations INTEGER,
        previous_late_arrivals INTEGER,
        mobile_app_user INTEGER,
        sms_read INTEGER,
        weather TEXT,
        temperature REAL,
        traffic_congestion TEXT,
        holiday INTEGER,
        distance_km REAL,
        travel_time_min INTEGER,
        parking_available INTEGER,
        status TEXT, -- 'Show', 'No-Show', 'Cancelled', 'Scheduled'
        actual_delay_min INTEGER,
        no_show_prob REAL,
        FOREIGN KEY(patient_id) REFERENCES patients(patient_id),
        FOREIGN KEY(doctor_id) REFERENCES doctors(doctor_id)
    );
    """)
    
    # 4. EHR Table
    cursor.execute("""
    CREATE TABLE ehr (
        record_id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id TEXT,
        diagnoses TEXT,
        prescriptions TEXT,
        lab_reports TEXT,
        summary TEXT,
        discharge_summary TEXT,
        follow_up_plan TEXT,
        FOREIGN KEY(patient_id) REFERENCES patients(patient_id)
    );
    """)
    
    # 5. Pharmacy Table
    cursor.execute("""
    CREATE TABLE pharmacy (
        medicine_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        stock_level INTEGER,
        category TEXT,
        expiry_date TEXT,
        drug_interactions TEXT -- JSON string list of conflicting medicines
    );
    """)
    
    # 6. Laboratory Table
    cursor.execute("""
    CREATE TABLE laboratory (
        test_id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id TEXT,
        test_type TEXT,
        priority TEXT, -- 'Routine', 'Urgent', 'Emergency'
        status TEXT, -- 'Pending', 'In Progress', 'Completed'
        estimated_completion_min INTEGER,
        FOREIGN KEY(patient_id) REFERENCES patients(patient_id)
    );
    """)
    
    # 7. Emergency Table
    cursor.execute("""
    CREATE TABLE emergency (
        triage_id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_name TEXT,
        triage_score INTEGER, -- 1 (Urgent/Resuscitation) to 5 (Non-urgent)
        ambulance_id TEXT,
        coordinates TEXT, -- 'lat,lng'
        status TEXT -- 'En Route', 'Arrived', 'Admitted'
    );
    """)
    
    # 8. Surgery Table
    cursor.execute("""
    CREATE TABLE surgeries (
        surgery_id TEXT PRIMARY KEY,
        patient_name TEXT,
        surgeon_id TEXT,
        department TEXT,
        duration_min INTEGER,
        delay_risk_prob REAL,
        operating_theatre TEXT,
        scheduled_time TEXT,
        FOREIGN KEY(surgeon_id) REFERENCES doctors(doctor_id)
    );
    """)
    
    # 9. Financials Table
    cursor.execute("""
    CREATE TABLE financials (
        date TEXT PRIMARY KEY,
        general_revenue REAL,
        lost_revenue REAL,
        operating_cost REAL
    );
    """)
    
    # 10. Equipment Table
    cursor.execute("""
    CREATE TABLE equipment (
        equipment_id TEXT PRIMARY KEY,
        name TEXT,
        install_date TEXT,
        last_maintenance TEXT,
        error_log_count INTEGER,
        downtime_risk REAL
    );
    """)
    
    # 11. Staff Table
    cursor.execute("""
    CREATE TABLE staff (
        staff_id TEXT PRIMARY KEY,
        name TEXT,
        role TEXT, -- 'Nurse', 'Receptionist', 'Technician', 'Pharmacist'
        department TEXT,
        shift TEXT -- 'Day', 'Night'
    );
    """)
    
    # 12. IoT Telemetry Table
    cursor.execute("""
    CREATE TABLE iot_telemetry (
        telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id TEXT,
        timestamp TEXT,
        heart_rate INTEGER,
        blood_pressure TEXT,
        blood_sugar INTEGER,
        spo2 INTEGER,
        FOREIGN KEY(patient_id) REFERENCES patients(patient_id)
    );
    """)
    
    conn.commit()
    conn.close()
    print("All 12 HIMS tables initialized.")

def generate_mock_data(num_patients=200, num_appointments=1000):
    """Generates rich mock records for all tables."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print("Generating Doctors...")
    doctors = []
    doctor_ids = []
    for i in range(1, 21):
        doc_id = f"DOC{100 + i}"
        doctor_ids.append(doc_id)
        name = f"Dr. {random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        dept = DEPARTMENTS[(i - 1) % len(DEPARTMENTS)]
        spec = f"Advanced {dept}"
        qual = random.choice(["MD", "MS", "DNB", "Ph.D."])
        exp = random.randint(3, 35)
        lic = f"LIC-{random.randint(100000, 999999)}"
        fee = random.choice([300.0, 500.0, 800.0, 1200.0])
        hours = "09:00 - 17:00"
        branch = random.choice(BRANCHES)
        contact = f"+1-555-01{i:02d}"
        langs = ", ".join(random.sample(LANGUAGES, k=random.randint(1, 3)))
        status = random.choice(["Available", "Available", "On Leave", "In Surgery"])
        
        doctors.append((doc_id, name, dept, spec, qual, exp, lic, fee, hours, branch, contact, langs, status))
        
    cursor.executemany("INSERT INTO doctors VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", doctors)
    
    print("Generating Patients...")
    patients = []
    patient_ids = []
    for i in range(1, num_patients + 1):
        pat_id = f"PAT{1000 + i}"
        patient_ids.append(pat_id)
        name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        age = random.randint(0, 85)
        gender = random.choice(["Male", "Female"])
        blood = random.choice(["O+", "A+", "B+", "AB+", "O-", "A-", "B-", "AB-"])
        addr = f"{random.randint(100, 999)} Main St, Branch City"
        contact = f"+1-555-02{i:02d}"
        emergency_contact = f"+1-555-03{i:02d}"
        insurance = random.choice(["None", "Basic Health Insurance", "Premium Care Plan"])
        
        diabetes = 1 if (age > 40 and random.random() < 0.22) else 0
        hyper = 1 if (age > 45 and random.random() < 0.3) else 0
        heart = 1 if (age > 50 and random.random() < 0.15) else 0
        asthma = 1 if random.random() < 0.1 else 0
        kidney = 1 if (age > 60 and random.random() < 0.08) else 0
        cancer = 1 if (age > 50 and random.random() < 0.03) else 0
        preg = 1 if (gender == "Female" and age >= 18 and age <= 42 and random.random() < 0.15) else 0
        smoking = 1 if (age >= 18 and random.random() < 0.22) else 0
        alcohol = 1 if (age >= 18 and random.random() < 0.3) else 0
        
        # Initial reliability score
        prev_no_shows = 0 if random.random() < 0.75 else random.randint(1, 3)
        prev_canc = 0 if random.random() < 0.7 else random.randint(1, 2)
        reliability = max(10, 100 - (prev_no_shows * 15) - (prev_canc * 10))
        readmission = round(random.uniform(5.0, 45.0), 1)
        
        patients.append((pat_id, name, age, gender, blood, addr, contact, emergency_contact, insurance, 
                         diabetes, hyper, heart, asthma, kidney, cancer, preg, smoking, alcohol, reliability, readmission))
                         
    cursor.executemany("INSERT INTO patients VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", patients)
    
    print("Generating Pharmacy Stock...")
    pharmacy_stock = []
    # Seed interactions
    interactions_map = {
        "Metformin": '["Atorvastatin"]',
        "Warfarin": '["Aspirin", "Ibuprofen"]',
        "Aspirin": '["Warfarin", "Ibuprofen"]',
        "Ibuprofen": '["Warfarin", "Aspirin"]',
    }
    for idx, med in enumerate(MEDICINES):
        med_name, stock, category = med
        exp_date = (datetime.date.today() + datetime.timedelta(days=random.randint(180, 720))).strftime("%Y-%m-%d")
        conflict = interactions_map.get(med_name, '[]')
        pharmacy_stock.append((med_name, stock, category, exp_date, conflict))
        
    cursor.executemany("INSERT INTO pharmacy (name, stock_level, category, expiry_date, drug_interactions) VALUES (?, ?, ?, ?, ?)", pharmacy_stock)
    
    print("Generating EHR Records...")
    ehr_records = []
    for pat_id in patient_ids:
        # Retrieve patient details from list
        p_idx = int(pat_id.replace("PAT", "")) - 1001
        p_data = patients[p_idx]
        p_name = p_data[1]
        p_age = p_data[2]
        
        diagnoses_list = []
        presc_list = []
        if p_data[9]: # diabetes
            diagnoses_list.append("Type 2 Diabetes Mellitus")
            presc_list.append("Metformin 500mg daily")
        if p_data[10]: # hypertension
            diagnoses_list.append("Essential Hypertension")
            presc_list.append("Lisinopril 10mg daily")
        if p_data[11]: # heart
            diagnoses_list.append("Coronary Artery Disease")
            presc_list.append("Aspirin 81mg daily")
        if p_data[12]: # asthma
            diagnoses_list.append("Bronchial Asthma")
            presc_list.append("Albuterol Inhaler as needed")
            
        if not diagnoses_list:
            diagnoses_list.append("Routine Health Maintenance Checkup")
            presc_list.append("Multivitamins daily")
            
        diagnoses_str = ", ".join(diagnoses_list)
        presc_str = ", ".join(presc_list)
        
        lab_reports = "CBC: Normal, Lipid Panel: Stable, HbA1c: " + ("7.8%" if p_data[9] else "5.4%")
        summary = f"Patient {p_name} ({p_age}y) evaluated for {diagnoses_str}. Compliance with medication {presc_str} noted."
        discharge = f"Patient discharged in stable condition. Continue home therapy."
        follow = f"Follow up in 2 weeks for vitals re-evaluation."
        
        ehr_records.append((pat_id, diagnoses_str, presc_str, lab_reports, summary, discharge, follow))
        
    cursor.executemany("INSERT INTO ehr (patient_id, diagnoses, prescriptions, lab_reports, summary, discharge_summary, follow_up_plan) VALUES (?, ?, ?, ?, ?, ?, ?)", ehr_records)
    
    print("Generating Lab Orders...")
    lab_types = ["Complete Blood Count", "Blood Glucose Check", "Lipid Profile", "ECG", "Liver Function Test"]
    lab_orders = []
    for i in range(1, 31):
        pat_id = random.choice(patient_ids)
        test = random.choice(lab_types)
        priority = random.choice(["Routine", "Routine", "Urgent", "Emergency"])
        status = random.choice(["Pending", "In Progress", "Completed"])
        est_min = 120 if priority == "Routine" else (45 if priority == "Urgent" else 15)
        lab_orders.append((pat_id, test, priority, status, est_min))
        
    cursor.executemany("INSERT INTO laboratory (patient_id, test_type, priority, status, estimated_completion_min) VALUES (?, ?, ?, ?, ?)", lab_orders)
    
    print("Generating Emergency Queue...")
    emergency_items = []
    for i in range(1, 8):
        pat_name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        score = random.randint(1, 5) # 1 highest priority
        if i == 1:
            amb_id = "AMB-12"
        elif i == 2:
            amb_id = "AMB-55"
        else:
            amb_id = f"AMB-{random.randint(10, 99)}"
        coords = f"40.7{random.randint(100, 150)},-74.0{random.randint(0, 120)}"
        status = random.choice(["En Route", "Arrived", "Admitted"])
        emergency_items.append((pat_name, score, amb_id, coords, status))
        
    cursor.executemany("INSERT INTO emergency (patient_name, triage_score, ambulance_id, coordinates, status) VALUES (?, ?, ?, ?, ?)", emergency_items)
    
    print("Generating Surgery Schedule...")
    surgery_list = []
    for i in range(1, 11):
        s_id = f"SURG-{1000 + i}"
        pat_name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        doc_id = random.choice(doctor_ids)
        # Find doc's department
        d_idx = int(doc_id.replace("DOC", "")) - 101
        dept = doctors[d_idx][2]
        duration = random.randint(30, 240)
        delay_risk = round(random.uniform(0.1, 0.95), 2)
        ot = f"OT-Room {random.randint(1, 5)}"
        sch_time = f"{(10+i):02d}:30"
        
        surgery_list.append((s_id, pat_name, doc_id, dept, duration, delay_risk, ot, sch_time))
        
    cursor.executemany("INSERT INTO surgeries VALUES (?, ?, ?, ?, ?, ?, ?, ?)", surgery_list)
    
    print("Generating Operational Staff Directory...")
    staff_roles = [("Nurse", "ICU"), ("Nurse", "General Medicine"), ("Technician", "Radiology"), 
                   ("Pharmacist", "Pharmacy"), ("Receptionist", "Emergency")]
    staff_list = []
    for i in range(1, 36):
        s_id = f"STF{500 + i}"
        name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        role, dept = random.choice(staff_roles)
        shift = random.choice(["Day", "Night"])
        staff_list.append((s_id, name, role, dept, shift))
        
    cursor.executemany("INSERT INTO staff VALUES (?, ?, ?, ?, ?)", staff_list)
    
    print("Generating Medical Equipment Monitor...")
    equipments = ["MRI Scanner A", "CT Scanner B", "Digital X-Ray", "Ventilator V1", "Ventilator V2", "ECG Machine X"]
    eq_list = []
    for idx, eq in enumerate(equipments):
        eq_id = f"EQ-10{idx}"
        install = "2022-04-12"
        last_m = (datetime.date.today() - datetime.timedelta(days=random.randint(10, 60))).strftime("%Y-%m-%d")
        error_logs = random.randint(0, 8)
        risk = round(error_logs * 0.12 + random.uniform(0.01, 0.1), 2)
        eq_list.append((eq_id, eq, install, last_m, error_logs, risk))
        
    cursor.executemany("INSERT INTO equipment VALUES (?, ?, ?, ?, ?, ?)", eq_list)
    
    print("Generating Financial Records...")
    finance_records = []
    start_date = datetime.date.today() - datetime.timedelta(days=30)
    for i in range(30):
        f_date = (start_date + datetime.timedelta(days=i)).strftime("%Y-%m-%d")
        rev = round(22000 + random.uniform(-4000, 8000), 2)
        lost = round(3200 + random.uniform(-1000, 2000), 2)
        cost = round(rev * 0.65 + random.uniform(-500, 500), 2)
        finance_records.append((f_date, rev, lost, cost))
        
    cursor.executemany("INSERT INTO financials VALUES (?, ?, ?, ?)", finance_records)
    
    print("Generating live IoT smartwatch vital loops...")
    iot_list = []
    for pat_id in patient_ids[:10]: # seed live loops for first 10 patients
        for h in range(5):
            t_stamp = (datetime.datetime.now() - datetime.timedelta(minutes=h*5)).strftime("%Y-%m-%d %H:%M:%S")
            hr = random.randint(65, 95)
            bp = f"{random.randint(110, 138)}/{random.randint(70, 88)}"
            bs = random.randint(85, 130)
            spo2 = random.randint(96, 100)
            iot_list.append((pat_id, t_stamp, hr, bp, bs, spo2))
            
    cursor.executemany("INSERT INTO iot_telemetry (patient_id, timestamp, heart_rate, blood_pressure, blood_sugar, spo2) VALUES (?, ?, ?, ?, ?, ?)", iot_list)

    # 13. Historical Appointments (same logic as before, mapped to the expanded schema)
    print("Generating Historical Appointments...")
    appointments = []
    app_start = datetime.date(2026, 1, 1)
    
    for i in range(1, num_appointments + 1):
        app_id = f"APP{20000 + i}"
        pat_id = random.choice(patient_ids)
        doc_id = random.choice(doctor_ids)
        
        # Read patient index
        p_idx = int(pat_id.replace("PAT", "")) - 1001
        p_data = patients[p_idx]
        p_age = p_data[2]
        p_gender = p_data[3]
        
        days_offset = random.randint(0, 160)
        app_date = app_start + datetime.timedelta(days=days_offset)
        
        emergency = 1 if random.random() < 0.06 else 0
        follow_up = 1 if random.random() < 0.22 else 0
        
        if emergency:
            waiting_days = 0
            booking_date = app_date
        else:
            waiting_days = random.choice([0, 1, 3, 5, 7, 14])
            booking_date = app_date - datetime.timedelta(days=waiting_days)
            
        app_date_str = app_date.strftime("%Y-%m-%d")
        booking_date_str = booking_date.strftime("%Y-%m-%d")
        
        hour = random.randint(9, 16)
        minute = random.choice([0, 30])
        app_time = f"{hour:02d}:{minute:02d}"
        consult_type = random.choice(["In-Person", "In-Person", "Video"])
        
        prev_no_shows = 0 if random.random() < 0.72 else random.randint(1, 3)
        prev_canc = 0 if random.random() < 0.7 else random.randint(1, 2)
        prev_late = 0 if random.random() < 0.6 else random.randint(1, 4)
        
        mobile_app = 1 if p_age < 55 and random.random() < 0.7 else 0
        sms_read = 1 if random.random() < 0.8 else 0
        weather = np.random.choice(WEATHERS, p=[0.55, 0.25, 0.15, 0.05])
        temp = round(22.0 + random.uniform(-10.0, 15.0), 1)
        traffic = np.random.choice(TRAFFIC_LEVELS, p=[0.4, 0.4, 0.2])
        holiday = 1 if app_date.weekday() >= 5 or random.random() < 0.05 else 0
        
        distance = round(random.uniform(0.5, 30.0), 1)
        travel_time = int(distance * (1.8 if traffic == "High" else 1.2) + random.randint(3, 8))
        parking = 1 if random.random() < 0.75 else 0
        
        # Risk score calculation
        risk_score = 0.0
        risk_score += prev_no_shows * 0.4
        risk_score += prev_canc * 0.15
        risk_score += waiting_days * 0.05
        if weather in ["Rainy", "Stormy"]:
            risk_score += 0.5
            if distance > 15:
                risk_score += 0.3
        if traffic == "High":
            risk_score += 0.35
        if not sms_read:
            risk_score += 0.25
        if emergency:
            risk_score -= 1.4
            
        p_no_show = 1 / (1 + np.exp(-(risk_score - 2.4)))
        p_no_show = float(np.clip(p_no_show, 0.03, 0.97))
        
        status_rand = random.random()
        if emergency:
            status = "Show"
        elif status_rand < p_no_show:
            status = "No-Show"
        elif status_rand < p_no_show + 0.12:
            status = "Cancelled"
        else:
            status = "Show"
            
        if status == "Show":
            actual_delay = int(10 + (20 if traffic == "High" else 0) + random.randint(0, 25))
        else:
            actual_delay = 0
            
        appointments.append((
            app_id, pat_id, doc_id, booking_date_str, app_date_str, app_time, waiting_days,
            consult_type, emergency, follow_up, prev_no_shows, prev_canc, prev_late,
            mobile_app, sms_read, weather, temp, traffic, holiday, distance, travel_time,
            parking, status, actual_delay, p_no_show
        ))
        
    cursor.executemany("""
    INSERT INTO appointments VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, appointments)
    
    conn.commit()
    conn.close()
    print("Database seeding fully completed.")

def preprocess_and_train():
    """Reads SQLite database, builds classification/regression models."""
    conn = get_db_connection()
    
    # Read appointments joined with patient age/gender and doctor specialties
    query = """
    SELECT 
        a.*, 
        p.age, p.gender, p.insurance_details as insurance,
        p.diabetes, p.hypertension, p.heart_disease, p.asthma, p.kidney_disease, p.cancer, p.pregnancy, p.smoking, p.alcohol,
        d.department, d.experience as doc_exp
    FROM appointments a
    JOIN patients p ON a.patient_id = p.patient_id
    JOIN doctors d ON a.doctor_id = d.doctor_id
    WHERE a.status != 'Cancelled' AND a.status != 'Scheduled'
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    if df.empty:
        print("No historical appointments found to train on.")
        return
        
    print(f"Loaded {len(df)} records for training.")
    
    df['label'] = (df['status'] == 'No-Show').astype(int)
    
    # Feature Engineering
    df['app_date_dt'] = pd.to_datetime(df['appointment_date'])
    df['day_of_week'] = df['app_date_dt'].dt.dayofweek
    df['month'] = df['app_date_dt'].dt.month
    df['hour'] = df['appointment_time'].apply(lambda x: int(x.split(':')[0]))
    df['is_weekend'] = df['day_of_week'].apply(lambda x: 1 if x >= 5 else 0)
    
    categorical_cols = ['gender', 'consultation_type', 'weather', 'traffic_congestion', 'department']
    encoders = {}
    
    for col in categorical_cols:
        le = LabelEncoder()
        df[col] = le.fit_transform(df[col].astype(str))
        encoders[col] = le
        
    feature_cols = [
        'age', 'gender', 'waiting_days', 'consultation_type', 'emergency', 'follow_up',
        'previous_no_shows', 'previous_cancellations', 'previous_late_arrivals',
        'mobile_app_user', 'sms_read', 'weather', 'temperature', 'traffic_congestion',
        'holiday', 'distance_km', 'travel_time_min', 'parking_available',
        'diabetes', 'hypertension', 'heart_disease', 'asthma', 'kidney_disease', 'cancer',
        'pregnancy', 'smoking', 'alcohol', 'doc_exp', 'day_of_week', 'month', 'hour', 'is_weekend'
    ]
    
    X = df[feature_cols]
    y_class = df['label']
    
    X_train_c, X_test_c, y_train_c, y_test_c = train_test_split(X, y_class, test_size=0.2, random_state=42)
    
    clf = RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42)
    clf.fit(X_train_c, y_train_c)
    acc = clf.score(X_test_c, y_test_c)
    print(f"Classifier Accuracy: {acc:.4f}")
    
    # Regressor for Wait Times
    df_show = df[df['status'] == 'Show']
    X_reg = df_show[feature_cols]
    y_reg = df_show['actual_delay_min']
    
    X_train_r, X_test_r, y_train_r, y_test_r = train_test_split(X_reg, y_reg, test_size=0.2, random_state=42)
    reg = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
    reg.fit(X_train_r, y_train_r)
    r2 = reg.score(X_test_r, y_test_r)
    print(f"Regressor R2 Score: {r2:.4f}")
    
    # Save Models
    joblib.dump(clf, os.path.join(MODEL_DIR, 'no_show_classifier.joblib'))
    joblib.dump(reg, os.path.join(MODEL_DIR, 'delay_regressor.joblib'))
    joblib.dump(encoders, os.path.join(MODEL_DIR, 'encoders.joblib'))
    joblib.dump(feature_cols, os.path.join(MODEL_DIR, 'feature_cols.joblib'))
    
    print("Models and Encoders successfully trained and saved.")

def explain_prediction(features_dict):
    """Generates simple local SHAP-like contributions for prediction requests."""
    base_rate = 22
    contributions = []
    
    prev_no_shows = features_dict.get('previous_no_shows', 0)
    waiting_days = features_dict.get('waiting_days', 0)
    weather = features_dict.get('weather', 'Sunny')
    distance = features_dict.get('distance_km', 5.0)
    traffic = features_dict.get('traffic_congestion', 'Low')
    holiday = features_dict.get('holiday', 0)
    sms_read = features_dict.get('sms_read', 1)
    emergency = features_dict.get('emergency', 0)
    age = features_dict.get('age', 30)
    
    if prev_no_shows > 0:
        contributions.append({"feature": "Previous No-shows", "value": f"{prev_no_shows} times", "impact": 15 * prev_no_shows})
    if waiting_days > 7:
        contributions.append({"feature": "Long Waiting Days", "value": f"{waiting_days} days", "impact": min(25, int(waiting_days * 1.5))})
    if weather in ["Rainy", "Stormy"]:
        contributions.append({"feature": "Rain/Storm Forecast", "value": weather, "impact": 12 if weather == "Rainy" else 20})
    if distance > 15:
        contributions.append({"feature": "Long Distance to Hospital", "value": f"{distance} km", "impact": int(distance * 0.4)})
    if traffic == "High":
        contributions.append({"feature": "Traffic Congestion", "value": "High", "impact": 10})
    if holiday:
        contributions.append({"feature": "Holiday Booking", "value": "Yes", "impact": 8})
    if not sms_read:
        contributions.append({"feature": "SMS Not Read", "value": "Unread", "impact": 15})
        
    if emergency:
        contributions.append({"feature": "Emergency Case", "value": "Yes", "impact": -35})
    if age > 60:
        contributions.append({"feature": "Senior Citizen", "value": f"{age} yrs", "impact": -8})
    if features_dict.get('mobile_app_user', 0):
        contributions.append({"feature": "Mobile App Active", "value": "Yes", "impact": -6})
        
    sub_total = base_rate + sum(c['impact'] for c in contributions)
    pred_prob = int(np.clip(sub_total, 2, 98))
    
    for c in contributions:
        c['impact'] = round(c['impact'], 1)
        
    return pred_prob, contributions

# Symptom to specialty mapping for Doctor Recommendations
SYMPTOM_MAP = {
    "chest pain": "Cardiology",
    "chest tightness": "Cardiology",
    "shortness of breath": "Cardiology",
    "headache": "Neurology",
    "seizures": "Neurology",
    "dizziness": "Neurology",
    "joint pain": "Orthopedics",
    "fracture": "Orthopedics",
    "back pain": "Orthopedics",
    "child fever": "Pediatrics",
    "pediatric cough": "Pediatrics",
    "skin rash": "Dermatology",
    "itching": "Dermatology",
    "pregnancy": "Gynecology",
    "maternity check": "Gynecology",
    "cough": "General Medicine",
    "fever": "General Medicine",
    "flu symptoms": "General Medicine"
}

# Drug alternatives mappings for stock warning or interaction validation
DRUG_ALTERNATIVES = {
    "Lisinopril": "Losartan",
    "Warfarin": "Clopidogrel",
    "Aspirin": "Clopidogrel",
    "Metformin": "Glipizide",
    "Ibuprofen": "Acetaminophen"
}

def get_radiology_metadata(patient_id):
    # Generates a stable simulated X-ray/MRI segmentation depending on patient ID
    import random
    pid_num = 1000
    try:
        pid_num = int(patient_id.replace("PAT", "100"))
    except:
        pass
    
    rnd = random.Random(pid_num)
    study_type = rnd.choice(["Chest X-Ray", "Brain MRI", "Knee CT Scan"])
    
    if study_type == "Chest X-Ray":
        findings = "Detected mild opacity in right lung lower lobe. Suggested clinical follow-up for consolidation / atypical infection."
        segmentation = {"x": 220, "y": 80, "r": 35}
        abnormal = True
    elif study_type == "Brain MRI":
        findings = "Simulated focal lesion detected in left temporal lobe (size ~12mm). No mass effect or midline shift."
        segmentation = {"x": 130, "y": 90, "r": 25}
        abnormal = True
    else:
        findings = "Osseous structures appear intact. Trace joint effusion in lateral patellofemoral compartment."
        segmentation = {"x": 0, "y": 0, "r": 0}
        abnormal = False
        
    return {
        "patient_id": patient_id,
        "study_type": study_type,
        "preliminary_findings": findings,
        "abnormality_detected": abnormal,
        "segmentation_overlay": segmentation
    }

if __name__ == "__main__":
    print("Initializing Hospital Database schemas...")
    init_db()
    print("Generating comprehensive seeded records...")
    generate_mock_data()
    print("Training models...")
    preprocess_and_train()
    print("Complete seed and training successful.")
