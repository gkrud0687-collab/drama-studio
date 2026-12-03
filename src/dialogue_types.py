"""대사 유형 (04-2·3-6: 작가가 블록마다 직접 지정). 자동 판별·추천 없음.

block_extra.style 칸에 유형 키만 저장한다. 원고 글자(body)는 바꾸지 않는다.
"""
DTYPES = (('', '일반'), ('mono', '독백'), ('narr', '내레이션'), ('phone', '전화'), ('os', 'O.S.'), ('vo', 'V.O.'),
          ('text', '문자'), ('broadcast', '방송'), ('flash', '회상'), ('imagine', '상상'), ('simul', '동시'),
          ('foreign', '외국어'), ('etc', '기타'))
NAMES = dict(DTYPES)


def valid(key):
    return key in NAMES


def mark(key):
    """화자 이름 뒤에 붙는 표시. 일반은 표시 없음."""
    return f' ({NAMES[key]})' if key and key in NAMES else ''


def clean(style):
    """저장된 style 값 → 유형 키 (모르는 값은 일반으로 보여 주되 저장값은 건드리지 않음)."""
    return style if style in NAMES else ''
