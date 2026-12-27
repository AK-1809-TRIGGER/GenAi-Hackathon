"""Validate the included fixture and exec the container's Streamlit server."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from memory_system import load_claims, replay_claims

def port_from_env():
    raw = os.environ.get("PORT", "8080")
    try:
        port = int(raw)
    except ValueError as exc:
        raise ValueError("PORT must be an integer between 1 and 65535") from exc
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be an integer between 1 and 65535")
    return port

def main():
    port = port_from_env()
    # Fail early rather than accepting traffic with a missing/malformed fixture.
    claims = load_claims()
    if not claims:
        raise ValueError("Included claims fixture is empty")
    replay_claims(claims)
    os.chdir(ROOT)  # ensures Streamlit can find the matching theme configuration
    os.execv(sys.executable, [sys.executable, "-m", "streamlit", "run",
                             str(ROOT / "ui" / "app.py"),
                             "--server.address=0.0.0.0", f"--server.port={port}",
                             "--server.headless=true", "--global.developmentMode=false", "--browser.gatherUsageStats=false"])

if __name__ == "__main__":
    main()
