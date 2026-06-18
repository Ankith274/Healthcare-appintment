document.addEventListener('DOMContentLoaded', () => {
    // Current date display
    const dateOptions = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
    document.getElementById('current-date-str').textContent = new Date().toLocaleDateString('en-US', dateOptions);

    // Tab Navigation
    const navItems = document.querySelectorAll('.nav-item');
    const tabContents = document.querySelectorAll('.tab-content');
    const pageTitle = document.getElementById('page-title');
    const pageSubtitle = document.getElementById('page-subtitle');

    const titleMapping = {
        'dashboard': { title: 'Hospital Operations Dashboard', subtitle: 'Real-time scheduling and operational insights' },
        'reception': { title: 'Walk-in Registration & Triage Reception', subtitle: 'Token generation, biometric face checks, insurance verification, and visitor pass printing' },
        'emergency': { title: 'Emergency Department & ICU Control', subtitle: 'Active ambulance GPS telemetry, triage queues, and bed availability' },
        'surgeries': { title: 'Surgery Schedule & Delays Planner', subtitle: 'Operating theatre booking slots and machine learning delay warning indicators' },
        'ehr': { title: 'Electronic Health Records AI Summarizer', subtitle: 'Detailed clinical diagnostic profiles and AI note consolidation' },
        'nurse': { title: 'Nurse Ward Management & Bedside Monitoring', subtitle: 'Log patient vitals, check clinical risk flags, administer IV fluids, and register shift handovers' },
        'diagnostics': { title: 'AI Chronic Disease Diagnostics', subtitle: 'Screen patient vitals to forecast diabetes, stroke, and cardiovascular risk' },
        'telemedicine': { title: 'Telehealth Consultation & IoT Vitals', subtitle: 'Live patient smartwatch telemetry stream and video diagnostics panel' },
        'pharmacy': { title: 'Pharmacy Inventory & Interactions Audit', subtitle: 'Medicine demand forecasts and drug conflict checking reports' },
        'laboratory': { title: 'Laboratory Orders & triaged queues', subtitle: 'Pending medical blood works sorted by clinical urgency levels' },
        'equipment': { title: 'Equipment Downtime Predictor', subtitle: 'Predictive maintenance logs for MRI, CT scanners, and ventilators' },
        'doctors': { title: 'Specialist Performance & Analytics', subtitle: 'Workload volumes, speed, and patient satisfaction ratings' },
        'staff': { title: 'Staffing Shift Roster Forecaster', subtitle: 'Department staff schedules and shift workload warnings' },
        'finance': { title: 'Hospital Profitability & Financials', subtitle: 'Daily revenue records, operational cost charts, and no-show financial leakages' },
        'chatbot': { title: 'AI Assistant & Speech Assistant', subtitle: 'Enterprise HIMS speech-to-text simulator' },
        'security': { title: 'Role-Based Access Control & Security Auditing', subtitle: 'Audit system activity logs, assign granular permissions, and track active sessions' },
        'settings': { title: 'HIMS Global Configurations & Disaster Recovery', subtitle: 'Manage hospital profile settings, database backups, and custom dashboard themes' }
    };

    // Keep track of charts
    let trendChart = null;
    let densityChart = null;
    let financeChart = null;

    // Track active loops
    let iotInterval = null;
    let ecgAnimationId = null;
    let emergencyInterval = null;

    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const tabId = item.getAttribute('data-tab');
            
            navItems.forEach(n => n.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            item.classList.add('active');
            document.getElementById(tabId).classList.add('active');
            
            pageTitle.textContent = titleMapping[tabId].title;
            pageSubtitle.textContent = titleMapping[tabId].subtitle;
            
            // Terminate telemetry loops if leaving telemedicine tab
            if (tabId !== 'telemedicine') {
                clearInterval(iotInterval);
                cancelAnimationFrame(ecgAnimationId);
                iotInterval = null;
                ecgAnimationId = null;
            }

            // Terminate emergency loop if leaving emergency tab
            if (tabId !== 'emergency') {
                clearInterval(emergencyInterval);
                emergencyInterval = null;
            }

            // Route tab loaders
            if (tabId === 'dashboard') loadDashboardData();
            else if (tabId === 'reception') loadReceptionInit();
            else if (tabId === 'emergency') {
                loadEmergencyData();
                if (!emergencyInterval) {
                    emergencyInterval = setInterval(loadEmergencyData, 2500);
                }
            }
            else if (tabId === 'surgeries') loadSurgeriesData();
            else if (tabId === 'ehr') loadEhrInit();
            else if (tabId === 'nurse') loadNurseInit();
            else if (tabId === 'telemedicine') startTelemetry();
            else if (tabId === 'pharmacy') loadPharmacyData();
            else if (tabId === 'laboratory') loadLaboratoryData();
            else if (tabId === 'equipment') loadEquipmentData();
            else if (tabId === 'doctors') loadDoctorsData();
            else if (tabId === 'staff') loadStaffData();
            else if (tabId === 'finance') loadFinanceData();
            else if (tabId === 'security') loadSecurityData();
        });
    });

    // ----------------- 1. DASHBOARD LOAD -----------------
    function loadDashboardData() {
        fetch('/api/dashboard_kpis')
            .then(res => res.json())
            .then(data => {
                document.getElementById('kpi-total').textContent = data.total_appointments.toLocaleString();
                document.getElementById('kpi-noshow').textContent = data.no_show_rate + '%';
                document.getElementById('kpi-delay').textContent = data.avg_waiting_time_min + ' min';
                document.getElementById('kpi-revenue').textContent = '$' + data.revenue_saved.toLocaleString();
                
                // Live Alerts
                const alertsBody = document.getElementById('live-warnings-tbody');
                alertsBody.innerHTML = '';
                data.alerts.forEach(alert => {
                    const row = `
                        <tr style="border-bottom:1px solid var(--glass-border);">
                            <td style="padding:10px 8px; font-weight:600; color:var(--primary);">${alert.time}</td>
                            <td>${alert.patient}</td>
                            <td>${alert.department}</td>
                            <td><span style="color:var(--danger); font-weight:600;">${alert.risk}</span></td>
                            <td><span class="action-badge">${alert.action}</span></td>
                        </tr>
                    `;
                    alertsBody.insertAdjacentHTML('beforeend', row);
                });

                // Charts
                if (trendChart) trendChart.destroy();
                const trendCtx = document.getElementById('monthlyTrendChart').getContext('2d');
                trendChart = new Chart(trendCtx, {
                    type: 'line',
                    data: {
                        labels: data.monthly_trends.map(t => t.month),
                        datasets: [
                            { label: 'No-Show Rate (%)', data: data.monthly_trends.map(t => t.rate), borderColor: '#f43f5e', backgroundColor: 'rgba(244, 63, 94, 0.1)', fill: true, tension: 0.3, yAxisID: 'y1' },
                            { label: 'Total Bookings', data: data.monthly_trends.map(t => t.total), borderColor: '#6366f1', backgroundColor: 'rgba(99, 102, 241, 0.1)', fill: true, tension: 0.3, yAxisID: 'y2' }
                        ]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        scales: {
                            y1: { display: true, position: 'left' },
                            y2: { display: true, position: 'right', grid: { drawOnChartArea: false } }
                        }
                    }
                });

                if (densityChart) densityChart.destroy();
                const densityCtx = document.getElementById('deptDensityChart').getContext('2d');
                densityChart = new Chart(densityCtx, {
                    type: 'doughnut',
                    data: {
                        labels: data.department_statistics.map(d => d.department),
                        datasets: [{
                            data: data.department_statistics.map(d => d.count),
                            backgroundColor: ['#6366f1', '#a855f7', '#10b981', '#f59e0b', '#f43f5e', '#3b82f6', '#ec4899', '#14b8a6', '#f97316'],
                            borderWidth: 1, borderColor: 'rgba(255, 255, 255, 0.1)'
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { position: 'right', labels: { boxWidth: 10 } } }
                    }
                });
            });
    }

    loadDashboardData(); // Initial load

    // ----------------- 2. EMERGENCY & ICU LOAD -----------------
    function loadEmergencyData() {
        const baseLat = 40.7128;
        const baseLng = -74.0060;

        fetch('/api/ops/emergency')
            .then(res => res.json())
            .then(data => {
                document.getElementById('active-icu-val').textContent = `${data.active_icu_occupancy} / 30`;
                document.getElementById('active-general-val').textContent = `${data.active_general_occupancy} / 120`;
                
                const triageBody = document.getElementById('emergency-tbody');
                triageBody.innerHTML = '';
                data.triage_queue.forEach(q => {
                    let scoreBadge = `<span style="color:var(--danger); font-weight:600;">Level ${q.triage_score} (Urgent)</span>`;
                    if (q.triage_score > 3) scoreBadge = `<span style="color:var(--success); font-weight:500;">Level ${q.triage_score} (Routine)</span>`;
                    else if (q.triage_score === 3) scoreBadge = `<span style="color:var(--warning); font-weight:500;">Level ${q.triage_score} (Medium)</span>`;

                    const row = `
                        <tr>
                            <td style="padding:10px 8px; font-weight:600;">${q.patient_name}</td>
                            <td>${scoreBadge}</td>
                            <td>${q.ambulance_id}</td>
                            <td><span class="action-badge" style="background:rgba(245,158,11,0.1); color:var(--warning); border-color:rgba(245,158,11,0.2)">${q.status}</span></td>
                        </tr>
                    `;
                    triageBody.insertAdjacentHTML('beforeend', row);

                    // Update GPS markers and telemetry for AMB-12 and AMB-55
                    if (q.ambulance_id === 'AMB-12' || q.ambulance_id === 'AMB-55') {
                        const parts = q.coordinates.split(',');
                        if (parts.length === 2) {
                            const lat = parseFloat(parts[0]);
                            const lng = parseFloat(parts[1]);
                            
                            // Calculate top/left percentages
                            const topPct = 100 - ((lat - 40.7000) / 0.0300) * 100;
                            const leftPct = ((lng - (-74.0200)) / 0.0400) * 100;
                            
                            const marker = document.getElementById(`amb-${q.ambulance_id}`);
                            if (marker) {
                                marker.style.top = `${topPct}%`;
                                marker.style.left = `${leftPct}%`;
                            }
                            
                            // Calculate distance in km
                            const deltaLat = lat - baseLat;
                            const deltaLng = lng - baseLng;
                            const distance = 111 * Math.sqrt(deltaLat * deltaLat + deltaLng * deltaLng);
                            
                            // Speed: AMB-12 is 65 km/h, AMB-55 is 48 km/h
                            const speed = q.ambulance_id === 'AMB-12' ? 65 : 48;
                            
                            // ETA in minutes
                            const eta = (distance / speed) * 60;
                            
                            // Update telemetry elements
                            const coordsEl = document.getElementById(`coords-${q.ambulance_id}`);
                            const distEl = document.getElementById(`dist-${q.ambulance_id}`);
                            const etaEl = document.getElementById(`eta-${q.ambulance_id}`);
                            const stateEl = document.getElementById(`state-${q.ambulance_id}`);
                            
                            if (coordsEl) coordsEl.textContent = `${lat.toFixed(4)}, ${lng.toFixed(4)}`;
                            if (distEl) distEl.textContent = `${distance.toFixed(2)} km`;
                            if (etaEl) {
                                if (q.status === 'Arrived' || q.status === 'Admitted' || distance < 0.02) {
                                    etaEl.textContent = 'Arrived';
                                    etaEl.style.color = 'var(--success)';
                                } else {
                                    etaEl.textContent = `${eta.toFixed(1)} mins`;
                                    etaEl.style.color = 'var(--warning)';
                                }
                            }
                            if (stateEl) {
                                stateEl.textContent = q.status;
                                if (q.status === 'En Route') {
                                    stateEl.style.background = 'rgba(59, 130, 246, 0.1)';
                                    stateEl.style.color = 'var(--blue)';
                                    stateEl.style.borderColor = 'rgba(59, 130, 246, 0.2)';
                                } else if (q.status === 'Arrived') {
                                    stateEl.style.background = 'rgba(16, 185, 129, 0.1)';
                                    stateEl.style.color = 'var(--success)';
                                    stateEl.style.borderColor = 'rgba(16, 185, 129, 0.2)';
                                } else {
                                    stateEl.style.background = 'rgba(239, 68, 68, 0.1)';
                                    stateEl.style.color = 'var(--danger)';
                                    stateEl.style.borderColor = 'rgba(239, 68, 68, 0.2)';
                                }
                            }
                        }
                    }
                });
            });
    }

    // ----------------- 3. SURGERIES SCHEDULES -----------------
    function loadSurgeriesData() {
        fetch('/api/ops/surgeries')
            .then(res => res.json())
            .then(data => {
                const tbody = document.getElementById('surgeries-tbody');
                tbody.innerHTML = '';
                data.forEach(s => {
                    const delayRiskPercent = intPercent(s.delay_risk_prob);
                    const riskColor = s.delay_risk_prob > 0.6 ? 'var(--danger)' : (s.delay_risk_prob > 0.3 ? 'var(--warning)' : 'var(--success)');
                    const row = `
                        <tr>
                            <td style="padding:12px 8px; font-weight:600; color:var(--primary);">${s.operating_theatre}</td>
                            <td>${s.patient_name}</td>
                            <td>${s.surgeon_name}</td>
                            <td>${s.department}</td>
                            <td>${s.duration_min} min</td>
                            <td><strong style="color:${riskColor}">${delayRiskPercent}% Risk</strong></td>
                            <td><span class="action-badge">${s.scheduled_time}</span></td>
                        </tr>
                    `;
                    tbody.insertAdjacentHTML('beforeend', row);
                });
            });
    }

    // Helper percent converters
    function intPercent(prob) {
        return Math.round(prob * 100);
    }

    // ----------------- 4. EHR PORTAL -----------------
    const patientSelect = document.getElementById('ehr-patient-select');
    
    function loadEhrInit() {
        if (patientSelect.children.length === 0) {
            fetch('/api/clinical/patient_list')
                .then(res => res.json())
                .then(patients => {
                    patients.forEach(p => {
                        const opt = document.createElement('option');
                        opt.value = p.patient_id;
                        opt.textContent = `${p.name} (${p.patient_id})`;
                        patientSelect.appendChild(opt);
                    });
                    loadPatientEhr();
                });
        } else {
            loadPatientEhr();
        }
    }

    document.getElementById('load-ehr-btn').addEventListener('click', loadPatientEhr);

    function loadPatientEhr() {
        const patId = patientSelect.value || 'PAT1001';
        fetch(`/api/clinical/patient_ehr?patient_id=${patId}`)
            .then(res => res.json())
            .then(data => {
                document.getElementById('ehr-placeholder').style.display = 'none';
                document.getElementById('ehr-dashboard').style.display = 'grid';

                // Profile details
                document.getElementById('ehr-p-name').textContent = data.patient.name;
                document.getElementById('ehr-p-age-gender').textContent = `${data.patient.age}y / ${data.patient.gender}`;
                document.getElementById('ehr-p-blood').textContent = data.patient.blood_group;
                document.getElementById('ehr-p-addr').textContent = data.patient.address;
                document.getElementById('ehr-p-ins').textContent = data.patient.insurance_details;
                document.getElementById('ehr-p-emergency').textContent = data.patient.emergency_contact;

                // Diagnoses and summaries
                document.getElementById('ehr-diagnoses').textContent = data.ehr.diagnoses;
                document.getElementById('ehr-prescriptions').textContent = data.ehr.prescriptions;
                document.getElementById('ehr-reports').textContent = data.ehr.lab_reports;
                document.getElementById('ehr-followup').textContent = data.ehr.follow_up_plan;
                
                // Summarizer box
                document.getElementById('ehr-ai-summary').textContent = data.ai_summary_highlights;
                
                // Fetch AI Clinical Guidelines
                fetch('/api/clinical/clinical_guidelines', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ patient_id: patId })
                })
                .then(r => r.json())
                .then(guidelines => {
                    const allergiesEl = document.getElementById('cds-allergies');
                    allergiesEl.textContent = guidelines.allergy_alerts;
                    if (guidelines.allergy_alerts !== "No documented drug contraindications.") {
                        allergiesEl.style.color = "var(--danger)";
                        allergiesEl.style.fontWeight = "600";
                    } else {
                        allergiesEl.style.color = "var(--text-secondary)";
                        allergiesEl.style.fontWeight = "normal";
                    }

                    const guideList = document.getElementById('cds-guidelines-list');
                    guideList.innerHTML = '';
                    guidelines.treatment_guidelines.forEach(g => {
                        guideList.insertAdjacentHTML('beforeend', `<li><i class="fa-solid fa-circle" style="font-size:6px; color:var(--warning); margin-right:8px; vertical-align:middle;"></i>${g}</li>`);
                    });

                    const compList = document.getElementById('cds-complications-list');
                    compList.innerHTML = '';
                    if (guidelines.potential_complications.length === 0) {
                        compList.innerHTML = '<li><i class="fa-solid fa-circle" style="font-size:6px; color:var(--success); margin-right:8px; vertical-align:middle;"></i>Low risk of complications flagged.</li>';
                    } else {
                        guidelines.potential_complications.forEach(c => {
                            compList.insertAdjacentHTML('beforeend', `<li><i class="fa-solid fa-circle" style="font-size:6px; color:var(--danger); margin-right:8px; vertical-align:middle;"></i>${c}</li>`);
                        });
                    }
                });
            });
    }

    // Mini quick predictor form within EHR
    const ehrQuickForm = document.getElementById('ehr-quick-noshow-form');
    ehrQuickForm.addEventListener('submit', (e) => {
        e.preventDefault();
        
        const payload = {
            patient_id: patientSelect.value,
            waiting_days: parseInt(document.getElementById('ehr-wait-days').value),
            sms_read: parseInt(document.getElementById('ehr-sms').value),
            weather: document.getElementById('ehr-weather').value,
            traffic_congestion: document.getElementById('ehr-traffic').value
        };

        fetch('/api/predict', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            const resBox = document.getElementById('ehr-quick-result');
            resBox.style.display = 'block';
            document.getElementById('ehr-quick-prob').textContent = data.no_show_probability + '%';
            
            if (data.no_show_probability > 70) {
                resBox.style.background = 'rgba(244,63,94,0.15)';
                resBox.style.color = 'var(--danger)';
            } else if (data.no_show_probability > 30) {
                resBox.style.background = 'rgba(245,158,11,0.15)';
                resBox.style.color = 'var(--warning)';
            } else {
                resBox.style.background = 'rgba(16,185,129,0.15)';
                resBox.style.color = 'var(--success)';
            }
        });
    });

    // ----------------- 5. AI DIAGNOSTICS FORMS -----------------
    const diseaseForm = document.getElementById('disease-form');
    diseaseForm.addEventListener('submit', (e) => {
        e.preventDefault();
        
        const payload = {
            age: parseInt(document.getElementById('dia-age').value),
            glucose: parseInt(document.getElementById('dia-glucose').value),
            systolic: parseInt(document.getElementById('dia-systolic').value),
            bmi: parseFloat(document.getElementById('dia-bmi').value),
            smoking: document.getElementById('dia-smoking').checked ? 1 : 0,
            alcohol: document.getElementById('dia-alcohol').checked ? 1 : 0,
            family_history: document.getElementById('dia-history').checked ? 1 : 0
        };

        fetch('/api/clinical/predict_disease', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            document.getElementById('dia-placeholder').style.display = 'none';
            document.getElementById('dia-results').style.display = 'block';

            // Set risk metrics
            document.getElementById('dia-diabetes-val').textContent = data.diabetes_risk_percent + '%';
            document.getElementById('dia-diabetes-bar').style.width = data.diabetes_risk_percent + '%';

            document.getElementById('dia-stroke-val').textContent = data.stroke_risk_percent + '%';
            document.getElementById('dia-stroke-bar').style.width = data.stroke_risk_percent + '%';

            document.getElementById('dia-heart-val').textContent = data.heart_disease_risk_percent + '%';
            document.getElementById('dia-heart-bar').style.width = data.heart_disease_risk_percent + '%';

            // Recommendations logs
            const recList = document.getElementById('dia-recs-list');
            recList.innerHTML = '';
            data.recommendations.forEach(rec => {
                recList.insertAdjacentHTML('beforeend', `<li><i class="fa-solid fa-square-check" style="color:var(--success); margin-right:8px;"></i> ${rec}</li>`);
            });
        });
    });

    // ----------------- 6. TELEHEALTH & IOT SIMULATION -----------------
    let ecgData = [];
    const maxEcgPoints = 120;
    
    function startTelemetry() {
        if (iotInterval) return;

        const ecgCanvas = document.getElementById('ecgWaveCanvas');
        const ctx = ecgCanvas.getContext('2d');
        // Fit canvas width to container dynamically
        ecgCanvas.width = ecgCanvas.parentElement.clientWidth;

        // Initialize ECG data buffer
        ecgData = new Array(maxEcgPoints).fill(0);

        // Connect webcam stream for live video connection (Patient ↔ Doctor)
        const localVideo = document.getElementById('local-webcam-feed');
        if (localVideo && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
            navigator.mediaDevices.getUserMedia({ video: true })
                .then(stream => {
                    localVideo.srcObject = stream;
                })
                .catch(err => {
                    console.log("Webcam not available or denied. Using CSS profile feed.", err);
                });
        }

        function updateVitals() {
            fetch('/api/clinical/iot_stream')
                .then(res => res.json())
                .then(data => {
                    document.getElementById('iot-hr').textContent = data.heart_rate + ' bpm';
                    document.getElementById('iot-bp').textContent = data.blood_pressure + ' mmHg';
                    document.getElementById('iot-bs').textContent = data.blood_sugar + ' mg/dL';
                    document.getElementById('iot-spo2').textContent = data.spo2 + ' %';
                    
                    // Push ECG waveform signal
                    data.ecg_points.forEach(pt => {
                        ecgData.push(pt);
                        if (ecgData.length > maxEcgPoints) ecgData.shift();
                    });
                });
        }

        updateVitals();
        iotInterval = setInterval(updateVitals, 2500);

        // ECG Canvas Animation Loop
        let offset = 0;
        function animateEcg() {
            ctx.clearRect(0, 0, ecgCanvas.width, ecgCanvas.height);
            
            // Draw baseline grid lines
            ctx.strokeStyle = 'rgba(16, 185, 129, 0.05)';
            ctx.lineWidth = 1;
            for (let i = 0; i < ecgCanvas.width; i += 20) {
                ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, ecgCanvas.height); ctx.stroke();
            }
            for (let j = 0; j < ecgCanvas.height; j += 20) {
                ctx.beginPath(); ctx.moveTo(0, j); ctx.lineTo(ecgCanvas.width, j); ctx.stroke();
            }

            // Draw ECG trace
            ctx.strokeStyle = '#10b981';
            ctx.lineWidth = 2.5;
            ctx.shadowColor = '#10b981';
            ctx.shadowBlur = 6;
            ctx.beginPath();

            const segmentWidth = ecgCanvas.width / (maxEcgPoints - 1);
            
            for (let idx = 0; idx < ecgData.length; idx++) {
                const x = idx * segmentWidth;
                // baseline y is center
                const y = (ecgCanvas.height / 2) - (ecgData[idx] * 20);
                if (idx === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            }
            ctx.stroke();
            
            // Reset shadow
            ctx.shadowBlur = 0;

            ecgAnimationId = requestAnimationFrame(animateEcg);
        }
        animateEcg();
    }

    // ----------------- 7. PHARMACY INVENTORY & INTERACTIONS -----------------
    function loadPharmacyData() {
        fetch('/api/logistics/pharmacy')
            .then(res => res.json())
            .then(data => {
                const tbody = document.getElementById('pharmacy-tbody');
                tbody.innerHTML = '';
                data.forEach(med => {
                    const statusClass = med.stock_level < 120 ? 'danger' : (med.stock_level < 250 ? 'medium' : 'low');
                    const row = `
                        <tr>
                            <td style="padding:10px 8px; font-weight:600;">${med.name}</td>
                            <td>${med.stock_level} units</td>
                            <td>${med.expiry_date}</td>
                            <td><span class="risk-tag ${statusClass}">${med.status}</span></td>
                        </tr>
                    `;
                    tbody.insertAdjacentHTML('beforeend', row);
                });
            });
    }

    const interactionForm = document.getElementById('interaction-form');
    interactionForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const med1 = document.getElementById('int-med1').value;
        const med2 = document.getElementById('int-med2').value;

        fetch('/api/logistics/check_interaction', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ med1, med2 })
        })
        .then(res => res.json())
        .then(data => {
            const resBox = document.getElementById('interaction-result');
            resBox.style.display = 'block';
            resBox.textContent = data.details;
            
            if (data.interaction_detected) {
                resBox.style.background = 'rgba(244, 63, 94, 0.15)';
                resBox.style.color = 'var(--danger)';
                resBox.style.border = '1px solid rgba(244, 63, 94, 0.3)';
            } else {
                resBox.style.background = 'rgba(16, 185, 129, 0.15)';
                resBox.style.color = 'var(--success)';
                resBox.style.border = '1px solid rgba(16, 185, 129, 0.3)';
            }
        });
    });

    // ----------------- 8. LABORATORY QUEUES -----------------
    function loadLaboratoryData() {
        fetch('/api/logistics/laboratory')
            .then(res => res.json())
            .then(data => {
                const tbody = document.getElementById('laboratory-tbody');
                tbody.innerHTML = '';
                data.forEach(t => {
                    let pBadge = `<span style="color:var(--danger); font-weight:600;">Emergency</span>`;
                    if (t.priority === 'Urgent') pBadge = `<span style="color:var(--warning); font-weight:600;">Urgent</span>`;
                    else if (t.priority === 'Routine') pBadge = `<span style="color:var(--success); font-weight:500;">Routine</span>`;

                    const row = `
                        <tr>
                            <td style="padding:12px 8px; font-weight:600; color:var(--primary);">LAB-${t.test_id}</td>
                            <td>${t.patient_name}</td>
                            <td>${t.test_type}</td>
                            <td>${pBadge}</td>
                            <td><span class="action-badge">${t.status}</span></td>
                            <td>${t.estimated_completion_min} mins expected</td>
                        </tr>
                    `;
                    tbody.insertAdjacentHTML('beforeend', row);
                });
            });
    }

    // ----------------- 9. EQUIPMENT DOWNTIME PREDICTIONS -----------------
    function loadEquipmentData() {
        fetch('/api/admin/equipment')
            .then(res => res.json())
            .then(data => {
                const tbody = document.getElementById('equipment-tbody');
                tbody.innerHTML = '';
                data.forEach(e => {
                    const riskPercent = intPercent(e.downtime_risk);
                    const riskColor = e.downtime_risk > 0.6 ? 'var(--danger)' : (e.downtime_risk > 0.3 ? 'var(--warning)' : 'var(--success)');
                    const row = `
                        <tr>
                            <td style="padding:12px 8px; font-weight:600; color:var(--primary);">${e.equipment_id}</td>
                            <td>${e.name}</td>
                            <td>${e.last_maintenance}</td>
                            <td>${e.error_log_count} faults logged</td>
                            <td><strong style="color:${riskColor}">${riskPercent}% Breakdown Risk</strong></td>
                            <td><span style="font-size:12px; font-style:italic;">${e.recommendation}</span></td>
                        </tr>
                    `;
                    tbody.insertAdjacentHTML('beforeend', row);
                });
            });
    }

    // ----------------- 10. DOCTORS LIST PERFORMANCE -----------------
    function loadDoctorsData() {
        fetch('/api/admin/doctors')
            .then(res => res.json())
            .then(data => {
                const tbody = document.getElementById('doctors-tbody');
                tbody.innerHTML = '';
                data.forEach(d => {
                    const row = `
                        <tr>
                            <td style="padding:12px 8px; font-weight:600; color:var(--text-primary);">${d.name}</td>
                            <td>${d.department}</td>
                            <td>$${d.consultation_fee}</td>
                            <td>${d.patients_treated} patients</td>
                            <td>${d.avg_consultation_time_min} mins</td>
                            <td><i class="fa-solid fa-star" style="color:var(--warning); margin-right:4px;"></i>${d.patient_satisfaction_rate}%</td>
                            <td>${d.appointment_completion_rate}%</td>
                        </tr>
                    `;
                    tbody.insertAdjacentHTML('beforeend', row);
                });
            });
    }

    // ----------------- 11. STAFF ROSTER -----------------
    function loadStaffData() {
        fetch('/api/admin/staff')
            .then(res => res.json())
            .then(data => {
                document.getElementById('staff-day-val').textContent = data.day_shift_count;
                document.getElementById('staff-night-val').textContent = data.night_shift_count;
                document.getElementById('staff-trend-text').textContent = data.workload_trend;

                const tbody = document.getElementById('staff-tbody');
                tbody.innerHTML = '';
                data.roster.forEach(s => {
                    const row = `
                        <tr>
                            <td style="padding:10px 8px; font-weight:600;">${s.name}</td>
                            <td>${s.role}</td>
                            <td>${s.department}</td>
                            <td><span class="action-badge">${s.shift} Shift</span></td>
                        </tr>
                    `;
                    tbody.insertAdjacentHTML('beforeend', row);
                });
            });
    }

    // ----------------- 12. FINANCIAL ANALYTICS -----------------
    function loadFinanceData() {
        fetch('/api/admin/financials')
            .then(res => res.json())
            .then(data => {
                document.getElementById('fin-revenue-val').textContent = '$' + data.total_revenue.toLocaleString();
                document.getElementById('fin-lost-val').textContent = '$' + data.total_lost_no_shows.toLocaleString();
                document.getElementById('fin-margin-val').textContent = data.profit_margin_percent + '%';

                const tbody = document.getElementById('finance-tbody');
                tbody.innerHTML = '';
                data.department_profitability.forEach(d => {
                    const row = `
                        <tr>
                            <td style="padding:12px 8px; font-weight:600;">${d.department}</td>
                            <td>${d.profit}</td>
                            <td style="color:var(--success); font-weight:600;">${d.margin} Margin</td>
                        </tr>
                    `;
                    tbody.insertAdjacentHTML('beforeend', row);
                });

                // Finance cash flow Chart
                if (financeChart) financeChart.destroy();
                const finCtx = document.getElementById('financeChart').getContext('2d');
                financeChart = new Chart(finCtx, {
                    type: 'bar',
                    data: {
                        labels: data.revenue_timeline.map(r => r.date),
                        datasets: [
                            { label: 'Revenue ($)', data: data.revenue_timeline.map(r => r.general_revenue), backgroundColor: '#6366f1' },
                            { label: 'Operating Costs ($)', data: data.revenue_timeline.map(r => r.operating_cost), backgroundColor: 'rgba(244, 63, 94, 0.4)' }
                        ]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        scales: { x: { stacked: false } }
                    }
                });
            });
    }

    // ----------------- 13. CHATBOT AND SPEECH ASSISTANT -----------------
    const chatInput = document.getElementById('chat-input-field');
    const sendChatBtn = document.getElementById('send-chat-btn');
    const chatThread = document.getElementById('chat-thread-container');
    const voiceBtn = document.getElementById('voice-trigger-btn');

    sendChatBtn.addEventListener('click', triggerSendMessage);
    chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') triggerSendMessage();
    });

    function triggerSendMessage(textVal = null) {
        const text = textVal || chatInput.value.trim();
        if (!text) return;

        appendChatBubble(text, 'user');
        if (!textVal) chatInput.value = '';

        const langSelect = document.getElementById('chat-language-select');
        const lang = langSelect ? langSelect.value : 'en';

        fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text, lang: lang })
        })
        .then(res => res.json())
        .then(data => {
            appendChatBubble(data.reply, 'bot');
            speakResponse(data.reply);
        });
    }

    function appendChatBubble(text, sender) {
        const bubble = document.createElement('div');
        bubble.className = `chat-bubble ${sender}`;
        bubble.textContent = text;
        chatThread.appendChild(bubble);
        chatThread.scrollTop = chatThread.scrollHeight;
    }

    function speakResponse(text) {
        if ('speechSynthesis' in window) {
            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.rate = 1.05;
            
            const langSelect = document.getElementById('chat-language-select');
            const lang = langSelect ? langSelect.value : 'en';
            
            let voiceLang = 'en-US';
            if (lang === 'hi') voiceLang = 'hi-IN';
            else if (lang === 'te') voiceLang = 'te-IN';
            else if (lang === 'es') voiceLang = 'es-ES';
            
            utterance.lang = voiceLang;
            
            const voices = window.speechSynthesis.getVoices();
            const preferredVoice = voices.find(voice => 
                voice.lang.toLowerCase().includes(lang) && 
                (voice.name.includes('Google') || voice.name.includes('Natural') || voice.name.includes('Microsoft'))
            ) || voices.find(voice => voice.lang.toLowerCase().includes(lang));
            
            if (preferredVoice) utterance.voice = preferredVoice;
            window.speechSynthesis.speak(utterance);
        }
    }

    // Voice simulation triggers
    voiceBtn.addEventListener('click', () => {
        chatInput.value = 'Listening...';
        voiceBtn.style.background = 'var(--danger)';
        voiceBtn.style.boxShadow = '0 0 12px var(--danger)';

        setTimeout(() => {
            const langSelect = document.getElementById('chat-language-select');
            const lang = langSelect ? langSelect.value : 'en';
            
            let voicePrompts = [];
            if (lang === 'hi') {
                voicePrompts = [
                    "कार्डियोलॉजी के लिए औसत प्रतीक्षा समय क्या है?",
                    "अस्पताल की नो-शो नीति क्या है?",
                    "नमस्ते AI सहायक!"
                ];
            } else if (lang === 'te') {
                voicePrompts = [
                    "కార్డియాలజీ సగటు నిరీక్షణ సమయం ఎంత?",
                    "నో-షోల గురించి ఆసుపత్రి విధానం ఏమిటి?",
                    "హలో AI అసిస్టెంట్!"
                ];
            } else if (lang === 'es') {
                voicePrompts = [
                    "¿Cuál es el tiempo de espera promedio para Cardiología?",
                    "¿Cuál es la regla de inasistencia del hospital?",
                    "¡Hola! ¿Cómo estás?"
                ];
            } else {
                voicePrompts = [
                    "What is the average waiting time for Cardiology?",
                    "Is it safe to prescribe Aspirin with Warfarin?",
                    "What is the hospital's policy on no-shows?"
                ];
            }
            const randomPrompt = voicePrompts[Math.floor(Math.random() * voicePrompts.length)];
            chatInput.value = randomPrompt;
            voiceBtn.style.background = 'rgba(255,255,255,0.04)';
            voiceBtn.style.boxShadow = 'none';
            triggerSendMessage(randomPrompt);
        }, 1800);
    });

    document.querySelectorAll('.faq-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const query = btn.getAttribute('data-query');
            triggerSendMessage(query);
        });
    });

    // ----------------- 14. SYMPTOM TO SPECIALIST REFERRAL -----------------
    const symptomSearchInput = document.getElementById('symptom-search-input');
    const symptomSearchBtn = document.getElementById('symptom-search-btn');
    const symptomRecsBox = document.getElementById('symptom-recommendations-box');

    if (symptomSearchBtn) {
        symptomSearchBtn.addEventListener('click', triggerSymptomSearch);
        symptomSearchInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') triggerSymptomSearch();
        });
    }

    function triggerSymptomSearch() {
        const val = symptomSearchInput.value.trim();
        if (!val) return;

        fetch('/api/clinical/recommend_doctor', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ symptom: val })
        })
        .then(res => res.json())
        .then(data => {
            symptomRecsBox.style.display = 'block';
            symptomRecsBox.innerHTML = '';
            
            symptomRecsBox.insertAdjacentHTML('beforeend', `
                <div style="font-weight:600; margin-bottom:8px; color:var(--primary);">
                    Mapped Department: <span class="action-badge">${data.mapped_department}</span>
                </div>
            `);

            if (data.recommended_doctors.length === 0) {
                symptomRecsBox.insertAdjacentHTML('beforeend', `<p style="color:var(--text-muted)">No doctors available in this department.</p>`);
            } else {
                data.recommended_doctors.forEach(doc => {
                    symptomRecsBox.insertAdjacentHTML('beforeend', `
                        <div style="border-top:1px solid var(--glass-border); padding-top:6px; margin-top:6px;">
                            <strong>${doc.name}</strong> (${doc.specialization})<br>
                            <span style="font-size:11px; color:var(--text-secondary);">
                                Rating: <i class="fa-solid fa-star" style="color:var(--warning)"></i> ${doc.rating} | Experience: ${doc.experience}y<br>
                                Consultation Fee: $${doc.consultation_fee} | Est. Speed: ${doc.estimated_consultation_time_min} mins
                            </span>
                        </div>
                    `);
                });
            }
        });
    }

    // ----------------- 15. LAB TEST DISPATCH BOOKINGS -----------------
    const labForm = document.getElementById('lab-booking-form');
    const labStatus = document.getElementById('lab-booking-status');

    if (labForm) {
        labForm.addEventListener('submit', (e) => {
            e.preventDefault();
            const testType = document.getElementById('lab-test-type').value;
            const priority = document.getElementById('lab-priority').value;
            const patId = patientSelect.value || 'PAT1001';

            fetch('/api/clinical/book_lab_test', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ patient_id: patId, test_type: testType, priority: priority })
            })
            .then(res => res.json())
            .then(data => {
                labStatus.style.display = 'block';
                labStatus.textContent = data.message;
                
                const activeTab = document.querySelector('.nav-item.active').getAttribute('data-tab');
                if (activeTab === 'laboratory') loadLaboratoryData();
            });
        });
    }

    // ----------------- 16. PHARMACY REFILLS MANAGER -----------------
    const refillBtn = document.getElementById('refill-request-btn');
    const refillStatus = document.getElementById('refill-status');

    if (refillBtn) {
        refillBtn.addEventListener('click', () => {
            const med = document.getElementById('refill-med-select').value;
            const patId = patientSelect.value || 'PAT1001';

            fetch('/api/clinical/refill_request', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ patient_id: patId, medicine_name: med })
            })
            .then(res => res.json())
            .then(data => {
                refillStatus.style.display = 'block';
                refillStatus.textContent = data.message;

                if (data.success) {
                    refillStatus.style.background = 'rgba(16, 185, 129, 0.12)';
                    refillStatus.style.color = 'var(--success)';
                    refillStatus.style.border = '1px solid rgba(16, 185, 129, 0.2)';
                    refillStatus.insertAdjacentHTML('beforeend', `
                        <div style="margin-top:6px; font-weight:600; color:var(--text-primary)">
                            <i class="fa-solid fa-clock"></i> AI Reminder: ${data.personalized_reminder}
                        </div>
                    `);
                } else {
                    refillStatus.style.background = 'rgba(244, 63, 94, 0.12)';
                    refillStatus.style.color = 'var(--danger)';
                    refillStatus.style.border = '1px solid rgba(244, 63, 94, 0.2)';
                    refillStatus.insertAdjacentHTML('beforeend', `
                        <div style="margin-top:6px; font-weight:600; color:var(--warning)">
                            <i class="fa-solid fa-lightbulb"></i> ${data.ai_prescription_advice}
                        </div>
                    `);
                }
            });
        });
    }

    // ----------------- 17. RADIOLOGY AI GRAPH DRAWING -----------------
    const radLoadBtn = document.getElementById('rad-load-btn');
    const radFindings = document.getElementById('rad-findings-text');
    const radBadge = document.getElementById('rad-type-badge');
    const radCanvas = document.getElementById('radiologyScanCanvas');
    let radFlashInterval = null;

    if (radLoadBtn) {
        radLoadBtn.addEventListener('click', () => {
            const patId = patientSelect.value || 'PAT1001';
            fetch(`/api/clinical/radiology_study?patient_id=${patId}`)
                .then(res => res.json())
                .then(data => {
                    radBadge.style.display = 'inline-block';
                    radBadge.textContent = data.study_type;
                    radFindings.textContent = data.preliminary_findings;

                    drawRadiologyScan(data);
                });
        });
    }

    function drawRadiologyScan(study) {
        const ctx = radCanvas.getContext('2d');
        const w = radCanvas.width;
        const h = radCanvas.height;
        clearInterval(radFlashInterval);

        let pulseState = true;

        function renderFrame() {
            ctx.clearRect(0, 0, w, h);
            
            ctx.fillStyle = '#050a14';
            ctx.fillRect(0, 0, w, h);

            if (study.study_type === "Brain MRI") {
                // Skull
                ctx.strokeStyle = '#475569';
                ctx.lineWidth = 4;
                ctx.beginPath(); ctx.arc(w/2, h/2, 55, 0, 2*Math.PI); ctx.stroke();
                
                // Brain lobes
                ctx.fillStyle = '#1e293b';
                ctx.beginPath(); ctx.arc(w/2 - 12, h/2, 35, 0, 2*Math.PI); ctx.fill();
                ctx.beginPath(); ctx.arc(w/2 + 12, h/2, 35, 0, 2*Math.PI); ctx.fill();
                ctx.fillStyle = '#334155';
                ctx.beginPath(); ctx.arc(w/2, h/2 - 15, 20, 0, 2*Math.PI); ctx.fill();
            } else if (study.study_type === "Chest X-Ray") {
                // Spine line
                ctx.strokeStyle = '#334155';
                ctx.lineWidth = 6;
                ctx.beginPath(); ctx.moveTo(w/2, 10); ctx.lineTo(w/2, h-10); ctx.stroke();
                
                // Rib cage
                ctx.strokeStyle = '#1e293b';
                ctx.lineWidth = 3;
                for (let r = 30; r < h - 20; r += 22) {
                    ctx.beginPath(); ctx.arc(w/2 - 50, r, 50, -Math.PI/4, Math.PI/4); ctx.stroke();
                    ctx.beginPath(); ctx.arc(w/2 + 50, r, 50, Math.PI - Math.PI/4, Math.PI + Math.PI/4); ctx.stroke();
                }
            } else { // Knee CT Scan
                // Femur
                ctx.fillStyle = '#1e293b';
                ctx.fillRect(w/2 - 15, 10, 30, 50);
                // Tibia
                ctx.fillRect(w/2 - 15, 80, 30, 50);
                // Joint gap
                ctx.strokeStyle = '#334155';
                ctx.beginPath(); ctx.arc(w/2, 72, 14, 0, Math.PI, true); ctx.stroke();
            }

            // Anomaly Red circle overlay
            if (study.abnormality_detected && study.segmentation_overlay.r > 0) {
                const seg = study.segmentation_overlay;
                const scaleX = w / 250;
                const scaleY = h / 140;
                const x = seg.x * scaleX;
                const y = seg.y * scaleY;
                const r = seg.r * scaleX;

                ctx.strokeStyle = 'var(--danger)';
                ctx.lineWidth = pulseState ? 2.5 : 1;
                ctx.beginPath(); ctx.arc(x, y, r, 0, 2*Math.PI); ctx.stroke();
                
                ctx.fillStyle = 'rgba(244, 63, 94, 0.15)';
                ctx.beginPath(); ctx.arc(x, y, r, 0, 2*Math.PI); ctx.fill();
                
                ctx.fillStyle = 'var(--danger)';
                ctx.font = '8px sans-serif';
                ctx.fillText("AI: LESION", x - r, y - r - 4);
            }
        }

        renderFrame();
        
        if (study.abnormality_detected) {
            radFlashInterval = setInterval(() => {
                pulseState = !pulseState;
                renderFrame();
            }, 500);
        }
    }

    // ----------------- 15. DIGITAL ID CARD & FACE ID CHECK-IN -----------------
    const faceBtn = document.getElementById('face-checkin-btn');
    const faceStatus = document.getElementById('face-checkin-status');
    const familyLinkBtn = document.getElementById('family-link-btn');

    if (faceBtn) {
        faceBtn.addEventListener('click', () => {
            faceBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Scanning Face...';
            faceBtn.disabled = true;
            setTimeout(() => {
                faceBtn.style.display = 'none';
                faceStatus.style.display = 'block';
            }, 1500);
        });
    }

    if (familyLinkBtn) {
        familyLinkBtn.addEventListener('click', () => {
            const memberName = prompt("Enter family member's full name to link accounts:");
            if (memberName && memberName.trim() !== "") {
                alert(`Successfully linked family member: ${memberName}. Shared health records are now accessible.`);
            }
        });
    }

    // ----------------- 16. PATIENT FEEDBACK SENTIMENT -----------------
    const feedbackText = document.getElementById('feedback-text');
    const analyzeFeedbackBtn = document.getElementById('analyze-feedback-btn');
    const feedbackResult = document.getElementById('feedback-result');

    if (analyzeFeedbackBtn) {
        analyzeFeedbackBtn.addEventListener('click', () => {
            const val = feedbackText.value.trim();
            if (!val) return;

            analyzeFeedbackBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Classifying...';
            analyzeFeedbackBtn.disabled = true;

            fetch('/api/clinical/analyze_sentiment', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ feedback: val })
            })
            .then(res => res.json())
            .then(data => {
                analyzeFeedbackBtn.innerHTML = '<i class="fa-solid fa-brain"></i> Analyze Feedback Sentiment';
                analyzeFeedbackBtn.disabled = false;

                feedbackResult.style.display = 'block';
                feedbackResult.style.background = 'rgba(255,255,255,0.02)';
                feedbackResult.style.borderColor = data.color;
                feedbackResult.style.color = 'var(--text-primary)';
                feedbackResult.innerHTML = `
                    <strong style="color:${data.color};">${data.sentiment} Sentiment (Score: ${data.score}%)</strong><br>
                    <span style="font-size:11px; color:var(--text-secondary);">${data.message}</span>
                `;
            });
        });
    }

    // ----------------- 17. MENTAL HEALTH GAD-7 & PHQ-9 SCREENER -----------------
    const mentalHealthForm = document.getElementById('mental-health-form');
    const mentalHealthResult = document.getElementById('mental-health-result');

    if (mentalHealthForm) {
        mentalHealthForm.addEventListener('submit', (e) => {
            e.preventDefault();

            const interest = document.getElementById('men-interest').value;
            const down = document.getElementById('men-down').value;
            const anxiety = document.getElementById('men-anxiety').value;
            const worry = document.getElementById('men-worry').value;

            fetch('/api/clinical/mental_health', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    interest: interest,
                    down: down,
                    anxiety: anxiety,
                    worry: worry
                })
            })
            .then(res => res.json())
            .then(data => {
                mentalHealthResult.style.display = 'block';
                let alertColor = 'var(--success)';
                if (data.total_score >= 10) alertColor = 'var(--danger)';
                else if (data.total_score >= 7) alertColor = 'var(--warning)';
                else if (data.total_score >= 3) alertColor = 'var(--primary)';

                let recListHtml = data.recommendations.map(r => `<li>${r}</li>`).join('');

                mentalHealthResult.innerHTML = `
                    <div style="font-weight:600; font-size:14px; color:${alertColor}; margin-bottom:8px;">
                        Triage Tally: ${data.total_score}/12 | Severity: ${data.severity}
                    </div>
                    <div style="font-size:12px; color:var(--text-secondary);">
                        <strong>AI Clinical Recommendations:</strong>
                        <ul style="margin-top:6px; padding-left:14px; display:flex; flex-direction:column; gap:4px; list-style:square;">
                            ${recListHtml}
                        </ul>
                    </div>
                `;
            });
        });
    }

    // ----------------- 18. LAB REPORT AI INTERPRETER -----------------
    const labIntForm = document.getElementById('lab-interpretation-form');
    const labIntBox = document.getElementById('lab-interpretation-box');
    const labIntResults = document.getElementById('lab-interpretation-results');
    const labAnomalyBadge = document.getElementById('lab-anomaly-badge');

    if (labIntForm) {
        labIntForm.addEventListener('submit', (e) => {
            e.preventDefault();

            const hba1c = document.getElementById('lab-val-hba1c').value;
            const chol = document.getElementById('lab-val-chol').value;
            const wbc = document.getElementById('lab-val-wbc').value;
            const creat = document.getElementById('lab-val-creat').value;

            fetch('/api/clinical/interpret_lab', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    hba1c: hba1c,
                    cholesterol: chol,
                    wbc: wbc,
                    creatinine: creat
                })
            })
            .then(res => res.json())
            .then(data => {
                labIntBox.style.display = 'block';
                if (data.abnormal_detected) {
                    labAnomalyBadge.className = 'risk-tag high';
                    labAnomalyBadge.textContent = 'Anomalies Detected';
                } else {
                    labAnomalyBadge.className = 'risk-tag low';
                    labAnomalyBadge.textContent = 'Normal Panel';
                }

                labIntResults.innerHTML = '';
                data.detailed_findings.forEach(f => {
                    const statusColor = f.status.includes('Abnormal') ? 'var(--danger)' : (f.status.includes('Borderline') ? 'var(--warning)' : 'var(--success)');
                    const itemHtml = `
                        <div style="border-bottom:1px solid var(--glass-border); padding-bottom:10px; margin-bottom:4px;">
                            <div style="display:flex; justify-content:space-between; font-weight:600;">
                                <span>${f.metric} (${f.value})</span>
                                <span style="color:${statusColor}">${f.status}</span>
                            </div>
                            <p style="font-size:11px; color:var(--text-secondary); margin-top:4px; margin-bottom:4px;">${f.clinical_warning}</p>
                            <p style="font-size:11px; color:var(--text-muted);"><strong>Action Plan:</strong> ${f.recommendation}</p>
                        </div>
                    `;
                    labIntResults.insertAdjacentHTML('beforeend', itemHtml);
                });
            });
        });
    }

    // ----------------- 19. PREMIUM SMART HEALTHCARE COPILOT -----------------
    const copilotOutWidget = document.getElementById('copilot-output-widget');
    const copilotOutTitle = document.getElementById('copilot-output-title');
    const copilotOutContent = document.getElementById('copilot-output-content');

    function showCopilotPanel(title, htmlContent) {
        copilotOutWidget.style.display = 'block';
        copilotOutTitle.innerHTML = title;
        copilotOutContent.innerHTML = htmlContent;
    }

    // 19.1 Auto-book Next Slot
    const copilotBookBtn = document.getElementById('copilot-autobook-btn');
    if (copilotBookBtn) {
        copilotBookBtn.addEventListener('click', () => {
            copilotBookBtn.disabled = true;
            fetch('/api/copilot/autobook', { method: 'POST' })
                .then(res => res.json())
                .then(data => {
                    copilotBookBtn.disabled = false;
                    const html = `
                        <div style="display:flex; flex-direction:column; gap:6px;">
                            <div><strong style="color:var(--success);"><i class="fa-solid fa-circle-check"></i> Slot Reserved Successfully</strong></div>
                            <div><strong>Appointment ID:</strong> ${data.appointment_id}</div>
                            <div><strong>Doctor:</strong> ${data.doctor_name} (${data.department})</div>
                            <div><strong>Time & Date:</strong> ${data.scheduled_time} | ${data.scheduled_date}</div>
                            <div><strong>Fee:</strong> $${data.consultation_fee}</div>
                            <div style="border-top:1px dashed var(--glass-border); padding-top:6px; margin-top:4px; font-size:11px; color:var(--text-secondary);">
                                <strong>Smart Mitigation:</strong> ${data.ai_mitigation}
                            </div>
                        </div>
                    `;
                    showCopilotPanel('<i class="fa-solid fa-robot"></i> Copilot: Booking Reserved', html);
                });
        });
    }

    // 19.2 Visualize Digital Health Twin
    const copilotTwinBtn = document.getElementById('copilot-digitaltwin-btn');
    if (copilotTwinBtn) {
        copilotTwinBtn.addEventListener('click', () => {
            const patId = patientSelect.value || 'PAT1001';
            fetch(`/api/copilot/digitaltwin?patient_id=${patId}`)
                .then(res => res.json())
                .then(data => {
                    let organRows = '';
                    for (const [organ, val] of Object.entries(data.organ_simulations)) {
                        organRows += `<div><strong>${organ}:</strong> <span style="color:var(--text-secondary)">${val}</span></div>`;
                    }
                    const html = `
                        <div style="display:flex; flex-direction:column; gap:6px;">
                            <div><strong>Digital Twin Health Mesh for:</strong> <span style="font-family:monospace; color:var(--accent);">${data.patient_id}</span></div>
                            <div><strong>Cellular Deterioration Rate:</strong> <span style="color:var(--warning);">${data.cellular_deterioration_rate}</span></div>
                            <div><strong>Longevity Index:</strong> <span style="color:var(--primary); font-weight:600;">${data.longevity_index}</span></div>
                            <div style="border-top:1px solid var(--glass-border); padding-top:6px; margin-top:4px;">
                                <strong>Organ Simulations:</strong>
                                <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px; font-size:11px; margin-top:4px;">
                                    ${organRows}
                                </div>
                            </div>
                            <div style="border-top:1px dashed var(--glass-border); padding-top:6px; margin-top:4px; font-size:11px; color:var(--text-secondary);">
                                <strong>Physiological Feedback:</strong> ${data.longevity_feedback}
                            </div>
                        </div>
                    `;
                    showCopilotPanel('<i class="fa-solid fa-user-astronaut"></i> Copilot: Digital Twin Status', html);
                });
        });
    }

    // 19.3 Audit Blockchain Record Integrity
    const copilotBlockchainBtn = document.getElementById('copilot-blockchain-btn');
    if (copilotBlockchainBtn) {
        copilotBlockchainBtn.addEventListener('click', () => {
            fetch('/api/copilot/blockchain')
                .then(res => res.json())
                .then(data => {
                    const html = `
                        <div style="display:flex; flex-direction:column; gap:6px;">
                            <div><strong>Blockchain Height:</strong> Block #${data.block_height}</div>
                            <div><strong>Genesis Root Hash:</strong> <span style="font-family:monospace; font-size:10px;">${data.genesis_hash}</span></div>
                            <div><strong>Transaction Hash:</strong> <span style="font-family:monospace; color:var(--accent); font-size:10px;">${data.transaction_hash}</span></div>
                            <div><strong>Merkle Root Hash:</strong> <span style="font-family:monospace; color:var(--primary); font-size:10px;">${data.merkle_root}</span></div>
                            <div><strong>Consensus Status:</strong> <span style="color:var(--success); font-weight:600;">${data.validation_status}</span></div>
                            <div style="border-top:1px dashed var(--glass-border); padding-top:6px; margin-top:4px; font-size:11px; color:var(--text-secondary);">
                                Zero-trust consent validator verifies clinical payload authenticity on ${data.consensus_nodes}.
                            </div>
                        </div>
                    `;
                    showCopilotPanel('<i class="fa-solid fa-cubes"></i> Copilot: Cryptographic Ledger Audit', html);
                });
        });
    }

    // 19.4 Voice Stress & Emotion Test
    const copilotEmotionBtn = document.getElementById('copilot-emotion-btn');
    if (copilotEmotionBtn) {
        copilotEmotionBtn.addEventListener('click', () => {
            copilotEmotionBtn.disabled = true;
            setTimeout(() => {
                fetch('/api/copilot/emotion')
                    .then(res => res.json())
                    .then(data => {
                        copilotEmotionBtn.disabled = false;
                        const html = `
                            <div style="display:flex; flex-direction:column; gap:6px;">
                                <div><strong>Simulated Vocal stress Level:</strong> <span style="color:var(--danger); font-weight:600;">${data.voice_stress_score}</span></div>
                                <div><strong>Vocal Fatigue Rating:</strong> <span style="color:var(--warning);">${data.vocal_fatigue}</span></div>
                                <div><strong>Vocal Tone Classification:</strong> <span style="color:var(--success); font-weight:600;">${data.vocal_tone_profile}</span></div>
                                <div style="border-top:1px dashed var(--glass-border); padding-top:6px; margin-top:4px; font-size:11px; color:var(--text-secondary);">
                                    <strong>AI Nurse Suggestion:</strong> ${data.clinical_advice}
                                </div>
                            </div>
                        `;
                        showCopilotPanel('<i class="fa-solid fa-face-sad-tear"></i> Copilot: Voice Stress Evaluation', html);
                    });
            }, 1000);
        });
    }

    // 19.5 Generate Printable Report
    const copilotReportBtn = document.getElementById('copilot-report-btn');
    if (copilotReportBtn) {
        copilotReportBtn.addEventListener('click', () => {
            const patId = patientSelect.value || 'PAT1001';
            fetch('/api/clinical/clinical_guidelines', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ patient_id: patId })
            })
            .then(res => res.json())
            .then(guidelines => {
                const patName = document.getElementById('ehr-p-name').textContent || 'Daniel Craig';
                const patAgeGender = document.getElementById('ehr-p-age-gender').textContent || '38 / Male';
                const patBlood = document.getElementById('ehr-p-blood').textContent || 'A+';
                const patInsurance = document.getElementById('ehr-p-ins').textContent || 'UnitedHealth';
                const patEmergency = document.getElementById('ehr-p-emergency').textContent || '911';
                
                const recsHtml = guidelines.treatment_guidelines.map(g => `<li>${g}</li>`).join('');
                const compHtml = guidelines.potential_complications.map(c => `<li>${c}</li>`).join('');
                
                const reportWindow = window.open('', '_blank');
                reportWindow.document.write(`
                    <html>
                    <head>
                        <title>HealthAI HIMS - Clinical Patient Summary Report</title>
                        <style>
                            body { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; padding: 40px; color: #1e293b; line-height: 1.6; }
                            h1 { color: #4f46e5; border-bottom: 2px solid #4f46e5; padding-bottom: 8px; margin-bottom: 24px; }
                            h2 { color: #0f172a; margin-top: 24px; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }
                            .meta-table { width: 100%; border-collapse: collapse; margin-bottom: 20px; }
                            .meta-table td, .meta-table th { padding: 10px; border: 1px solid #e2e8f0; text-align: left; }
                            .meta-table th { background: #f8fafc; }
                            .alert-box { background: #fee2e2; border-left: 4px solid #ef4444; padding: 12px; margin: 15px 0; border-radius: 4px; font-weight: bold; color: #991b1b; }
                            ul { padding-left: 20px; }
                            li { margin-bottom: 6px; }
                            .btn-print { background: #4f46e5; color: white; padding: 8px 16px; border: none; border-radius: 4px; font-weight: bold; cursor: pointer; float: right; }
                            @media print { .btn-print { display: none; } }
                        </style>
                    </head>
                    <body>
                        <button class="btn-print" onclick="window.print()">Print Document</button>
                        <h1>Clinical Case Summary & SOAP Notes</h1>
                        
                        <table class="meta-table">
                            <tr>
                                <th>Patient ID</th><td>${patId}</td>
                                <th>Full Name</th><td>${patName}</td>
                            </tr>
                            <tr>
                                <th>Age / Gender</th><td>${patAgeGender}</td>
                                <th>Blood Group</th><td>${patBlood}</td>
                            </tr>
                            <tr>
                                <th>Insurance Provider</th><td>${patInsurance}</td>
                                <th>Emergency Contact</th><td>${patEmergency}</td>
                            </tr>
                            <tr>
                                <th>Active Diagnoses</th><td colspan="3">${guidelines.diagnoses_context}</td>
                            </tr>
                        </table>

                        <div class="alert-box">
                            Allergies & Contraindications: ${guidelines.allergy_alerts}
                        </div>

                        <h2>Clinical Treatment Guidelines (SOAP Subjective/Objective Plan)</h2>
                        <ul>${recsHtml}</ul>

                        <h2>Potential Physiological Complications Warnings</h2>
                        <ul>${compHtml}</ul>

                        <div style="margin-top: 50px; font-size: 11px; text-align: center; color: #64748b; border-top: 1px dashed #cbd5e1; padding-top: 15px;">
                            Generated dynamically by Enterprise HealthAI Decision Support. Verified HIPAA ledger security audit matching genesis blocks.
                        </div>
                    </body>
                    </html>
                `);
                reportWindow.document.close();
            });
        });
    }

    // ----------------- 20. RBAC & USER AUDIT LOGS -----------------
    const rbacRoleSelect = document.getElementById('rbac-role-select');
    const rbacDesc = document.getElementById('rbac-desc');
    const permRead = document.getElementById('perm-read');
    const permCreate = document.getElementById('perm-create');
    const permUpdate = document.getElementById('perm-update');
    const permDelete = document.getElementById('perm-delete');
    const auditLogsTbody = document.getElementById('audit-logs-tbody');

    if (rbacRoleSelect) {
        rbacRoleSelect.addEventListener('change', () => {
            const role = rbacRoleSelect.value;
            fetch('/api/compliance/role_permissions', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ role: role })
            })
            .then(res => res.json())
            .then(data => {
                rbacDesc.textContent = data.desc;
                
                const setIcon = (el, allowed) => {
                    if (allowed) {
                        el.className = 'fa-solid fa-square-check';
                        el.style.color = 'var(--success)';
                    } else {
                        el.className = 'fa-solid fa-square-xmark';
                        el.style.color = 'var(--danger)';
                    }
                };

                setIcon(permRead, data.read);
                setIcon(permCreate, data.create);
                setIcon(permUpdate, data.update);
                setIcon(permDelete, data.delete);
            });
        });
    }

    function loadSecurityData() {
        if (!auditLogsTbody) return;
        fetch('/api/compliance/audit_logs')
            .then(res => res.json())
            .then(data => {
                auditLogsTbody.innerHTML = '';
                data.forEach(log => {
                    const statusStyle = log.action.includes('Failed') ? 'color:var(--danger); font-weight:600;' : '';
                    const row = `
                        <tr style="border-bottom:1px solid var(--glass-border);">
                            <td style="padding:10px 6px; font-family:monospace; font-size:11px;">${log.timestamp}</td>
                            <td style="${statusStyle}">${log.action}</td>
                            <td style="color:var(--text-secondary);">${log.details}</td>
                            <td>${log.ip_address}</td>
                            <td style="color:var(--text-muted); font-size:11px;">${log.device}</td>
                        </tr>
                    `;
                    auditLogsTbody.insertAdjacentHTML('beforeend', row);
                });
            });
    }

    // ----------------- 21. SYSTEM SETTINGS & DB BACKUP -----------------
    const triggerBackupBtn = document.getElementById('trigger-backup-btn');
    const backupStatusBox = document.getElementById('backup-status-box');
    const themeSelect = document.getElementById('theme-select');
    const settingsLangSelect = document.getElementById('settings-lang-select');
    const chatLangSelect = document.getElementById('chat-language-select');
    const profileForm = document.getElementById('settings-profile-form');

    if (triggerBackupBtn) {
        triggerBackupBtn.addEventListener('click', () => {
            triggerBackupBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Processing Backup...';
            triggerBackupBtn.disabled = true;

            fetch('/api/compliance/backup', { method: 'POST' })
                .then(res => res.json())
                .then(data => {
                    triggerBackupBtn.innerHTML = '<i class="fa-solid fa-download"></i> Trigger Immediate Database Backup';
                    triggerBackupBtn.disabled = false;

                    backupStatusBox.style.display = 'block';
                    if (data.success) {
                        backupStatusBox.style.background = 'rgba(16,185,129,0.1)';
                        backupStatusBox.style.borderColor = 'rgba(16,185,129,0.3)';
                        backupStatusBox.style.color = 'var(--success)';
                        backupStatusBox.innerHTML = `
                            <strong><i class="fa-solid fa-circle-check"></i> Database Backup Successful</strong><br>
                            Size: ${(data.file_size_bytes / 1024).toFixed(1)} KB<br>
                            Path: <span style="font-family:monospace; font-size:11px;">${data.file_path}</span><br>
                            Status: ${data.checksum_status}
                        `;
                    } else {
                        backupStatusBox.style.background = 'rgba(239,68,68,0.1)';
                        backupStatusBox.style.borderColor = 'rgba(239,68,68,0.3)';
                        backupStatusBox.style.color = 'var(--danger)';
                        backupStatusBox.innerHTML = `<strong>Error:</strong> ${data.message}`;
                    }
                });
        });
    }

    if (themeSelect) {
        themeSelect.addEventListener('change', () => {
            const theme = themeSelect.value;
            const root = document.documentElement;
            if (theme === 'cobalt') {
                root.style.setProperty('--primary', '#3b82f6');
                root.style.setProperty('--accent', '#60a5fa');
                root.style.setProperty('--glass-bg', 'rgba(15, 23, 42, 0.45)');
                root.style.setProperty('--bg-dark', '#0b1329');
            } else if (theme === 'obsidian') {
                root.style.setProperty('--primary', '#818cf8');
                root.style.setProperty('--accent', '#a78bfa');
                root.style.setProperty('--glass-bg', 'rgba(0, 0, 0, 0.85)');
                root.style.setProperty('--bg-dark', '#000000');
            } else { // default dark-violet
                root.style.setProperty('--primary', '#6366f1');
                root.style.setProperty('--accent', '#c084fc');
                root.style.setProperty('--glass-bg', 'rgba(10, 13, 26, 0.45)');
                root.style.setProperty('--bg-dark', '#050a14');
            }
        });
    }

    if (settingsLangSelect && chatLangSelect) {
        settingsLangSelect.addEventListener('change', () => {
            chatLangSelect.value = settingsLangSelect.value;
        });
        chatLangSelect.addEventListener('change', () => {
            settingsLangSelect.value = chatLangSelect.value;
        });
    }

    if (profileForm) {
        profileForm.addEventListener('submit', (e) => {
            e.preventDefault();
            const hName = document.getElementById('set-hospital-name').value;
            const hBranch = document.getElementById('set-branch').value;
            
            const logoText = document.querySelector('.logo-text');
            if (logoText) logoText.textContent = hName.length > 20 ? hName.substring(0, 18) + '...' : hName;
            
            alert(`Hospital Profile configuration successfully saved.\nName: ${hName}\nBranch: ${hBranch}`);
        });
    }

    // ----------------- 22. WALK-IN & RECEPTION INTERACTION BINDINGS -----------------
    function loadReceptionInit() {
        const registerForm = document.getElementById('reception-register-form');
        const tokenCard = document.getElementById('reception-token-card');
        const bioBtn = document.getElementById('rec-biometric-btn');
        const bioPrompt = document.getElementById('biometric-scan-prompt');
        const bioOverlay = document.getElementById('biometric-camera-overlay');
        const bioSuccess = document.getElementById('biometric-success-overlay');
        const uploadBtn = document.getElementById('rec-upload-btn');
        const uploadBox = document.getElementById('doc-upload-box');
        const scanningBox = document.getElementById('doc-scanning-box');
        const progressBar = document.getElementById('ocr-progress-bar');
        const progressPct = document.getElementById('ocr-progress-pct');
        const ocrRaw = document.getElementById('ocr-results-raw');
        const insuranceForm = document.getElementById('rec-insurance-form');
        const insuranceResults = document.getElementById('rec-ins-results');
        const visitorForm = document.getElementById('rec-visitor-form');

        // Registration Token
        if (registerForm) {
            registerForm.addEventListener('submit', (e) => {
                e.preventDefault();
                const name = document.getElementById('rec-pat-name').value;
                const age = document.getElementById('rec-pat-age').value;
                const gender = document.getElementById('rec-pat-gender').value;
                const dept = document.getElementById('rec-pat-dept').value;
                const priority = document.getElementById('rec-pat-priority').value;

                fetch('/api/reception/register', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name, age, gender, department: dept, priority })
                })
                .then(res => res.json())
                .then(data => {
                    tokenCard.style.display = 'block';
                    document.getElementById('rec-token-id').textContent = data.token_id;
                    document.getElementById('rec-token-name').textContent = data.patient_name;
                    document.getElementById('rec-token-counter').textContent = data.assigned_counter;
                    document.getElementById('rec-token-priority').textContent = data.priority;
                    
                    const priorityTag = document.getElementById('rec-token-priority');
                    priorityTag.className = data.priority === 'Emergency' ? 'risk-tag high' : (data.priority === 'Urgent' ? 'risk-tag medium' : 'risk-tag low');
                });
            });
        }

        // Biometric scanning
        if (bioBtn) {
            bioBtn.addEventListener('click', () => {
                bioBtn.disabled = true;
                bioBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Camera Initializing...';
                bioPrompt.style.display = 'none';
                bioOverlay.style.display = 'block';

                setTimeout(() => {
                    bioOverlay.style.display = 'none';
                    bioSuccess.style.display = 'flex';
                    bioBtn.innerHTML = '<i class="fa-solid fa-circle-check"></i> Biometric Checked-in';
                    alert('Face recognition ID matched. Patient verified in database!');
                }, 2500);
            });
        }

        // OCR Scanner
        if (uploadBtn) {
            uploadBtn.addEventListener('click', () => {
                uploadBtn.disabled = true;
                uploadBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Reading Card...';
                uploadBox.style.display = 'none';
                scanningBox.style.display = 'flex';

                let pct = 0;
                const interval = setInterval(() => {
                    pct += 10;
                    progressBar.style.width = pct + '%';
                    progressPct.textContent = pct + '%';

                    if (pct >= 100) {
                        clearInterval(interval);
                        fetch('/api/reception/scan_document', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ document_type: 'Driver License' })
                        })
                        .then(res => res.json())
                        .then(data => {
                            uploadBtn.innerHTML = '<i class="fa-solid fa-check"></i> Scan Complete';
                            ocrRaw.innerHTML = `
                                <strong>ID:</strong> ${data.document_id}<br>
                                <strong>DOB:</strong> ${data.parsed_dob}<br>
                                <strong>Address:</strong> ${data.parsed_address}<br>
                                <strong>Confidence:</strong> ${data.confidence_score}<br>
                                <strong>Reader:</strong> ${data.ocr_engine}
                            `;
                        });
                    }
                }, 200);
            });
        }

        // Insurance
        if (insuranceForm) {
            insuranceForm.addEventListener('submit', (e) => {
                e.preventDefault();
                const provider = document.getElementById('rec-ins-provider').value;
                const policy = document.getElementById('rec-ins-policy').value;

                fetch('/api/reception/verify_insurance', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ patient_id: 'PAT1001', policy_number: policy, provider })
                })
                .then(res => res.json())
                .then(data => {
                    insuranceResults.style.display = 'block';
                    if (data.status === 'Active') {
                        insuranceResults.style.background = 'rgba(16, 185, 129, 0.1)';
                        insuranceResults.style.borderColor = 'rgba(16, 185, 129, 0.3)';
                        insuranceResults.style.color = 'var(--success)';
                        insuranceResults.innerHTML = `
                            <strong>Status: Active Eligible</strong><br>
                            Limit: ${data.coverage_limit} | Co-pay: ${data.copay_percent}%<br>
                            ${data.verification_details}
                        `;
                    } else {
                        insuranceResults.style.background = 'rgba(244, 63, 94, 0.1)';
                        insuranceResults.style.borderColor = 'rgba(244, 63, 94, 0.3)';
                        insuranceResults.style.color = 'var(--danger)';
                        insuranceResults.innerHTML = `
                            <strong>Status: ${data.status}</strong><br>
                            ${data.verification_details}
                        `;
                    }
                });
            });
        }

        // Visitor Pass
        if (visitorForm) {
            visitorForm.addEventListener('submit', (e) => {
                e.preventDefault();
                const vName = document.getElementById('rec-vis-name').value;
                const pName = document.getElementById('rec-vis-pat').value;
                const relation = document.getElementById('rec-vis-rel').value;
                const purpose = document.getElementById('rec-vis-purp').value;

                fetch('/api/reception/visitor_pass', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ visitor_name: vName, patient_name: pName, relation, purpose })
                })
                .then(res => res.json())
                .then(data => {
                    const passWin = window.open('', '_blank');
                    passWin.document.write(`
                        <html>
                        <head>
                            <title>HealthAI - Visitor Pass</title>
                            <style>
                                body { font-family: sans-serif; text-align: center; padding: 30px; color: #1e293b; }
                                .pass-card { border: 2px solid #6366f1; border-radius: 12px; padding: 20px; display: inline-block; width: 300px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); }
                                h2 { color: #6366f1; margin-top: 0; }
                                .barcode { background: #000; height: 40px; margin: 15px auto; width: 80%; }
                                .details { text-align: left; font-size: 13px; line-height: 1.5; margin: 15px 0; }
                                .btn-print { background: #6366f1; color: white; padding: 6px 12px; border: none; border-radius: 4px; cursor: pointer; margin-top: 10px; }
                                @media print { .btn-print { display: none; } }
                            </style>
                        </head>
                        <body>
                            <div class="pass-card">
                                <h2>VISITOR ACCESS PASS</h2>
                                <div style="font-weight:bold; font-size:16px;">ID: ${data.pass_id}</div>
                                <div class="details">
                                    <strong>Visitor:</strong> ${data.visitor_name}<br>
                                    <strong>Patient:</strong> ${data.patient_name} (${data.relation})<br>
                                    <strong>Purpose:</strong> ${data.purpose}<br>
                                    <strong>Expires:</strong> ${data.valid_until}
                                </div>
                                <div class="barcode"></div>
                                <div style="font-size:10px; font-family:monospace; color:#64748b;">${data.barcode_seed}</div>
                                <button class="btn-print" onclick="window.print()">Print Visitor Pass</button>
                            </div>
                        </body>
                        </html>
                    `);
                    passWin.document.close();
                });
            });
        }
    }

    // ----------------- 23. NURSE & WARD PORTAL INTERACTION BINDINGS -----------------
    let activeNursePatientId = "PAT1001";
    let simulatedDripVolume = 500;

    function loadNurseInit() {
        const patientItems = document.querySelectorAll('#nurse-patient-list .vital-item');
        const vitalsForm = document.getElementById('nurse-vitals-form');
        const vitalsStatus = document.getElementById('nurse-vitals-status');
        const ivAdminBtn = document.getElementById('iv-admin-btn');
        const ivStatus = document.getElementById('iv-admin-status');
        const ivBag = document.getElementById('iv-fluid-bag');
        const ivVolume = document.getElementById('iv-fluid-volume');
        const handoverForm = document.getElementById('nurse-handover-form');
        const handoverStatus = document.getElementById('nurse-handover-status');

        // Select active patient
        patientItems.forEach(item => {
            item.addEventListener('click', () => {
                patientItems.forEach(p => {
                    p.classList.remove('active-patient');
                    p.style.background = 'var(--glass-card)';
                    p.style.borderColor = 'var(--glass-border)';
                });
                item.classList.add('active-patient');
                item.style.background = 'var(--glass-highlight)';
                item.style.borderColor = 'var(--primary)';

                activeNursePatientId = item.getAttribute('data-patient');
                const pName = item.querySelector('span').textContent.split(' (')[0];
                document.getElementById('iv-patient-name').textContent = pName;

                // Set fluid details depending on patient
                const fluids = {
                    "PAT1001": { type: "Normal Saline", vol: 500 },
                    "PAT1002": { type: "Dextrose 5%", vol: 350 },
                    "PAT1003": { type: "Ringer's Lactate", vol: 420 }
                };
                const config = fluids[activeNursePatientId] || { type: "Normal Saline", vol: 500 };
                document.getElementById('iv-fluid-type').textContent = config.type;
                simulatedDripVolume = config.vol;
                ivVolume.textContent = simulatedDripVolume + "ml";
                ivBag.style.height = (simulatedDripVolume / 500) * 100 + "%";

                // Seed some random vitals in fields for speed
                const randHr = Math.floor(70 + Math.random() * 20);
                const randSpo2 = Math.floor(95 + Math.random() * 5);
                const randSys = Math.floor(115 + Math.random() * 20);
                const randDia = Math.floor(75 + Math.random() * 12);
                document.getElementById('nur-vit-hr').value = randHr;
                document.getElementById('nur-vit-spo2').value = randSpo2;
                document.getElementById('nur-vit-sys').value = randSys;
                document.getElementById('nur-vit-dia').value = randDia;
                vitalsStatus.style.display = 'none';
            });
        });

        // Record vitals
        if (vitalsForm) {
            vitalsForm.addEventListener('submit', (e) => {
                e.preventDefault();
                const payload = {
                    patient_id: activeNursePatientId,
                    heart_rate: parseInt(document.getElementById('nur-vit-hr').value),
                    spo2: parseInt(document.getElementById('nur-vit-spo2').value),
                    systolic: parseInt(document.getElementById('nur-vit-sys').value),
                    diastolic: parseInt(document.getElementById('nur-vit-dia').value),
                    temperature: parseFloat(document.getElementById('nur-vit-temp').value),
                    pain_score: parseInt(document.getElementById('nur-vit-pain').value),
                    fall_risk: document.getElementById('nur-vit-fall').checked,
                    infection_warning: document.getElementById('nur-vit-inf').checked
                };

                fetch('/api/nurse/vitals', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                })
                .then(res => res.json())
                .then(data => {
                    vitalsStatus.style.display = 'block';
                    let alertClass = 'risk-tag low';
                    if (data.triage_summary === 'Critical Review Needed') alertClass = 'risk-tag high';
                    else if (data.triage_summary === 'Monitor Status') alertClass = 'risk-tag medium';

                    let warningsList = data.warnings.map(w => `<li style="margin-top:4px;"><i class="fa-solid fa-triangle-exclamation"></i> ${w}</li>`).join('');
                    if (!warningsList) warningsList = '<li><i class="fa-solid fa-circle-check"></i> Vitals stable. No clinical alerts.</li>';

                    vitalsStatus.style.background = data.triage_summary === 'Critical Review Needed' ? 'rgba(244,63,94,0.1)' : 'rgba(255,255,255,0.02)';
                    vitalsStatus.style.borderColor = data.triage_summary === 'Critical Review Needed' ? 'rgba(244,63,94,0.3)' : 'var(--glass-border)';
                    vitalsStatus.style.borderStyle = 'solid';
                    vitalsStatus.style.borderWidth = '1px';

                    vitalsStatus.innerHTML = `
                        <div style="display:flex; justify-content:space-between; align-items:center; font-weight:600; margin-bottom:8px;">
                            <span>Triage: <strong class="${alertClass}">${data.triage_summary}</strong></span>
                            <span style="font-size:11px; color:var(--text-secondary);">${data.timestamp}</span>
                        </div>
                        <ul style="list-style:none; padding:0; font-size:11px; color:var(--text-secondary);">
                            ${warningsList}
                        </ul>
                    `;

                    // Update corresponding bedside list vitals summary
                    const activeItem = document.querySelector('#nurse-patient-list .active-patient');
                    if (activeItem) {
                        activeItem.querySelector('div:nth-child(2)').textContent = 
                            `Last Vitals: ${payload.heart_rate} bpm | ${payload.systolic}/${payload.diastolic} mmHg | SpO2: ${payload.spo2}%`;
                    }
                });
            });
        }

        // Administer IV Drip
        if (ivAdminBtn) {
            ivAdminBtn.addEventListener('click', () => {
                const dose = document.getElementById('iv-dose-admin').value;

                fetch('/api/nurse/med_admin', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ patient_id: activeNursePatientId, medicine_name: 'IV Infusion', dose, is_iv: true })
                })
                .then(res => res.json())
                .then(data => {
                    ivStatus.style.display = 'block';
                    ivStatus.textContent = data.message;
                    simulatedDripVolume = data.remaining_volume_ml;
                    ivVolume.textContent = simulatedDripVolume + "ml";
                    
                    // Animate bag drops
                    ivBag.style.height = (simulatedDripVolume / 500) * 100 + "%";

                    setTimeout(() => {
                        ivStatus.style.display = 'none';
                    }, 4000);
                });
            });
        }

        // Handover
        if (handoverForm) {
            handoverForm.addEventListener('submit', (e) => {
                e.preventDefault();
                const nurse = document.getElementById('nur-hand-name').value;
                const notes = document.getElementById('nur-hand-notes').value;

                fetch('/api/nurse/shift_handover', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ nurse_name: nurse, shift: 'Day', notes })
                })
                .then(res => res.json())
                .then(data => {
                    handoverStatus.style.display = 'block';
                    handoverStatus.textContent = `${data.status} (by ${data.nurse_name})`;
                    document.getElementById('nur-hand-notes').value = '';

                    setTimeout(() => {
                        handoverStatus.style.display = 'none';
                    }, 4000);
                });
            });
        }
    }

    if ('speechSynthesis' in window) {
        window.speechSynthesis.getVoices();
    }
});
