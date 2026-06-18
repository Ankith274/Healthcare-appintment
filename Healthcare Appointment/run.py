import os
import subprocess
import sys

def main():
    print("==================================================================")
    print("   Smart Healthcare Appointment No-Show & Resource Optimizer   ")
    print("==================================================================")
    
    # 1. Check/Install dependencies (optional run instructions, but let's let the user run them or do it if needed)
    print("\n[Step 1/3] Setting up Database and training ML Models...")
    try:
        import pandas
        import sklearn
        import joblib
    except ImportError:
        print("Required dependencies not found. Please install them using:")
        print("pip install -r requirements.txt")
        sys.exit(1)
        
    # Run ml_engine.py
    import ml_engine
    print("Initializing Database structure...")
    ml_engine.init_db()
    print("Generating synthetic appointment logs...")
    ml_engine.generate_mock_data()
    print("Preprocessing records and training predictive ML models...")
    ml_engine.preprocess_and_train()
    
    print("\n[Step 2/3] Verification of trained models...")
    if os.path.exists(os.path.join(ml_engine.MODEL_DIR, 'no_show_classifier.joblib')):
        print("[OK] Models saved successfully in ./models/")
    else:
        print("[ERROR] Model training failed. Check logs.")
        sys.exit(1)
        
    print("\n[Step 3/3] Starting Flask Backend Server...")
    print("Dashboard address: http://127.0.0.1:5000")
    print("==================================================================")
    
    import sys
    debug_mode = "--dev" in sys.argv or "--debug" in sys.argv
    
    from app import app
    if debug_mode:
        print("[OK] Starting Flask Development Server in Debug Mode...")
        app.run(debug=True, host='127.0.0.1', port=5000)
    else:
        try:
            from waitress import serve
            print("[OK] Starting Waitress WSGI Production Server...")
            serve(app, host='127.0.0.1', port=5000)
        except ImportError:
            print("[WARNING] Waitress not found. Falling back to standard server...")
            app.run(debug=False, host='127.0.0.1', port=5000)

if __name__ == "__main__":
    main()
