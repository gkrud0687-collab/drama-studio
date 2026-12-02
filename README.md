# 드라마 집필실 (개발 저장소, 비공개)

Windows 독립형 대본 편집기. **개발 버전 — 가상 데이터 전용, 실제 원고 사용·배포 금지 (최종 보안 검증 전).**
이 저장소에는 프로그램 소스·UI 에셋·시험 코드만 있으며 창작 원고는 없습니다.

- `src/` 소스와 시험 (`python app_main.py`, 시험: `cd src && python -m unittest discover`)
- `build_tools/` PyInstaller 설정, Windows 빌드 스크립트
- `.github/workflows/windows-build.yml` Windows 자동 시험·빌드·자체 점검 (결과는 Actions 아티팩트)
