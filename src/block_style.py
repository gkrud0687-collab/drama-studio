"""04-2/12-7 블록별 서식(이 PC 화면 표시 전용): 블록 종류별 들여쓰기·정렬·위 간격·글자 크기 차이·굵게·기울임.

원고 글자·작품 파일에는 저장하지 않는다(device.json에 숫자·키·참거짓만). 출력(PDF/DOCX)에는 영향 없음."""
KINDS = (('action', '지문'), ('dialogue', '대사'), ('parenthetical', '괄호 지문'), ('transition', '전환'), ('other', '기타'), ('speaker', '화자 입력'))
ALIGNS = (('left', '왼쪽'), ('center', '가운데'), ('right', '오른쪽'))
LIMITS = {'indent': (0, 400), 'space': (0, 40), 'size': (-4, 8)}
DEFAULT = {
    'action': {'indent': 0, 'align': 'left', 'space': 6, 'size': 0, 'bold': False, 'italic': False},
    'dialogue': {'indent': 150, 'align': 'left', 'space': 6, 'size': 0, 'bold': False, 'italic': False},
    'parenthetical': {'indent': 174, 'align': 'left', 'space': 6, 'size': 0, 'bold': False, 'italic': False},
    'transition': {'indent': 0, 'align': 'right', 'space': 6, 'size': 0, 'bold': False, 'italic': False},
    'other': {'indent': 0, 'align': 'left', 'space': 6, 'size': 0, 'bold': False, 'italic': False},
    'speaker': {'indent': 0, 'align': 'left', 'space': 6, 'size': 0, 'bold': False, 'italic': False},
}


def _int(v, lo, hi, d):
    if isinstance(v, bool) or not isinstance(v, (int, float)): return d
    return max(lo, min(hi, int(v)))


def clean(raw):
    """알 수 없는 종류·키·값은 버리고 기본값으로 채운 완전한 dict를 돌려준다."""
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for k, _ in KINDS:
        src = raw.get(k) if isinstance(raw.get(k), dict) else {}
        d = DEFAULT[k]; e = {}
        for f, (lo, hi) in LIMITS.items(): e[f] = _int(src.get(f), lo, hi, d[f])
        e['align'] = src.get('align') if src.get('align') in dict(ALIGNS) else d['align']
        for f in ('bold', 'italic'): e[f] = src.get(f) if isinstance(src.get(f), bool) else d[f]
        out[k] = e
    return out


def changed(style):
    """기본값과 다른 종류만 (저장용·표시용)."""
    s = clean(style)
    return {k: v for k, v in s.items() if v != DEFAULT[k]}


def describe(entry):
    a = dict(ALIGNS)[entry['align']]
    bits = [f"들여쓰기 {entry['indent']}", a, f"위 간격 {entry['space']}"]
    if entry['size']: bits.append(f"글자 {entry['size']:+d}pt")
    if entry['bold']: bits.append('굵게')
    if entry['italic']: bits.append('기울임')
    return ' · '.join(bits)
