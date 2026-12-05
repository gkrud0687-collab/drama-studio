"""단축키 배정 (12-15 (24)(25)(26)). 원문: "단축키 예시는 최종 배정 아님" — 아래 기본값은 후보이고 사용자가 바꿀 수 있다."""
ACTIONS = (('save', '저장', 'Ctrl+S'), ('focus', '집중 집필 모드', 'F11'), ('find', '찾기', 'Ctrl+F'), ('replace', '찾기·바꾸기', 'Ctrl+H'),
           ('detail', '왼쪽 회차·씬 패널 접기·펼치기', 'Ctrl+['), ('reference', '오른쪽 참고 패널 접기·펼치기', 'Ctrl+]'),
           ('memo', '빠른 메모', 'Ctrl+M'), ('notices', '알림 기록', 'Ctrl+Shift+N'), ('help', '도움말', 'F1'),
           ('tab_next', '다음 작품 탭', 'Ctrl+Tab'), ('tab_prev', '이전 작품 탭', 'Ctrl+Shift+Tab'), ('tab_close', '작품 탭 닫기', 'Ctrl+W'),
           ('nav_back', '이전 화면', 'Alt+Left'), ('nav_fwd', '다음 화면', 'Alt+Right'), ('cover', '화면 가리기', 'Ctrl+Shift+L'))
DEFAULTS = {k: d for k, _n, d in ACTIONS}
NAMES = {k: n for k, n, _d in ACTIONS}
RESERVED = {'Ctrl+Z': '실행 취소', 'Ctrl+Y': '다시 실행', 'Ctrl+C': '복사', 'Ctrl+V': '붙여넣기', 'Ctrl+X': '잘라내기', 'Ctrl+A': '전체 선택',
            'Return': '다음 블록', 'Enter': '다음 블록', 'Shift+Return': '줄바꿈', 'Tab': '자동완성', 'Esc': '자동완성 닫기', 'Alt+F4': '창 닫기'}


def effective(user):
    out = dict(DEFAULTS)
    for k, v in (user or {}).items():
        if k in out and isinstance(v, str): out[k] = v
    return out


def conflicts(mapping):
    """[(동작, 겹치는 대상 이름)] — 빈 배정은 '사용 안 함'으로 보고 검사하지 않는다."""
    out = []; seen = {}
    for k, seq in mapping.items():
        if not seq: continue
        if seq in RESERVED: out.append((k, f'편집 기본 키({RESERVED[seq]})'))
        if seq in seen: out.append((k, NAMES[seen[seq]]))
        else: seen[seq] = k
    return out
