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
    # Render and other cloud platforms provide port via $PORT environment variable
    port_env = os.environ.get("PORT")
    if port_env:
        port = int(port_env)
    elif len(sys.argv) > 1:
        port = int(sys.argv[1])
    else:
        port = 5000

    # Disable auto-reload in cloud/production environments
    is_cloud = os.environ.get("RENDER") is not None or os.environ.get("ENVIRONMENT") == "production"
    reload_mode = not is_cloud

    print("=" * 65)
    print(" ApataIQ — Intelligent Construction QS & Real Estate System")
    print(" Augustus Frimpong Residential Development — Greater Accra, Ghana")
    print("=" * 65)
    print(f"Starting server on port {port} (0.0.0.0) ...")
    print(f"Cloud/Production: {is_cloud} (Reload: {reload_mode})")
    print(f"Dashboard URL:    http://localhost:{port}")
    print(f"API Docs:         http://localhost:{port}/docs")
    print("Press Ctrl+C to stop.")
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=reload_mode)
