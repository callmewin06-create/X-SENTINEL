"""Copy only Git-visible source for hermetic V3 repository tests.

Includes staged and untracked, nonignored edits. Real .env, corpora, backups,
weights and virtual environments are not repository source and stay outside.
"""
from pathlib import Path
import shutil
import subprocess

root=Path(__file__).resolve().parents[1]
destination=root/'outputs/v3_test_snapshot'
destination.mkdir(exist_ok=True)
names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=root).split(b'\0')
copied=0
for raw in names:
    if not raw:continue
    name=raw.decode('utf8')
    source=root/name
    if not source.is_file():continue
    if name.startswith('research/'):
        # Research has its own pinned-environment regression job.
        continue
    target=destination/name
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(source,target);copied+=1
print('V3_SOURCE_SNAPSHOT',copied)
