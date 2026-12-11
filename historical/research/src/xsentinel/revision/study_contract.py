"""Fail-closed access gates for the independent study's global barriers."""
from pathlib import Path
from xsentinel.utils import read_json,sha256

SEEDS=(17,29,43,59,71)
DATASETS=('EMBER2018','EMBER2024')
CELLS=tuple(f'{d}/seed_{s}' for d in DATASETS for s in SEEDS)


def require_barrier(base,phase):
    base=Path(base).resolve()
    kind={'confirmation':'attacks','final':'filters'}[phase]
    path=base/f'ALL_{kind.upper()}_LOCKED.json'
    if not path.exists():raise PermissionError('Held-out barrier absent')
    state=read_json(path)
    if (state.get('status')!='LOCKED' or state.get('kind')!=f'independent-study-{kind}-v1'
            or sorted(state.get('cells',[]))!=sorted(CELLS) or not state.get('files')):
        raise PermissionError('Incomplete or wrong study barrier')
    for name,h in state['files'].items():
        p=(base/name).resolve()
        if not p.is_relative_to(base) or not p.is_file() or sha256(p)!=h:
            raise ValueError('Barrier artifact changed: '+name)
    return state
