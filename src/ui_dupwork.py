"""2-7 작품 복제 창: 전체 / 선택 / 양식 복제, 복제할 자료 고르기, 연결 검사, 같은 이름 확인."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QRadioButton, QCheckBox, QLabel,
                               QDialogButtonBox, QComboBox, QMessageBox, QGroupBox)
import dupwork, newwork


class DuplicateDialog(QDialog):
    def __init__(self, parent, store, src_title):
        super().__init__(parent); self.store = store; self.groups = []; self.template = False; self.open_after = False
        self.setWindowTitle('작품 복제'); self.resize(560, 560)
        lay = QVBoxLayout(self); f = QFormLayout(); lay.addLayout(f)
        self.title = QLineEdit(dupwork.default_title(src_title)); f.addRow('복제본 이름', self.title)
        mode = QHBoxLayout(); f.addRow('복제 방식', mode)
        self.full = QRadioButton('전체 복제'); self.select = QRadioButton('선택 복제'); self.tmpl = QRadioButton('양식 복제'); self.full.setChecked(True)
        for b in (self.full, self.select, self.tmpl): mode.addWidget(b); b.toggled.connect(self._mode)
        box = QGroupBox('복제할 자료'); v = QVBoxLayout(box); lay.addWidget(box, 1)
        self.checks = {}
        for k, name, _, default, _ in dupwork.GROUPS:
            c = QCheckBox(name + ('' if default else '  (선택)')); c.setChecked(default); v.addWidget(c); self.checks[k] = c
        v.addWidget(QLabel('기본 정보·표지·장르·키워드·사용자 정의 항목은 항상 복제합니다. 기존 백업은 복제하지 않습니다.\n'
                           '양식 복제는 내용 없이 대본 유형, 양식·출력 설정, 사용자 정의 항목 이름만 복제합니다.'))
        g = QHBoxLayout(); lay.addLayout(g); g.addWidget(QLabel('복제한 뒤')); self.after = QComboBox()
        self.after.addItem('작품 목록에 그대로 두기', False); self.after.addItem('복제본 열기', True); g.addWidget(self.after); g.addStretch()
        lay.addWidget(QLabel('원본은 바뀌지 않습니다. 복제본은 새 작품으로 따로 저장됩니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.button(QDialogButtonBox.Ok).setText('복제'); bb.button(QDialogButtonBox.Cancel).setText('취소')
        bb.accepted.connect(self.accept_dup); bb.rejected.connect(self.reject); lay.addWidget(bb)
        self._mode()

    def _mode(self, *_):
        for k, _, _, default, _ in dupwork.GROUPS:
            c = self.checks[k]
            if self.tmpl.isChecked(): c.setChecked(k in dupwork.TEMPLATE); c.setEnabled(False)
            elif self.full.isChecked():
                if default: c.setChecked(True)
                c.setEnabled(not default)              # 전체 복제: 1~21 고정, 상태·이력·즐겨찾기만 선택
            else: c.setEnabled(True)

    def chosen(self):
        return [k for k in dupwork.KEYS if self.checks[k].isChecked()]

    def accept_dup(self):
        title = self.title.text().strip()
        if not title: QMessageBox.warning(self, '작품 복제', '복제본 이름을 입력해 주세요.'); return
        groups = self.chosen()
        if self.select.isChecked():
            miss = dupwork.missing_links(groups)
            if miss:
                lines = '\n'.join(f'· {dupwork.NAMES[a]} → {dupwork.NAMES[b]} 필요' for a, b in miss)
                if QMessageBox.question(self, '연결 확인', f'선택한 자료가 다른 자료와 연결되어 있습니다.\n{lines}\n\n필요한 자료를 함께 복제할까요? (아니요: 돌아가서 다시 고르기)') != QMessageBox.Yes: return
                groups = dupwork.with_links(groups)
                for k in groups: self.checks[k].setChecked(True)
        same = newwork.same_titles(self.store, title)
        if same and QMessageBox.question(self, '같은 작품명', f"'{title}'과(와) 같은 이름의 작품이 {len(same)}개 있습니다. 그래도 이 이름으로 복제할까요?") != QMessageBox.Yes: return
        self.groups = groups; self.template = self.tmpl.isChecked(); self.name = title; self.open_after = self.after.currentData()
        self.accept()
