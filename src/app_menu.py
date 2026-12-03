"""메뉴 순서 (12-6): 기기 설정의 순서를 검사해 쓰고, 빠진 메뉴는 기본 위치 순서대로 뒤에 붙인다."""
from ui_theme import MENUS


def menu_order(saved):
    keys = [k for k, _n, _ in MENUS]
    out = [k for k in dict.fromkeys(saved or []) if k in keys]
    return out + [k for k in keys if k not in out]
