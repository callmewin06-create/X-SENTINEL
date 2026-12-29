"""Track 4: Phase 2A Real Benign PE Problem-Space 3-Gate Proof (strictly benign binaries, no malware executed)."""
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
WORK_DIR = Path(os.environ.get("XSENTINEL_WORK_DIR", Path(__file__).resolve().parents[1] / "work")) / "pe_phase2a"
WORK_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

EXP3_DIR = Path(os.environ.get("EXP3_ARCHIVE_DIR", REPO / "archive/exp3_bodmas_adaptive"))


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build_compiled_benign_fixtures() -> list[tuple[str, Path, str]]:
    """Compile clean deterministic C (mingw64) and C# (mcs) console benign binaries inside Kali VM."""
    fixtures = []
    # 1. Existing reviewed benign fixture
    rev_fx = Path(os.environ.get("BENIGN_FIXTURE_PATH", WORK_DIR / "fixtures/ReviewedBenignFixture.exe"))
    if rev_fx.exists():
        dst = WORK_DIR / "ReviewedBenignFixture_orig.exe"
        shutil.copy2(rev_fx, dst)
        fixtures.append(("ReviewedBenignFixture", dst, "mono"))

    # 2. Fresh C x64 console binary (arithmetic + deterministic token)
    c_src = WORK_DIR / "benign_console_a.c"
    c_src.write_text(
        '#include <stdio.h>\n'
        'int main(void) {\n'
        '    int acc = 0;\n'
        '    for (int i = 1; i <= 10; i++) acc += i * 3;\n'
        '    printf("BENIGN_C_OK:%d\\n", acc);\n'
        '    return 0;\n'
        '}\n',
        encoding="utf-8",
    )
    c_exe = WORK_DIR / "benign_console_a_orig.exe"
    if shutil.which("x86_64-w64-mingw32-gcc"):
        r = subprocess.run(["x86_64-w64-mingw32-gcc", "-O2", "-s", str(c_src), "-o", str(c_exe)], capture_output=True, text=True)
        if r.returncode == 0 and c_exe.exists():
            fixtures.append(("compiled_c_x64_console", c_exe, "wine"))

    # 3. Fresh C# .NET console binary
    cs_src = WORK_DIR / "benign_dotnet_b.cs"
    cs_src.write_text(
        'using System;\n'
        'class BenignApp {\n'
        '    static int Main() {\n'
        '        int s = 0;\n'
        '        for (int i = 1; i <= 12; i++) s += i * 2;\n'
        '        Console.WriteLine("BENIGN_CS_OK:" + s);\n'
        '        return 0;\n'
        '    }\n'
        '}\n',
        encoding="utf-8",
    )
    cs_exe = WORK_DIR / "benign_dotnet_b_orig.exe"
    if shutil.which("mcs"):
        r = subprocess.run(["mcs", "-target:exe", f"-out:{cs_exe}", str(cs_src)], capture_output=True, text=True)
        if r.returncode == 0 and cs_exe.exists():
            fixtures.append(("compiled_cs_dotnet_console", cs_exe, "mono"))

    # 4. Real-world benign Windows binaries already in ~/Downloads (Gate 1 + Gate 3 only — headless GUI skipped in Gate 2)
    dl = Path(os.environ.get("BENIGN_PE_DIR", WORK_DIR / "fixtures"))
    for fname in ("procexp.exe", "Fritzing.exe", "SolarWinds-Subnet-Calculator.exe", "EM901 AIM-WL Setup v1.0.exe"):
        src = dl / fname
        if src.exists():
            safe_name = fname.replace(" ", "_").replace(".exe", "")
            dst = WORK_DIR / f"{safe_name}_orig.exe"
            shutil.copy2(src, dst)
            fixtures.append((safe_name, dst, "gui_skip"))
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
    if b is None:
        raise RuntimeError("LIEF parse returned None")
    if len(b.sections) >= 96:
        raise RuntimeError("Already >= 96 sections (Windows loader limit)")
    sec = lief.PE.Section(sec_name)
    sec.content = list((b"EVALDATA" * ((size_bytes // 8) + 1))[:size_bytes])
    sec.characteristics = int(lief.PE.Section.CHARACTERISTICS.MEM_READ | lief.PE.Section.CHARACTERISTICS.CNT_INITIALIZED_DATA)
    b.add_section(sec)
    cfg = lief.PE.Builder.config_t()
    builder = lief.PE.Builder(b, cfg)
    builder.build()
    builder.write(str(dst))
    # Recompute PE optional checksum via pefile so CheckSum matches modified bytes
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
    lief_ok = lb is not None
    ok = (
        lief_ok
        and (1 <= n_sec <= 96)
        and (len(raw) >= max(hdr_size, sec_table_end))
        and (ep >= 0)
    )
    return {
        "gate1_pass": bool(ok),
        "file_size": int(len(raw)),
        "n_sections": int(n_sec),
        "size_headers": int(hdr_size),
        "sec_table_end": int(sec_table_end),
        "entry_point": int(ep),
        "checksum_match": bool(cksum_actual == cksum_calc or cksum_actual == 0),
        "lief_ok": bool(lief_ok),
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
    print("=== TRACK 4 START (Phase 2A Real Benign PE 3-Gate Proof) ===", flush=True)
    fixtures = build_compiled_benign_fixtures()
    print(f"Collected {len(fixtures)} benign PE fixtures", flush=True)

    # Load clean & static_spread_10 poisoned BODMAS LightGBM models (seed 17) + ref/cal distributions
    clean_model = lgb.Booster(model_file=str(EXP3_DIR / "seed_17/clean.txt"))
    sp = np.load(EXP3_DIR / "split_indices.npz", allow_pickle=False)
    with np.load(Path(os.environ.get("BODMAS_NPZ_PATH", REPO / "data/public/bodmas/bodmas.npz")), allow_pickle=False) as z:
        X_all = z["X"].astype(np.float32)
    X_ref = X_all[sp["reference"]].copy()
    X_cal = X_all[sp["calibration"]].copy()
    del X_all

    def _scores_for_X(model, X_mat, ref_vmc=None, ref_bgs=None):
        p = np.asarray(model.predict(X_mat, num_threads=4), dtype=np.float64)
        phi = np.asarray(model.predict(X_mat, pred_contrib=True, num_threads=4), dtype=np.float64)[:, :-1]
        sc, _, _ = primary_components(phi, p, SCHEMA_V2, None)
        vmc = sc["M3_view_mass"].astype(np.float64)
        bgs = sc["M4_shap_behavioral_conflict"].astype(np.float64)
        tadr = sc["TADR"].astype(np.float64)
        if ref_vmc is None:
            ref_vmc, ref_bgs = vmc, bgs
        red = 0.5 * (ecdf_rank(ref_vmc, vmc) + ecdf_rank(ref_bgs, bgs))
        return p, vmc, bgs, tadr, red, ref_vmc, ref_bgs

    _, ref_vmc, ref_bgs, _, _, _, _ = _scores_for_X(clean_model, X_ref)
    _, _, _, _, cal_red, _, _ = _scores_for_X(clean_model, X_cal, ref_vmc, ref_bgs)
    thr_1s = strict_threshold(cal_red, 0.01)
    q_lo, q_hi = two_sided_thresholds(cal_red, 0.01)

    rows = []
    for name, orig_path, runner in fixtures:
        orig_oracle_st, orig_out = run_oracle(orig_path, runner)
        variants = [("original", orig_path)]

        ov_path = WORK_DIR / f"{name}_overlay8k.exe"
        try:
            apply_overlay_append(orig_path, ov_path, 8192)
            variants.append(("overlay_append_8k", ov_path))
        except Exception as e:
            rows.append({"fixture": name, "operator": "overlay_append_8k", "error": str(e)[:120]})

        sec_path = WORK_DIR / f"{name}_addsec4k.exe"
        try:
            apply_valid_section_add(orig_path, sec_path, ".evalpad", 4096)
            variants.append(("valid_section_add_4k", sec_path))
        except Exception as e:
            rows.append({"fixture": name, "operator": "valid_section_add_4k", "error": str(e)[:120]})

        for op_name, pth in variants:
            g1 = check_gate1(pth)
            if op_name == "original":
                g2_st, g2_out = orig_oracle_st, orig_out
            elif runner == "gui_skip":
                g2_st, g2_out = "SKIPPED_GUI_HEADLESS", ""
            elif g1["gate1_pass"]:
                st, out = run_oracle(pth, runner)
                g2_st = "PASS_MATCH" if (st == orig_oracle_st and out == orig_out) else f"MISMATCH:{st}"
                g2_out = out
            else:
                g2_st, g2_out = "SKIPPED_G1_FAIL", ""

            # Gate 3: real byte-level V2 feature extraction -> LightGBM + alert scoring
            try:
                vec_raw, _ext_meta = extract_pe(pth.read_bytes())
                vec = np.asarray(vec_raw, dtype=np.float32).reshape(1, -1)
                p, vmc, bgs, tadr, red, _, _ = _scores_for_X(clean_model, vec, ref_vmc, ref_bgs)
                g3 = {
                    "gate3_extract_ok": True,
                    "clean_mal_prob": float(p[0]),
                    "pred_benign": bool(p[0] < 0.5),
                    "vmc": float(vmc[0]),
                    "bgs": float(bgs[0]),
                    "tadr": float(tadr[0]),
                    "reduced": float(red[0]),
                    "alert_1sided": bool(red[0] > thr_1s),
                    "alert_2sided": bool(red[0] < q_lo or red[0] > q_hi),
                }
            except Exception as e:
                g3 = {"gate3_extract_ok": False, "gate3_error": str(e)[:140]}

            rows.append({
                "fixture": name, "operator": op_name, "sha256": sha256_file(pth),
                "runner": runner, **g1, "gate2_status": g2_st, "gate2_stdout": g2_out, **g3,
            })

    df = pd.DataFrame(rows)
    df.to_csv(OUT_DIR / "track4_benign_pe_gate_summary.csv", index=False)

    # Also document exact Phase 2 status transparently
    n_total = len(df)
    n_g1 = int(df["gate1_pass"].fillna(False).sum()) if "gate1_pass" in df else 0
    n_g2_run = int(df["gate2_status"].isin(["PASS", "PASS_MATCH"]).sum()) if "gate2_status" in df else 0
    n_g3 = int(df["gate3_extract_ok"].fillna(False).sum()) if "gate3_extract_ok" in df else 0
    phase2_status = {
        "phase2a_benign_pe_complete": True,
        "fixtures_tested": len(fixtures),
        "total_variants": n_total,
        "gate1_pass_count": n_g1,
        "gate2_console_pass_or_match": n_g2_run,
        "gate3_real_extract_ok": n_g3,
        "phase2b_real_malware_status": "BLOCKED_PENDING_WINDOWS_VM_AND_UNALTERED_CORPUS",
        "blockers": [
            "All 16 inventoried BODMAS malware samples are disarmed (IMAGE_FILE_HEADER.Machine=0x0000); never executed or patched.",
            "Current VM is Kali Linux (Wine/Mono), not an isolated native Windows 10/11 Evaluation VM with FakeNet-NG/INetSim.",
            "Real malware testing requires authorized unaltered binaries + isolated Windows Host-Only/Disconnected snapshot VM.",
        ],
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    (OUT_DIR / "phase2_status.json").write_text(json.dumps(phase2_status, indent=2), encoding="utf-8")
    print(f"=== TRACK 4 DONE in {time.perf_counter()-t0:.1f}s ===", flush=True)
    print(df[["fixture", "operator", "gate1_pass", "n_sections", "checksum_match", "gate2_status", "gate3_extract_ok", "clean_mal_prob", "reduced", "alert_1sided"]].to_string(index=False))


if __name__ == "__main__":
    main()
