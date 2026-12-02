# 드라마 집필실 Windows 빌드 스크립트 (v1.42)
# 상태: Linux에서 작성됨. Windows에서 아직 실행해 본 적 없음 (미검증).
# 사용법 (PowerShell, 관리자 권한 불필요):
#   1) Python 3.13 x64 를 python.org 공식 설치본으로 설치 ("Add python.exe to PATH" 체크)
#   2) 이 폴더(build_tools)에서:  powershell -ExecutionPolicy Bypass -File .\build_windows.ps1
# 결과: ..\dist\DramaStudio\DramaStudio.exe  (무설치 폴더형)
# 주의: 이 스크립트는 개발 전용 가상환경(.venv-build)에만 패키지를 설치합니다.
#       실제 원고 폴더는 사용하지 않습니다. 빌드 중 인터넷은 PyPI 패키지 다운로드에만 사용됩니다.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = 'py'
& $py -3.13 --version
if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 x64 가 필요합니다.' }
if (-not (Test-Path .venv-build)) { & $py -3.13 -m venv .venv-build }
$vpy = Join-Path $PSScriptRoot '.venv-build\Scripts\python.exe'
& $vpy -m pip install --upgrade pip
& $vpy -m pip install -r requirements-build.txt
& $vpy -m pip freeze | Out-File -Encoding utf8 ..\dist_pip_freeze_windows.txt

# 1) 단위·통합 시험 (가상 데이터, Qt offscreen)
$env:QT_QPA_PLATFORM = 'offscreen'
Push-Location ..\src
& $vpy -m unittest discover -v 2>&1 | Tee-Object -FilePath ..\windows_test_log.txt
$testExit = $LASTEXITCODE
Pop-Location
Remove-Item Env:\QT_QPA_PLATFORM
if ($testExit -ne 0) { Write-Warning '자동 시험 실패 — windows_test_log.txt 를 개발자에게 전달하세요. 빌드는 계속 진행하지만 배포 금지.' }

# 2) 무설치 폴더형 빌드
& $vpy -m PyInstaller --clean --noconfirm --distpath ..\dist --workpath ..\build drama_studio.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller 빌드 실패' }

# 3) 빌드 결과 자체 점검 (가상 데이터, 임시 폴더, 네트워크 없음)
$report = Join-Path (Resolve-Path ..) 'windows_selfcheck.txt'
$p = Start-Process -FilePath ..\dist\DramaStudio\DramaStudio.exe -ArgumentList @('--selfcheck', "`"$report`"") -Wait -PassThru
Get-Content $report
Write-Host "selfcheck exit code: $($p.ExitCode)"

# 4) 번들 파일 해시 목록
Get-ChildItem -Recurse -File ..\dist\DramaStudio | Get-FileHash -Algorithm SHA256 |
  ForEach-Object { "{0}  {1}" -f $_.Hash, ($_.Path.Substring((Resolve-Path ..\dist).Path.Length + 1)) } |
  Out-File -Encoding utf8 ..\dist_sha256_windows.txt
Write-Host '완료: windows_test_log.txt, windows_selfcheck.txt, dist_sha256_windows.txt 를 개발자에게 전달하세요 (원고 내용 없음).'
