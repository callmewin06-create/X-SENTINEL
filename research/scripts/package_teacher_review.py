"""Build a clean, self-contained inference/research-review handoff ZIP."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/'output/teacher_system_2026_11_22'
NAME = 'X_SENTINEL_HeThong_NopThay_2026_11_22'
STAGE = DEST/'stage'/NAME
SKIP = {'.git','.venv','__pycache__','.pytest_cache','node_modules'}


def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def copy_tree(relative):
    source=ROOT/relative
    if not source.exists():return
    for p in source.rglob('*'):
        rel=p.relative_to(ROOT)
        if (not p.is_file() or any(part in SKIP for part in rel.parts) or
            p.name in {'.env','secrets.toml'} or p.suffix.lower() in {'.pyc','.dump','.exe','.dll','.sys','.zip'}):continue
        target=STAGE/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)


def write(name,text):
    path=STAGE/name;path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text,encoding='utf8',newline='\n')


def main():
    if STAGE.exists() or (DEST/(NAME+'.zip')).exists():
        raise FileExistsError('Existing handoff preserved; use a fresh output directory')
    STAGE.mkdir(parents=True)
    for name in ('src','dashboard','scripts','configs','config','database','docs','tests','experiments','.streamlit',
                 'models','outputs/primary','outputs/releases/jstis-m3-v1','data/primary',
                 'outputs/jstis_revision_2026_11_09/followup','outputs/jstis_revision_2026_11_09/completed_audit'):
        copy_tree(name)
    for name in ('Dockerfile','compose.yaml','pyproject.toml','requirements-lock.txt','.env.example','.dockerignore','.gitignore','.gitattributes'):
        shutil.copy2(ROOT/name,STAGE/name)
    # Keep guides as dated history; the entrypoint below describes this package.
    for name in ('README.md','README_HUONG_DAN_SU_DUNG.md'):
        target=STAGE/'docs/history'/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,target)
    for name in ('LIVE.json','PLATFORM_LINUX.json','RESTART.json','regression.xml','UI_FIX.xml',
                 'UI_FIXED_LIGHT.png','platform_cases.npz'):
        path=ROOT/'outputs/backend_acceptance'/name
        if path.exists():
            target=STAGE/'outputs/backend_acceptance'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
    # Evidence receipts for all six cells, without the 207 training-model inventory.
    for dataset in ('EMBER2018','EMBER2024'):
        for seed in (17,29,43):
            relative=Path('outputs/jstis_revision_2026_11_09/attacks_v2')/dataset/f'seed_{seed}'
            for name in ('protocol.lock.json','static_attempts.json','asr_only.json','vmc_aware.json','ATTACKS_LOCKED.json'):
                target=STAGE/relative/name;target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(ROOT/relative/name,target)
    compose=(STAGE/'compose.yaml').read_text(encoding='utf8').replace('project-dashboard:latest','xsentinel-teacher-review:20261122')
    write('compose.yaml',compose)
    write('README.md',README)
    write('BAT_DAU.ps1',START_PS)
    write('bat_dau.sh',START_SH)
    write('data/README_GOI_NOP.md','Gói chỉ chứa metadata chia tập primary. Không chứa corpus PE hoặc toàn bộ mảng train/final. Demo dùng vector được kiểm hash trong bundle.\n')
    write('KIEM_TRA_GOI.py',VERIFY)
    # Never place the actual local database password in the handoff.
    env=ROOT/'.env';password=None
    if env.exists():
        for line in env.read_text(encoding='utf8').splitlines():
            if line.startswith('POSTGRES_PASSWORD='):password=line.split('=',1)[1].strip().strip('"\'')
    inventory=[]
    for p in sorted(STAGE.rglob('*')):
        if not p.is_file():continue
        rel=p.relative_to(STAGE).as_posix()
        if p.name in {'.env','secrets.toml'} or any(part in SKIP for part in p.relative_to(STAGE).parts):
            raise ValueError('Disallowed handoff file: '+rel)
        if password and len(password)>=8 and p.suffix.lower() in {'.md','.py','.json','.yaml','.yml','.toml','.txt','.ps1','.sh'}:
            if password in p.read_text(encoding='utf8',errors='ignore'):
                raise ValueError('Local credential detected in '+rel)
        inventory.append({'path':rel,'bytes':p.stat().st_size,'sha256':digest(p)})
    receipt={'package':NAME,'scope':'current locally verified M3 research/demo; not remote V3 rewrite',
        'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'worktree_status':subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).splitlines(),
        'primary_bundles':108,'fresh_profiles':48,'contains_training_corpus':False,
        'contains_local_database':False,'files':inventory}
    write('PACKAGE_MANIFEST.json',json.dumps(receipt,ensure_ascii=False,indent=2))
    archive=DEST/(NAME+'.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for p in sorted(STAGE.rglob('*')):
            if p.is_file():z.write(p,NAME+'/'+p.relative_to(STAGE).as_posix())
    sha=digest(archive)
    (DEST/(NAME+'.zip.sha256')).write_text(sha+'  '+archive.name+'\n',encoding='ascii')
    print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,'files':len(inventory)+1,'sha256':sha}),flush=True)


README = r'''# X-SENTINEL — Gói hệ thống để thầy đánh giá, 22/11/2026

Đây là snapshot hệ thống nghiên cứu đã kiểm chứng cục bộ: LightGBM/TreeSHAP,
Streamlit, FastAPI và PostgreSQL; hỗ trợ EMBER2018/V2 và EMBER2024/V3.
Gói lấy bản M3/UI hiện tại của nhóm, không phải bản V3 viết lại trên GitHub.
Không cần train lại để dùng demo hoặc phân tích vector/PE tĩnh.

## 1. Chạy nhanh

Cần Docker Desktop/Engine đang chạy, Docker Compose và Internet để build lần đầu.
Giải nén toàn bộ, mở terminal trong thư mục có compose.yaml.

Windows PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File .\BAT_DAU.ps1
```
Linux/Kali:
```bash
bash bat_dau.sh
```
Script tự tạo mật khẩu ngẫu nhiên trong .env trên máy chạy nếu chưa có; mật khẩu
của nhóm không nằm trong gói. Gói dùng project/image riêng và database mới,
không có sẵn lịch sử phân tích của nhóm. Cổng 8000/8501 cần chưa bị ứng dụng khác dùng.
Lần build đầu có thể mất nhiều phút; không cần cài Python trên host nếu dùng Docker.

Web: http://localhost:8501 — API docs: http://localhost:8000/docs

Chạy thủ công nếu không muốn dùng script: copy .env.example thành .env, thay
POSTGRES_PASSWORD bằng chuỗi hex riêng, rồi chạy:
```bash
docker compose -p xsentinel_teacher_20261122 up -d --build --wait --wait-timeout 120
docker compose -p xsentinel_teacher_20261122 ps -a
```
Dừng nhưng giữ lịch sử: `docker compose -p xsentinel_teacher_20261122 down`.
Không thêm `-v` nếu muốn giữ dữ liệu PostgreSQL.

## 2. Luồng để thầy xem và nhận xét

1. Phân tích → chọn dataset, đợt M3 fresh-data và Reduced/Full.
2. Chọn Dùng mẫu demo. Có reference lành, malware gốc, vector có trigger;
   FP/missed attack là ví dụ minh họa khi profile có trường hợp tương ứng.
   Demo chỉ là vector, không thực thi malware. Xem hai quyết định riêng:
   phân loại mã độc và cảnh báo nghi ngờ trigger.
3. Phân tích và lưu → đọc SHAP/ba view, xem ngưỡng cố định và xuất PDF.
4. Lịch sử → mở lại bản ghi vừa lưu; database mới ban đầu trống là bình thường.
5. Nghiên cứu → xem ASR, recall/FPR, variation giữa seed và count/n/CI từng profile.
6. Cài đặt → thử sáng/tối và phần Giới thiệu đã đồng bộ catalog API.

## 3. Nội dung gói

- src/, dashboard/, database/, scripts/, tests/, configs/: mã nguồn và cấu hình.
- outputs/primary/: 54 cấu hình primary cũ, 108 bundle Reduced/Full.
- outputs/releases/jstis-m3-v1/: 48 bundle mới, manifest/hash, model đã train,
  reference, raw-kNN state, demo và kết quả đã khóa.
- outputs/jstis_revision_2026_11_09/followup/: kết quả/cached scores thí nghiệm,
  số đếm/CI và tổng hợp; giữ cả cấu hình không đạt confirmation.
- outputs/backend_acceptance/: bằng chứng kiểm thử tại máy nhóm, không phải
  xác nhận đã chạy thành công trên máy thầy. Không chứa DB dump hoặc mật khẩu.
- docs/reviews/BACKEND_M3_IMPLEMENTATION_2026_11_22.md: thay đổi và mức kiểm chứng.
- PACKAGE_MANIFEST.json và KIEM_TRA_GOI.py: kiểm SHA256 từng file sau giải nén.
  Các tài liệu cũ trong docs/ và docs/history/ là ghi nhận theo ngày, không thay
  thế README này hoặc bản tổng kết M3 mới.

## 4. Phạm vi nghiên cứu và giới hạn cần đánh giá

M3 mới gồm 36 static + 12 adaptive, 40/48 đạt confirmation. Các trường hợp
VMC-aware vượt qua detector vẫn được giữ; gói không chứng minh phòng thủ phổ quát.
Behavioral là import/export tĩnh, không phải log hành vi chạy file.
Không có kiểm chứng malware sau gắn trigger vẫn giữ chức năng thực thi.
FPR tại calibration không bảo đảm FPR tương lai; không đổi ngưỡng theo final.
Macro theo seed/cell không được gộp thành các mẫu độc lập. M5 không thuộc bộ
năm phương pháp của release M3 mới. Giao diện là demo nghiên cứu, không phải
dịch vụ production có đăng nhập/phân quyền hoàn chỉnh.

Gói không chứa corpus PE gốc, toàn bộ mảng train/final, hoặc cả 207 candidate
fits. Vì vậy chạy lại training/export từ đầu cần dữ liệu riêng; chỉ chạy demo,
đọc cache, inference và kiểm parity pack thì không cần corpus. Không kèm Docker
image tar: máy nhận cần build/pull dependencies từ Internet.

## 5. Kiểm tra và kiểm thử tùy chọn

Python 3.11/3.12 có sẵn thì chạy `python KIEM_TRA_GOI.py` ngay sau giải nén,
trước khi tạo .env. SHA256 ZIP nằm trong file .zip.sha256 cạnh ZIP được bàn giao.

Kiểm parity trên image Linux sau khi hệ thống chạy:
```bash
docker compose -p xsentinel_teacher_20261122 cp outputs/backend_acceptance/platform_cases.npz backend:/tmp/platform_cases.npz
docker compose -p xsentinel_teacher_20261122 exec -T backend python scripts/verify_jstis_platform.py check --cases /tmp/platform_cases.npz --output /tmp/parity.json
```
Đây là mẫu coverage/boundary của cả 48 profile; không phải replay toàn bộ final.
Kết quả tại máy nhóm: 33.900 so sánh điểm batch + 1.920 kiểm tra vector đơn, cờ
strict-threshold khớp; 39 regression tests và 23 UI-related tests passed.
10 demo jobs từng được dùng kiểm API→DB→history/PDF tại máy nhóm, nhưng các job
đó không được chép vào database mới của gói nộp.
'''

START_PS = '''$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.env')) {
    $teacherReviewBytes = New-Object byte[] 24
    $teacherReviewRng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $teacherReviewRng.GetBytes($teacherReviewBytes)
    $teacherReviewRng.Dispose()
    $teacherReviewPassword = -join ($teacherReviewBytes | ForEach-Object { $_.ToString('x2') })
    [System.IO.File]::WriteAllText((Join-Path $PSScriptRoot '.env'), "POSTGRES_PASSWORD=$teacherReviewPassword`n")
}
docker compose -p xsentinel_teacher_20261122 up -d --build --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Docker startup failed. Check Docker Desktop and ports 8000/8501.' }
Write-Host 'Web: http://localhost:8501 | API: http://localhost:8000/docs'
'''

START_SH = '''#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [ ! -f .env ]; then
    (umask 077; printf 'POSTGRES_PASSWORD=%s\\n' "$(od -An -N24 -tx1 /dev/urandom | tr -d ' \\n')" > .env)
fi
docker compose -p xsentinel_teacher_20261122 up -d --build --wait --wait-timeout 120
printf 'Web: http://localhost:8501 | API: http://localhost:8000/docs\\n'
'''

VERIFY = '''"""Verify the shipped snapshot with Python standard library only."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'PACKAGE_MANIFEST.json').read_text(encoding='utf8'))
for item in manifest['files']:
    p=(root/item['path']).resolve()
    if not p.is_relative_to(root):raise ValueError('Invalid path')
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    if p.stat().st_size!=item['bytes'] or h.hexdigest()!=item['sha256']:
        raise ValueError('Changed/missing file: '+item['path'])
print('PACKAGE_FILES_VERIFIED',len(manifest['files']))
'''


if __name__=='__main__':main()
