"""Gap 3: Expanded Track 4 Phase 2A — 10 real benign PE fixtures (30 variants) + extraction determinism check."""
from __future__ import annotations

import os

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import lief
import lightgbm as lgb
import numpy as np
import pandas as pd
import pefile

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(os.environ.get("XSENTINEL_REPO", Path(__file__).resolve().parents[1]))
for _src_cand in (REPO / "src", REPO / "research" / "src"):
    if _src_cand.is_dir() and str(_src_cand) not in sys.path:
        sys.path.insert(0, str(_src_cand))

from eval_core import SCHEMA_V2, strict_threshold, two_sided_thresholds
from xsentinel.data.pe import extract_pe
from xsentinel.detection.calibration import rank as ecdf_rank
from xsentinel.detection.components import primary_components

OUT_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "export_bundle"
WORK_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "pe_phase2a_expanded"
WORK_DIR.mkdir(parents=True, exist_ok=True)
EXP3_DIR = Path(os.environ.get("EXP3_ARCHIVE_DIR", REPO / "archive/exp3_bodmas_adaptive"))


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def compile_fixture(name: str, lang: str, src_code: str, runner: str) -> tuple[str, Path, str] | None:
    ext = ".c" if lang == "c" else ".cs"
    src = WORK_DIR / f"{name}{ext}"
    exe = WORK_DIR / f"{name}_orig.exe"
    src.write_text(src_code, encoding="utf-8")
    if lang == "c" and shutil.which("x86_64-w64-mingw32-gcc"):
        r = subprocess.run(["x86_64-w64-mingw32-gcc", "-O2", "-s", str(src), "-o", str(exe)], capture_output=True, text=True)
        return (name, exe, runner) if r.returncode == 0 and exe.exists() else None
    if lang == "cs" and shutil.which("mcs"):
        r = subprocess.run(["mcs", "-target:exe", f"-out:{exe}", str(src)], capture_output=True, text=True)
        return (name, exe, runner) if r.returncode == 0 and exe.exists() else None
    return None


def build_fixtures() -> list[tuple[str, Path, str]]:
    fixtures = []
    rev_fx = Path(os.environ.get("BENIGN_FIXTURE_PATH", WORK_DIR / "fixtures/ReviewedBenignFixture.exe"))
    if rev_fx.exists():
        dst = WORK_DIR / "ReviewedBenignFixture_orig.exe"
        shutil.copy2(rev_fx, dst)
        fixtures.append(("ReviewedBenignFixture", dst, "mono"))

    specs = [
        ("compiled_c_x64_console", "c", "wine",
         '#include <stdio.h>\nint main(void){int a=0;for(int i=1;i<=10;i++)a+=i*3;printf("BENIGN_C1:%d\\n",a);return 0;}\n'),
        ("compiled_c_x64_checksum", "c", "wine",
         '#include <stdio.h>\n#include <stdint.h>\nint main(void){const char *s="eval_benign_pe";uint32_t h=2166136261u;for(int i=0;s[i];i++)h=(h^(uint8_t)s[i])*16777619u;printf("BENIGN_C2:%u\\n",h);return 0;}\n'),
        ("compiled_c_x64_matrix", "c", "wine",
         '#include <stdio.h>\nint main(void){int s=0;for(int r=1;r<=6;r++)for(int c=1;c<=6;c++)s+=r*c;printf("BENIGN_C3:%d\\n",s);return 0;}\n'),
        ("compiled_cs_dotnet_console", "cs", "mono",
         'using System;class A{static int Main(){int s=0;for(int i=1;i<=12;i++)s+=i*2;Console.WriteLine("BENIGN_CS1:"+s);return 0;}}\n'),
        ("compiled_cs_dotnet_collections", "cs", "mono",
         'using System;using System.Collections.Generic;class B{static int Main(){var xs=new List<int>{3,1,4,1,5,9};xs.Sort();Console.WriteLine("BENIGN_CS2:"+string.Join(",",xs));return 0;}}\n'),
    ]
    for name, lang, runner, code in specs:
        fx = compile_fixture(name, lang, code, runner)
        if fx:
            fixtures.append(fx)

    dl = Path(os.environ.get("BENIGN_PE_DIR", WORK_DIR / "fixtures"))
    for fname in ("procexp.exe", "Fritzing.exe", "SolarWinds-Subnet-Calculator.exe", "EM901 AIM-WL Setup v1.0.exe"):
        src = dl / fname
        if src.exists():
            safe = fname.replace(" ", "_").replace(".exe", "")
            dst = WORK_DIR / f"{safe}_orig.exe"
            shutil.copy2(src, dst)
            fixtures.append((safe, dst, "gui_skip"))
    return fixtures


def apply_overlay_append(src: Path, dst: Path, size_bytes: int = 8192):
    data = src.read_bytes()
    pad = (b"BENIGN_EVAL_OVERLAY_" * ((size_bytes // 20) + 1))[:size_bytes]
    dst.write_bytes(data + pad)
    pe = pefile.PE(str(dst), fast_load=False)
    if pe.OPTIONAL_HEADER.CheckSum != 0:
        pe.OPTIONAL_HEADER.CheckSum = pe.generate_checksum()
        pe.write(str(dst))
    pe.close()


def apply_valid_section_add(src: Path, dst: Path, sec_name: str = ".evalpad", size_bytes: int = 4096):
    b = lief.PE.parse(str(src))
    if b is None or len(b.sections) >= 96:
        raise RuntimeError("LIEF parse failed or >=96 sections")
    sec = lief.PE.Section(sec_name)
    sec.content = list((b"EVALDATA" * ((size_bytes // 8) + 1))[:size_bytes])
    sec.characteristics = int(lief.PE.Section.CHARACTERISTICS.MEM_READ | lief.PE.Section.CHARACTERISTICS.CNT_INITIALIZED_DATA)
    b.add_section(sec)
    cfg = lief.PE.Builder.config_t()
    builder = lief.PE.Builder(b, cfg)
    builder.build()
    builder.write(str(dst))
    pe = pefile.PE(str(dst), fast_load=False)
    pe.OPTIONAL_HEADER.CheckSum = pe.generate_checksum()
    pe.write(str(dst))
    pe.close()


def check_gate1(path: Path) -> dict:
    raw = path.read_bytes()
    pe = pefile.PE(data=raw, fast_load=False)
    n_sec = len(pe.sections)
    hdr_size = pe.OPTIONAL_HEADER.SizeOfHeaders
    sec_table_end = pe.DOS_HEADER.e_lfanew + 4 + 20 + pe.FILE_HEADER.SizeOfOptionalHeader + n_sec * 40
    ep = pe.OPTIONAL_HEADER.AddressOfEntryPoint
    cksum_actual = pe.OPTIONAL_HEADER.CheckSum
    cksum_calc = pe.generate_checksum()
    pe.close()
    lb = lief.PE.parse(str(path))
    ok = (lb is not None) and (1 <= n_sec <= 96) and (len(raw) >= max(hdr_size, sec_table_end)) and (ep >= 0)
    return {
        "gate1_pass": bool(ok), "file_size": int(len(raw)), "n_sections": int(n_sec),
        "checksum_match": bool(cksum_actual == cksum_calc or cksum_actual == 0), "lief_ok": bool(lb is not None),
    }


def run_oracle(path: Path, runner: str) -> tuple[str, str]:
    if runner == "gui_skip":
        return "SKIPPED_GUI_HEADLESS", ""
    cmd = ["mono", str(path)] if runner == "mono" else ["wine", str(path)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20, env={"WINEDEBUG": "-all", "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(Path.home())})
        out = (r.stdout or "").strip().replace("\n", " | ")[:160]
        return ("PASS" if r.returncode == 0 else f"FAIL_RC_{r.returncode}"), out
    except Exception as e:
        return f"FAIL_{type(e).__name__}", str(e)[:120]


def main():
    t0 = time.perf_counter()
    print("=== GAP 3 START: Expanded Phase 2A (10 real benign PE fixtures) ===", flush=True)
    fixtures = build_fixtures()
    clean_model = lgb.Booster(model_file=str(EXP3_DIR / "seed_17/clean.txt"))
    sp = np.load(EXP3_DIR / "split_indices.npz", allow_pickle=False)
    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
    X_ref = X_all[sp["reference"]].copy()
    X_cal = X_all[sp["calibration"]].copy()
    del X_all

    def _sc(X_mat, rv=None, rb=None):
        p = np.asarray(clean_model.predict(X_mat, num_threads=4), dtype=np.float64)
        phi = np.asarray(clean_model.predict(X_mat, pred_contrib=True, num_threads=4), dtype=np.float64)[:, :-1]
        sc, _, _ = primary_components(phi, p, SCHEMA_V2, None)
        vmc, bgs, tadr = sc["M3_view_mass"].astype(np.float64), sc["M4_shap_behavioral_conflict"].astype(np.float64), sc["TADR"].astype(np.float64)
        if rv is None:
            rv, rb = vmc, bgs
        red = 0.5 * (ecdf_rank(rv, vmc) + ecdf_rank(rb, bgs))
        return p, vmc, bgs, tadr, red, rv, rb

    _, rv, rb, _, _, _, _ = _sc(X_ref)
    _, _, _, _, cal_red, _, _ = _sc(X_cal, rv, rb)
    thr_1s = strict_threshold(cal_red, 0.01)
    q_lo, q_hi = two_sided_thresholds(cal_red, 0.01)

    rows = []
    for name, orig, runner in fixtures:
        o_st, o_out = run_oracle(orig, runner)
        ov = WORK_DIR / f"{name}_overlay8k.exe"; apply_overlay_append(orig, ov, 8192)
        sc_p = WORK_DIR / f"{name}_addsec4k.exe"; apply_valid_section_add(orig, sc_p, ".evalpad", 4096)
        for op_name, pth in (("original", orig), ("overlay_append_8k", ov), ("valid_section_add_4k", sc_p)):
            g1 = check_gate1(pth)
            if op_name == "original":
                g2_st, g2_out = o_st, o_out
            elif runner == "gui_skip":
                g2_st, g2_out = "SKIPPED_GUI_HEADLESS", ""
            else:
                st, out = run_oracle(pth, runner)
                g2_st = "PASS_MATCH" if (st == o_st and out == o_out) else f"MISMATCH:{st}"
                g2_out = out
            raw = pth.read_bytes()
            v1, _ = extract_pe(raw)
            v2, _ = extract_pe(raw)
            det_diff = float(np.max(np.abs(np.asarray(v1, dtype=np.float64) - np.asarray(v2, dtype=np.float64))))
            vec = np.asarray(v1, dtype=np.float32).reshape(1, -1)
            p, vmc, bgs, tadr, red, _, _ = _sc(vec, rv, rb)
            rows.append({
                "fixture": name, "operator": op_name, "sha256": sha256_file(pth), "runner": runner,
                **g1, "gate2_status": g2_st, "gate2_stdout": g2_out,
                "gate3_extract_ok": True, "extract_determinism_max_diff": det_diff,
                "clean_mal_prob": float(p[0]), "pred_benign": bool(p[0] < 0.5),
                "vmc": float(vmc[0]), "bgs": float(bgs[0]), "tadr": float(tadr[0]),
                "reduced": float(red[0]), "alert_1sided": bool(red[0] > thr_1s),
                "alert_2sided": bool(red[0] < q_lo or red[0] > q_hi),
            })

    df = pd.DataFrame(rows)
    df.to_csv(OUT_DIR / "track4_phase2a_expanded_summary.csv", index=False)
    status = {
        "phase2a_benign_pe_complete": True,
        "fixtures_tested": len(fixtures),
        "console_fixtures": int(sum(1 for _, _, r in fixtures if r != "gui_skip")),
        "gui_fixtures_skipped_gate2": int(sum(1 for _, _, r in fixtures if r == "gui_skip")),
        "total_variants": int(len(df)),
        "gate1_pass_count": int(df["gate1_pass"].sum()),
        "gate1_checksum_match_count": int(df["checksum_match"].sum()),
        "gate2_console_pass_or_match": int(df["gate2_status"].isin(["PASS", "PASS_MATCH"]).sum()),
        "gate3_real_extract_ok": int(df["gate3_extract_ok"].sum()),
        "extract_determinism_max_diff": float(df["extract_determinism_max_diff"].max()),
        "false_alerts_1sided": int(df["alert_1sided"].sum()),
        "false_alerts_2sided": int(df["alert_2sided"].sum()),
        "phase2b_real_malware_status": "BLOCKED_PENDING_WINDOWS_VM_AND_UNALTERED_CORPUS",
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    (OUT_DIR / "phase2_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(f"=== GAP 3 DONE in {time.perf_counter()-t0:.1f}s ===")
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
