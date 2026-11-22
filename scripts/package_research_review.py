"""Entry point for packaging the research snapshot independently of V3."""
from pathlib import Path
import runpy

root=Path(__file__).resolve().parents[1]
runpy.run_path(str(root/'research/scripts/package_teacher_review.py'),run_name='__main__')
