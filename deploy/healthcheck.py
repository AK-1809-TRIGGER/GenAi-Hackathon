"""Check the local HTTP endpoint used for container liveness."""
import os
import sys
from urllib.request import urlopen

def main():
    port = int(os.environ.get("PORT", "8080"))
    with urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as response:
        if response.status != 200 or response.read(16).strip() != b"ok":
            return 1
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError):
        sys.exit(1)
