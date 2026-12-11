"""Wait for RAM headroom, then resume the unchanged frozen filter runner."""
import ctypes,json,msvcrt,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'outputs/jstis_self_service_2026_11_26/independent_completion'


def available():
    class Memory(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ('total','available','page_total','page_available','virtual','virtual_available','extended')]
    s=Memory();s.length=ctypes.sizeof(s)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):raise OSError('RAM query failed')
    return s.available


def main():
    with (BASE/'filter.resume.supervisor.lock').open('a+b') as f:
        f.seek(0);f.write(b'1');f.flush();f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        while not (BASE/'ALL_FILTERS_LOCKED.json').exists():
            free=available();state=dict(status='WAITING_FOR_RAM' if free<6*1024**3 else 'LAUNCHING_FROZEN_FILTERS',available_gib=free/1024**3,launch_headroom_gib=6,final_opened=False)
            path=BASE/'FILTER_SUPERVISOR_STATUS.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=2));tmp.replace(path)
            if free<6*1024**3:time.sleep(30);continue
            with (BASE/'logs/filter_driver.log').open('a',encoding='utf8') as log:
                p=subprocess.run([sys.executable,'-u',str(ROOT/'research/scripts/run_independent_filters.py'),'--wait'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
            if p.returncode:
                status=json.loads((BASE/'FILTER_STATUS.json').read_text())
                if 'Insufficient free RAM' not in status.get('error',''):raise RuntimeError('Filter failed; inspect saved error before resuming')
                time.sleep(30)


if __name__=='__main__':main()
