"""Run migration-sensitive checks against a configured PostgreSQL database."""
import subprocess
import sys

subprocess.run([sys.executable, "scripts/migrate.py"], check=True)
subprocess.run([sys.executable, "-m", "pytest", "-q"], check=True)
