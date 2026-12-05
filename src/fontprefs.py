"""12-3 글꼴(B안 에디토리얼 혼합형): 메뉴·단추·목록은 Pretendard, 큰 제목·작품 제목은 마루부리, 대본 편집기는 작가 선택.

* 글꼴 파일을 프로그램에 넣거나 내려받지 않는다(배포 라이선스 미검증). 이 PC에 설치된 글꼴만 쓴다.
* 고른 글꼴이 없으면(다른 PC로 설정을 옮긴 경우 등) 기본 후보 순서로 돌아간다. 원고·출력 서식은 바꾸지 않는다.
* 기기 설정에는 글꼴 이름만 남긴다(작품 글자 없음)."""

UI_DEFAULTS = ('Pretendard', 'Pretendard Variable', 'Malgun Gothic', '맑은 고딕', 'Noto Sans CJK KR', 'Noto Sans KR', 'Apple SD Gothic Neo')
TITLE_DEFAULTS = ('MaruBuri', '마루부리', 'MaruBuri Regular', 'MaruBuriOTF')
LETTER_SPACING = (90, 95, 100, 105, 110, 115, 120)        # 편집기 자간(%) — 표시 전용
MAX_NAME = 64


def clean_name(v):
    return v if isinstance(v, str) and len(v) <= MAX_NAME and all(c.isprintable() for c in v) else ''


def families():
    from PySide6.QtGui import QFontDatabase
    return set(QFontDatabase.families())


def korean_families():
    """한글을 표시할 수 있는 설치 글꼴 (설정 화면 목록용).

    글꼴 정보에 '한국어 지원' 표시가 없는 환경(일부 Windows 화면 없는 실행 등)에서는 '가' 글자가 실제로 들어 있는지로 다시 고르고,
    그래도 없으면 설치 글꼴 전체를 보여 준다 (목록이 비어 고를 수 없게 되지 않도록)."""
    from PySide6.QtGui import QFontDatabase, QFont, QFontMetrics
    all_ = []
    for f in QFontDatabase.families():
        try:
            if not QFontDatabase.isPrivateFamily(f): all_.append(f)
        except Exception: pass
    out = []
    for f in all_:
        try:
            if QFontDatabase.WritingSystem.Korean in QFontDatabase.writingSystems(f): out.append(f)
        except Exception: pass
    if not out:
        for f in all_:
            try:
                if QFontMetrics(QFont(f)).inFont('\uac00'): out.append(f)
            except Exception: pass
    return sorted(set(out or all_), key=str.casefold)


def pick(chosen, defaults, fams=None):
    """(쓸 글꼴, 작가가 고른 글꼴이 없어서 대신 썼는지). 후보가 하나도 없으면 ('', ...) = Qt 기본."""
    fams = families() if fams is None else fams
    chosen = clean_name(chosen)
    if chosen and chosen in fams: return chosen, False
    for f in defaults:
        if f in fams: return f, bool(chosen)
    return '', bool(chosen)


def ui_family(settings, fams=None): return pick(settings.get('ui_font_family'), UI_DEFAULTS, fams)[0]
def title_family(settings, fams=None): return pick(settings.get('title_font_family'), TITLE_DEFAULTS, fams)[0]
def editor_family(settings, fams=None): return pick(settings.get('editor_font_family'), (), fams)[0]


def spacing(settings):
    v = settings.get('editor_letter_spacing')
    return v if v in LETTER_SPACING else 100
