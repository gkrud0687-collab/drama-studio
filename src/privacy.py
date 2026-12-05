"""2-1 제목·표지 숨김 모드 · 11 '화면 숨김은 암호화 아님' (v1.95).

옆 사람이 화면을 볼 때 작품 제목·표지·소개가 보이지 않게 **화면 표시만** 바꾼다. 작품 파일·제목은 바뀌지 않고, 암호화도 아니다.
숨긴 이름은 작품 ID 앞 4자리로 만들어 작품끼리 구분만 되게 한다(제목을 짐작할 수 없음)."""

HIDDEN_FIELDS = ('subtitle', 'english_title', 'former_titles', 'author', 'coauthors', 'introduction', 'logline', 'tags')


def hidden_title(id):
    return f'숨긴 작품 {str(id)[:4].upper()}'


def mask_row(r):
    """홈 목록 한 줄의 표시용 사본. 원본 r은 그대로."""
    d = dict(r); d['title'] = hidden_title(r.get('id', '')); d['cover'] = 'auto:1'; d['cover_png'] = None; d['author'] = ''
    d['introduction'] = ''
    if isinstance(r.get('search'), dict):
        s = dict(r['search'])
        for k in HIDDEN_FIELDS:
            if k in s: s[k] = [] if isinstance(s[k], list) else ''
        d['search'] = s
    return d
