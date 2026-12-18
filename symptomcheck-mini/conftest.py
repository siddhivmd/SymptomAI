import os

# Every test request comes from the same client IP, so the 10/minute limit would make later tests fail.
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
