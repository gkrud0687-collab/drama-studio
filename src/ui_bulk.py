"""대량 작업 진행률·취소 (2-7 '대량 진행률 및 가능한 취소', 2-9, v1.92).

여러 작품에 같은 일을 할 때 '몇 번째/전체'를 보여 주고, 취소를 누르면 **지금 처리 중인 항목을 마친 뒤** 멈춘다.
항목 하나는 끝까지 처리되거나 아예 손대지 않은 상태로 남는다(반쯤 바뀐 작품 없음). 이미 처리한 항목은 되돌리지 않고 결과에 적는다."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QProgressDialog

active = None        # 진행 중인 창(시험에서 취소를 누르는 데 씀)
SHOW_FROM = 2        # 이 개수부터 진행 창을 띄움


class Skip(Exception):
    """처리하지 않고 건너뜀(이유를 결과에 적음)."""


def run(parent, title, items, fn, name=str, fail_text='처리하지 못함'):
    """items 각각에 fn(item). 반환 {'done': 처리 수, 'failed': [(이름, 이유)], 'cancelled': 취소로 남은 수}."""
    global active
    items = list(items); n = len(items); done = 0; failed = []; dlg = None
    if n >= SHOW_FROM:
        dlg = QProgressDialog(f'{title} 준비 중…', '취소', 0, n, parent)
        dlg.setWindowTitle(title); dlg.setWindowModality(Qt.WindowModal); dlg.setMinimumDuration(0); dlg.setAutoClose(False); dlg.setAutoReset(False)
        dlg.setValue(0); dlg.show(); active = dlg
    left = 0
    try:
        for i, it in enumerate(items):
            if dlg:
                QApplication.processEvents()
                if dlg.wasCanceled(): left = n - i; break
                dlg.setLabelText(f'{title} {i + 1}/{n} · {name(it)}\n취소하면 지금 항목을 마친 뒤 멈춥니다.')
            try: fn(it); done += 1
            except Skip as e: failed.append((name(it), str(e) or '건너뜀'))
            except Exception: failed.append((name(it), fail_text))
            if dlg: dlg.setValue(i + 1)
    finally:
        if dlg: dlg.close(); dlg.deleteLater()
        active = None
    return {'done': done, 'failed': failed, 'cancelled': left}


def summary(res, verb='처리'):
    n = res['done'] + len(res['failed']) + res['cancelled']
    msg = f"{n}개 중 {res['done']}개를 {verb}했습니다."
    if res['cancelled']: msg += f"\n취소해서 {res['cancelled']}개는 손대지 않았습니다(이미 {verb}한 것은 그대로)."
    if res['failed']: msg += f"\n\n{verb}하지 못한 작품 (원고는 그대로):\n" + '\n'.join(f'· {t}: {why}' for t, why in res['failed'][:20])
    return msg
