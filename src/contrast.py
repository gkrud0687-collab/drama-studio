"""12-1 기본 테마 명도 대비 점검 (읽기 전용). '글자 대비 높이기'는 v1.79부터 기본 켜짐 (2026-12-04 작가 승인).

WCAG 2.x 상대 휘도 공식으로 화면에 실제로 쓰는 색 조합의 대비를 계산한다.
색을 자동으로 바꾸지 않는다: 12-1 확정 문서가 '필요 시 사용자 승인 후 보완'으로 정했기 때문이다.
네트워크·외부 파일 접근 없음.
"""
from ui_theme import palette, load_tokens, STATUS, THEME_NAMES, _mix

SEL_TEXT = '#3C3B30'                 # ui_theme.stylesheet 의 버튼/선택 글자색과 같은 값
LEVELS = {'text': 4.5, 'large': 3.0, 'ui': 3.0}   # 일반 글자 / 큰·굵은 글자 / 테두리 같은 화면 요소
LEVEL_NAMES = {'text': '일반 글자 4.5:1', 'large': '큰·굵은 글자 3:1', 'ui': '테두리·구분선 3:1'}


def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_):
    h = hex_.lstrip('#')
    if len(h) != 6: raise ValueError(hex_)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def ratio(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def reach(fg, toward, bgs, need):
    """fg 를 toward 쪽으로 조금씩 섞어 모든 bgs 와 need 이상이 되는 첫 색. 못 맞추면 toward."""
    for i in range(0, 101, 2):
        c = _mix(fg, toward, i / 100)
        if all(ratio(c, b) >= need for b in bgs): return c
    return toward


def derived(p, strong=False):
    """테마 기본색(승인값)에서 계산해 쓰는 보조 색. strong=True 는 '글자 대비 높이기'(기본 꺼짐).
    승인된 5개 기본색(배경·패널·메인·서브·글자)은 어느 경우에도 바꾸지 않는다."""
    d = {'border': _mix(p['surface'], p['text'], 0.16), 'muted': _mix(p['surface'], p['text'], 0.55),
         'hover': _mix(p['surface'], p['primary'], 0.35), 'sel_text': SEL_TEXT, 'badge_text': SEL_TEXT, 'danger': STATUS['error']}
    if strong:
        d['muted'] = reach(d['muted'], p['text'], (p['surface'], p['bg']), LEVELS['text'])
        d['danger'] = reach(STATUS['error'], p['text'], (p['surface'], p['bg']), LEVELS['text'])
        d['border'] = reach(d['border'], p['text'], (p['surface'],), LEVELS['ui'])
        d['hover'] = reach(d['hover'], p['surface'], (p['text'],), LEVELS['text'])
        d['badge_text'] = reach(SEL_TEXT, '#000000', (p['secondary'],), LEVELS['text'])
        d['sel_text'] = reach(SEL_TEXT, '#000000', (p['primary'],), LEVELS['text'])
    return d


def pairs(p, strong=False):
    """(이름, 글자/앞색, 배경색, 기준) — ui_theme.stylesheet 가 실제로 쓰는 조합."""
    d = derived(p, strong)
    return [
        ('기본 글자 · 전체 배경', p['text'], p['bg'], 'text'),
        ('기본 글자 · 문서/패널', p['text'], p['surface'], 'text'),
        ('주요 단추 글자 · 메인 포인트', d['sel_text'], p['primary'], 'text'),
        ('태그 글자 · 서브 포인트', d['badge_text'], p['secondary'], 'text'),
        ('선택 항목 글자 · 선택 배경', p['text'], d['hover'], 'text'),
        ('보조 글자(작은 안내) · 패널', d['muted'], p['surface'], 'text'),
        ('보조 글자(작은 안내) · 전체 배경', d['muted'], p['bg'], 'text'),
        ('삭제 단추 글자 · 패널', d['danger'], p['surface'], 'text'),
        ('메인 포인트 · 패널 (선택 표시)', p['primary'], p['surface'], 'ui'),
        ('서브 포인트 · 패널 (탭 밑줄)', p['secondary'], p['surface'], 'ui'),
        ('테두리 · 패널', d['border'], p['surface'], 'ui'),
    ]


def check(theme='butter_olive', mode='light', strong=False):
    out = []
    for name, fg, bg, lvl in pairs(palette(theme, mode), strong):
        r = ratio(fg, bg)
        out.append({'name': name, 'fg': fg.upper(), 'bg': bg.upper(), 'ratio': r, 'level': lvl, 'need': LEVELS[lvl], 'ok': r >= LEVELS[lvl]})
    return out


def check_all(strong=False):
    t = load_tokens()['themes']
    return {(th, m): check(th, m, strong) for th in THEME_NAMES if th in t for m in ('light', 'dark')}


def summary(rows):
    bad = [r for r in rows if not r['ok']]
    return f"{len(rows)}개 조합 중 {len(rows) - len(bad)}개 기준 충족" + (f", {len(bad)}개 미달" if bad else '')
