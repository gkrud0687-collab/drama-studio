"""이름 모음집 보기·검색·필터·정렬·출력 (3-10, 12-10, v1.95). 화면과 분리된 계산만 — 통신·AI 없음.

* 검색: 이름·별칭·뜻·한자·영문·작품·역할·태그·메모·이전 이름. 공백 무시, 초성, 여러 낱말(모두 포함), '정확히'(항목 전체가 같음).
* 필터: 작품·장르·성별·역할·상태·중복·즐겨찾기·태그. 정렬: 이름·작품·역할·등록일·수정일·최초 사용일(빈 값은 아래).
* 출력: 작가가 고른 항목만 CSV(UTF-8 BOM)·TXT·XLSX로. 메모는 기본 제외.
"""
import csv, io
from characters import norm, initial, CHO
from namebook import FIELDS, LABELS

VIEWS = (('dict', '이름 사전'), ('card', '카드'), ('table', '표'))
SORTS = (('name', '이름'), ('work', '작품'), ('role_major', '역할'), ('created', '등록일'), ('modified', '수정일'), ('first_used', '최초 사용일'))
TABLE_DEFAULT = ['name', 'status', 'work', 'role_major', 'gender', 'meaning', 'tags']
TABLE_CHOICES = [k for k in FIELDS if k != 'image']
EXPORT_DEFAULT = ['name', 'meaning', 'hanja', 'english', 'gender', 'role_major', 'work', 'status', 'tags']
SEARCH_KEYS = ('name', 'display', 'nickname', 'short', 'pseudonym', 'meaning', 'hanja', 'english', 'work', 'role_major', 'role_minor', 'memo')


def _hay(r):
    return [r.get(k) or '' for k in SEARCH_KEYS] + list(r.get('tags') or []) + list(r.get('former_names') or [])


def _word_hit(q, h, exact):
    if exact: return norm(h) == q
    if q in norm(h): return True
    return all(c in CHO for c in q) and q in initial(h).replace(' ', '')


def search(rows, query, exact=False):
    words = [norm(w) for w in (query or '').split() if norm(w)]
    if not words: return list(rows)
    return [r for r in rows if all(any(_word_hit(w, h, exact) for h in _hay(r) if h) for w in words)]


def options(rows, key):
    """필터 고르기 목록(값이 있는 것만, 가나다순)."""
    vals = set()
    for r in rows:
        v = r.get(key)
        if isinstance(v, list): vals.update(x for x in v if x)
        elif v: vals.add(v)
    return sorted(vals, key=norm)


def filter_rows(rows, *, state='', dup=False, gender='', role='', work='', genre='', tag='', favorite=False, days=0, now=None):
    out = []; cut = None
    if days:
        from datetime import datetime, timedelta, timezone
        cut = ((now or datetime.now(timezone.utc)) - timedelta(days=days)).isoformat(timespec='seconds')
    for r in rows:
        if cut and (r.get('modified') or '') < cut: continue
        if state and r['status'] != state: continue
        if dup and not r.get('duplicate'): continue
        if favorite and not r.get('favorite'): continue
        if gender and r.get('gender') != gender: continue
        if role and role not in (r.get('role_major'), r.get('role_minor')): continue
        if work and r.get('work') != work: continue
        if genre and r.get('genre') != genre: continue
        if tag and tag not in (r.get('tags') or []): continue
        out.append(r)
    return out


def text_key(s):
    """가나다(한글) → 영문 → 기타 순 (12-10 인덱스 순서와 같게)."""
    n = norm(str(s)); c = n[:1]
    return (0 if '가' <= c <= '힣' or 'ㄱ' <= c <= 'ㅎ' else 1 if 'a' <= c <= 'z' else 2, n)


def sort_rows(rows, key='name', desc=False):
    """빈 값은 오름·내림 모두 맨 아래. 같으면 이름순."""
    if key not in dict(SORTS): key = 'name'
    full = [r for r in rows if r.get(key)]; empty = [r for r in rows if not r.get(key)]
    full.sort(key=lambda r: (text_key(r[key]), text_key(r['name'])), reverse=desc)
    empty.sort(key=lambda r: text_key(r['name']))
    return full + empty


def cell(r, k):
    v = r.get(k, '')
    if isinstance(v, list): return ', '.join(v)
    if isinstance(v, bool): return '예' if v else ''
    if k in ('created', 'modified'): return (v or '')[:10]
    return v or ''


def clean_cols(cols, default=TABLE_DEFAULT):
    out = [c for c in dict.fromkeys(cols or []) if c in TABLE_CHOICES]
    if 'name' not in out: out = ['name'] + out
    return out[:len(TABLE_CHOICES)] if len(out) > 1 else list(default)


def export_bytes(rows, fields, fmt):
    fields = [f for f in fields if f in FIELDS and f != 'image'] or ['name']
    head = [LABELS[f] for f in fields]; data = [[cell(r, f) for f in fields] for r in rows]
    if fmt == 'csv':
        s = io.StringIO(); w = csv.writer(s, lineterminator='\r\n'); w.writerow(head); w.writerows(data)
        return '﻿'.encode('utf-8') + s.getvalue().encode('utf-8')
    if fmt == 'txt':
        lines = []
        for row in data:
            lines.append(row[0]); lines += [f'  {h}: {v}' for h, v in zip(head[1:], row[1:]) if v]; lines.append('')
        return '\n'.join(lines).encode('utf-8')
    if fmt == 'xlsx':
        from address_export import xlsx_bytes
        return xlsx_bytes(data, title='이름 모음집', head=head, widths=tuple(30 if f in ('memo', 'meaning') else 16 for f in fields))
    if fmt in ('pdf', 'docx'):
        import dataexport as dx
        secs = [{'title': row[0], 'rows': [(h, v) for h, v in zip(head[1:], row[1:]) if v], 'image': None} for row in data]
        return (dx.pdf_bytes if fmt == 'pdf' else dx.docx_bytes)('이름 모음집', secs)
    raise ValueError('format')


# ====================================================================== CSV 가져오기 (03-10)
MAX_IMPORT_BYTES = 1024 * 1024
MAX_IMPORT_ROWS = 2000
IMPORT_FIELDS = [k for k in FIELDS if k not in ('image', 'created', 'modified')]
_LABEL_TO_KEY = {LABELS[k]: k for k in IMPORT_FIELDS}


def parse_csv(raw):
    """이름 모음집 CSV(첫 줄은 항목 이름) → (항목 dict 목록, 건너뛴 줄 수). 이 프로그램이 내보낸 CSV 모양을 그대로 읽는다.

    UTF-8(BOM 있어도 됨)이 아니면 Windows 한글 CSV(CP949)로 다시 읽는다. 이름이 빈 줄·알 수 없는 항목은 건너뛴다.
    표 프로그램이 수식 방지로 붙인 앞의 작은따옴표는 뗀다. 크기·줄 수 한도를 넘으면 ValueError."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) > MAX_IMPORT_BYTES: raise ValueError('file too large')
    try: text = bytes(raw).decode('utf-8-sig')
    except UnicodeDecodeError:
        try: text = bytes(raw).decode('cp949')
        except UnicodeDecodeError: raise ValueError('unreadable encoding')
    rows = list(csv.reader(io.StringIO(text)))
    if not rows: raise ValueError('empty file')
    head = [h.strip() for h in rows[0]]; cols = {i: _LABEL_TO_KEY[h] for i, h in enumerate(head) if h in _LABEL_TO_KEY}
    if 'name' not in cols.values(): raise ValueError('name column required')
    if len(rows) - 1 > MAX_IMPORT_ROWS: raise ValueError('too many rows')
    out, skipped = [], 0
    for r in rows[1:]:
        if not any(c.strip() for c in r): continue
        e = {}
        for i, k in cols.items():
            v = (r[i] if i < len(r) else '').strip()
            if len(v) > 1 and v[0] == "'" and v[1] in '=+-@': v = v[1:]
            if k in ('former_names', 'tags'): e[k] = [x.strip() for x in v.split(',') if x.strip()]
            elif k == 'favorite': e[k] = v in ('예', 'Y', 'y', 'TRUE', 'true', '1', '★')
            else: e[k] = v[:2000]
        if not (e.get('name') or '').strip(): skipped += 1; continue
        e['name'] = e['name'][:200]
        if e.get('status') not in STATES_OK: e['status'] = '미사용'
        out.append(e)
    return out, skipped


from namebook import STATES as _STATES
STATES_OK = _STATES[:5]
