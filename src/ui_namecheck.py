"""3-3 이름 중복 창: 새 인물 이름이 겹칠 때 작가가 고르는 창, 작품 전체 일괄 검사 창. 통신·AI·자동 병합 없음."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QRadioButton, QLineEdit, QComboBox, QDialogButtonBox,
                               QTreeWidget, QTreeWidgetItem, QCheckBox, QPushButton, QButtonGroup)
import namecheck


class DuplicateNameDialog(QDialog):
    """정확한 중복: 취소 / 이름 바꾸기 / 기존 인물 휴지통 검토 / 동명이인으로 등록(별도 ID)."""
    CHOICES = (('cancel', '등록 취소'), ('rename', '이름 바꾸기'), ('trash', '기존 인물 삭제 검토 (영향 확인 후 휴지통)'), ('allow', '동명이인으로 등록 (별도 인물·별도 ID)'))

    def __init__(self, parent, w, name, hits):
        super().__init__(parent); self.setWindowTitle('이름 중복 확인'); self.w = w; self.choice = 'cancel'; self.new_name = ''; self.trash_target = None
        v = QVBoxLayout(self)
        lines = [f"· {h['name']} — {h['field']} '{h['value']}'" for h in hits]
        v.addWidget(QLabel(f'"{name}"과(와) 같은 이름의 인물이 이 작품에 있습니다.\n' + '\n'.join(lines[:10]) + ('\n…' if len(lines) > 10 else '')))
        self.group = QButtonGroup(self); self.radios = {}
        for k, t in self.CHOICES:
            r = QRadioButton(t); self.group.addButton(r); self.radios[k] = r; v.addWidget(r)
            if k == 'rename':
                self.rename = QLineEdit(name); self.rename.setPlaceholderText('새 이름'); v.addWidget(self.rename)
                self.rename.textEdited.connect(lambda _: self.radios['rename'].setChecked(True))
            if k == 'trash':
                self.target = QComboBox(); [self.target.addItem(f"{h['name']} ({h['field']})", h['cid']) for h in hits]; v.addWidget(self.target)
                self.target.activated.connect(lambda _: self.radios['trash'].setChecked(True))
        self.radios['cancel'].setChecked(True)
        v.addWidget(QLabel('기존 원고 본문은 어떤 경우에도 자동으로 바뀌지 않습니다. 삭제는 따로 확인한 뒤 휴지통으로만 옮깁니다.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self._ok); bb.rejected.connect(self.reject); v.addWidget(bb)

    def pick(self, key, value=None):
        """시험·키보드용: 선택지 고르기."""
        self.radios[key].setChecked(True)
        if key == 'rename' and value is not None: self.rename.setText(value)

    def _ok(self):
        self.choice = next(k for k, r in self.radios.items() if r.isChecked())
        if self.choice == 'rename':
            self.new_name = self.rename.text().strip()
            if not self.new_name: return
        if self.choice == 'trash': self.trash_target = self.target.currentData()
        self.accept()


class NameScanDialog(QDialog):
    """작품 전체 이름 중복 일괄 검사. 두 번 누르면 그 인물로 이동. 다른 작품은 결과만 보여 주고 연결하지 않는다."""
    openChar = Signal(str)

    def __init__(self, parent, w, store, current_id):
        super().__init__(parent); self.setWindowTitle('이름 중복 검사'); self.w, self.store, self.current_id = w, store, current_id; self.resize(640, 480)
        v = QVBoxLayout(self); row = QHBoxLayout(); v.addLayout(row)
        self.similar = QCheckBox('비슷한 이름도 보기'); self.similar.toggled.connect(self.fill); row.addWidget(self.similar)
        self.other = QCheckBox('다른 작품 본명·표시명도 검사'); self.other.toggled.connect(self.fill); row.addWidget(self.other); row.addStretch()
        self.tree = QTreeWidget(); self.tree.setHeaderLabels(['중복 이름', '인물 · 항목']); self.tree.setColumnWidth(0, 220); v.addWidget(self.tree, 1)
        self.tree.itemDoubleClicked.connect(lambda it, _c: it.data(0, Qt.UserRole) and (self.openChar.emit(it.data(0, Qt.UserRole)), self.accept()))
        self.summary = QLabel(); v.addWidget(self.summary)
        v.addWidget(QLabel('보관함 인물 포함 · 휴지통 인물 제외. 다른 작품 검사는 단역을 빼고, 결과만 보여 줍니다(자동 연결·병합 없음).'))
        bb = QDialogButtonBox(QDialogButtonBox.Close); bb.rejected.connect(self.reject); bb.accepted.connect(self.accept); v.addWidget(bb)
        self.fill()

    def fill(self, *_):
        self.tree.clear(); groups, inside = namecheck.scan(self.w, include_similar=self.similar.isChecked())
        for g in groups:
            top = QTreeWidgetItem([g['value'], '정확히 같음' if g['kind'] == 'exact' else '비슷함']); self.tree.addTopLevelItem(top)
            for cid, name, field in g['members']:
                ch = QTreeWidgetItem(['', f'{name} · {field}']); ch.setData(0, Qt.UserRole, cid); top.addChild(ch)
            top.setExpanded(True)
        for cid, name, (f1, f2, value) in inside:
            it = QTreeWidgetItem([value, f'{name} 안에서 {f1}·{f2} 같음']); it.setData(0, Qt.UserRole, cid); self.tree.addTopLevelItem(it)
        n_other = 0
        if self.other.isChecked():
            for cid, cname in namecheck._chars(self.w):
                p = self.w.profile(cid)
                if p.get('A:역할') in namecheck.SKIP_ROLES_OTHER: continue
                hits, _bad = namecheck.other_works(self.store, cname, self.current_id)
                for h in hits:
                    it = QTreeWidgetItem([cname, f"다른 작품 「{h['title']}」의 {h['name']} ({h['field']})"]); it.setData(0, Qt.UserRole, cid); self.tree.addTopLevelItem(it); n_other += 1
        self.summary.setText(f'같은 이름 묶음 {sum(1 for g in groups if g["kind"] == "exact")}개 · 비슷한 이름 {sum(1 for g in groups if g["kind"] == "similar")}개 · '
                             f'인물 안 겹침 {len(inside)}개' + (f' · 다른 작품 {n_other}개' if self.other.isChecked() else ''))
        if not self.tree.topLevelItemCount(): self.tree.addTopLevelItem(QTreeWidgetItem(['겹치는 이름이 없습니다.', '']))
