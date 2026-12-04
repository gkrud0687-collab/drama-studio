"""3-7 관계도 출력: 관계 목록(XLSX·PDF 표). 사용자가 고른 파일에만 쓴다. 네트워크 없음.

비밀 관계(비밀 표시, 실제/위장 관계)는 기본으로 빼고, 작가가 '포함'을 고를 때만 넣는다.
"""
from relmap import REL_TYPES, STATES, TRUTH
import address_export

HEAD = ('인물 A', '방향', '인물 B', '대분류', '세부 유형', '라벨', '상태', '공개 여부', '설명', '감정', '친밀도', '신뢰',
        '시작', '종료', '사건', '공개 시점', '관련 회차', '관련 씬', '메모')
WIDTHS = (14, 6, 14, 10, 12, 14, 8, 10, 30, 14, 7, 7, 12, 12, 20, 14, 18, 24, 30)


def is_secret(e):
    return bool(e.get('secret')) or e.get('truth') in ('actual', 'disguise')


def pick(edges, include_secret=False, only=None):
    """출력할 관계선. only: 보이는 선 id 집합(보기 필터 적용 시)."""
    return [e for e in edges if (include_secret or not is_secret(e)) and (only is None or e['id'] in only)]


def rows(edges, names, ep_titles=None, scene_titles=None):
    ep_titles = ep_titles or {}; scene_titles = scene_titles or {}
    out = []
    for e in edges:
        arrow = '↔' if e.get('mutual') else ('←' if e.get('reverse') else '→')
        out.append((names.get(e['a'], '(삭제된 인물)'), arrow, names.get(e['b'], '(삭제된 인물)'), e.get('rtype', ''), e.get('rsub', ''), e.get('label', ''),
                    dict(STATES)[e.get('state', 'confirmed')], dict(TRUTH)[e.get('truth', 'public')], e.get('desc', ''), e.get('emotion', ''),
                    '' if e.get('intimacy') is None else e['intimacy'], '' if e.get('trust') is None else e['trust'],
                    e.get('start', ''), e.get('end', ''), e.get('event', ''), e.get('reveal', ''),
                    ', '.join(ep_titles.get(x, '(삭제된 회차)') for x in e.get('episodes') or []),
                    ', '.join(scene_titles.get(x, '(삭제된 씬)') for x in e.get('scenes') or []), e.get('memo', '')))
    return sorted(out, key=lambda r: (r[0], r[2]))


def xlsx_bytes(rs, title='관계 목록'):
    return address_export.xlsx_bytes(rs, title, head=HEAD, widths=WIDTHS)


def html(rs, title):
    return address_export.html_table(rs, title, head=HEAD, footer='작가가 직접 입력한 관계만 담았습니다. 비밀 관계는 포함을 고른 경우에만 들어갑니다.')
