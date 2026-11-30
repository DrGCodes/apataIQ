"""
Launcher script for ApataIQ Application
Runs FastAPI backend serving the interactive frontend web dashboard.
"""

import sys
import os
import uvicorn

# Ensure backend directory is in path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    print("=" * 65)
    print(" ApataIQ — Intelligent Construction QS & Real Estate System")
    print(" Augustus Frimpong Residential Development — Greater Accra, Ghana")
    print("=" * 65)
    print(f"Starting server on port {port} (0.0.0.0) ...")
    print(f"Dashboard URL: http://localhost:{port}")
    print(f"IP URL:        http://127.0.0.1:{port}")
    print(f"API Docs:      http://localhost:{port}/docs")
    print("Press Ctrl+C to stop.")
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=True)
