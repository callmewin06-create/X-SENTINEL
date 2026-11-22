"""Unified entrypoint for the verified M3 workspace and V3 operator workflows."""
from pathlib import Path
import runpy
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'research'/'src'))
runpy.run_path(str(root/'research'/'dashboard'/'app.py'), run_name='__main__')
