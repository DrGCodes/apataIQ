"""
Launcher script for ApataIQ Application
Loads optional local `.env` and runs FastAPI backend serving the web dashboard.
"""

import sys
import os
import uvicorn

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")

# Ensure backend directory is in path
sys.path.insert(0, BACKEND_DIR)


def _load_local_env():
    env_path = os.path.join(ROOT_DIR, ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


if __name__ == "__main__":
    _load_local_env()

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

    backend_label = os.environ.get("DB_BACKEND", "auto (sqlite unless MYSQL_HOST/URL set)")
    print("=" * 65)
    print(" ApataIQ — Intelligent Construction QS & Real Estate System")
    print("=" * 65)
    print(f"Starting server on port {port} (0.0.0.0) ...")
    print(f"Cloud/Production: {is_cloud} (Reload: {reload_mode})")
    print(f"Database mode:    {backend_label}")
    print(f"Dashboard URL:    http://localhost:{port}")
    print(f"API Docs:         http://localhost:{port}/docs")
    print("Press Ctrl+C to stop.")
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=reload_mode)
