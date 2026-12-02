"""비정상 종료 복구본 비교·선택 (11단계: 복구본 비교 및 선택, 자동 덮어쓰기 금지)."""
import hashlib
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QMessageBox)

KIND = {'action': '지문', 'dialogue': '대사', 'parenthetical': '괄호', 'transition': '전환', 'other': '기타'}


def rows_text(rows, names):
    out = []
    for r in rows:
        if r['kind'] == 'dialogue':
            who = names.get(r.get('speaker')) or r.get('label') or '(화자 미지정)'
            out.append(f"{who}\n    {r['body']}")
        else:
            out.append(f"[{KIND.get(r['kind'], r['kind'])}] {r['body']}")
    return '\n'.join(out)


class RecoveryDialog(QDialog):
    def __init__(self, app, found):
        super().__init__(app); self.app = app; self.found = found; buf = found['buffer']
        self.setWindowTitle('저장되지 않은 편집 내용 발견'); self.resize(980, 620)
        w = app.work; lay = QVBoxLayout(self)
        names = {c['id']: c['name'] for c in w.characters(include_deleted=True)}
        scene = buf.get('scene'); alive = any(s == scene for s, _ in w.active_scenes())
        lay.addWidget(QLabel('지난번에 프로그램이 정상적으로 닫히지 않아, 저장되기 전 편집 내용이 복구본으로 남아 있습니다.\n'
                             '아무것도 자동으로 덮어쓰지 않았습니다. 두 내용을 비교한 뒤 직접 선택해 주세요.'))
        info = f"씬: {buf.get('heading') or '(제목 없음)'}"
        if not found['same_revision']: info += '\n주의: 복구본을 만든 뒤 작품 파일이 다시 저장되었습니다. 복원하면 이 씬만 복구본 내용으로 바뀝니다.'
        if not alive: info += '\n이 씬은 지금 휴지통에 있거나 없습니다. 복원할 수 없고, 아래 내용을 직접 복사해 쓸 수 있습니다.'
        if buf.get('version') == 1: info += '\n이전 형식(블록 1개) 복구본입니다. 아래 내용을 확인 후 직접 복사해 쓰세요.'
        l = QLabel(info); l.setWordWrap(True); lay.addWidget(l)
        row = QHBoxLayout(); lay.addLayout(row, 1)
        cur = rows_text([{'kind': k, 'body': b, 'speaker': sp, 'label': lab} for _, k, sp, lab, b, _ in w.blocks(scene)], names) if alive else ''
        new = rows_text(buf['rows'], names) if buf.get('version') == 2 else buf.get('body', '')
        for title, text in (('현재 저장본', cur), ('복구본 (저장 안 됨)', new)):
            col = QVBoxLayout(); col.addWidget(QLabel(title)); t = QPlainTextEdit(text); t.setReadOnly(True); col.addWidget(t, 1); row.addLayout(col)
        same = cur == new
        if same: lay.addWidget(QLabel('두 내용이 같습니다. 복구본을 지워도 잃는 내용이 없습니다.'))
        btns = QHBoxLayout(); lay.addLayout(btns)
        self.restore_btn = QPushButton('복구본으로 이 씬 되돌리기'); self.restore_btn.setObjectName('Primary'); self.restore_btn.clicked.connect(self.restore)
        self.restore_btn.setEnabled(alive and buf.get('version') == 2 and not same)
        later = QPushButton('나중에 결정 (복구본 보존)'); later.clicked.connect(self.later)
        drop = QPushButton('복구본 지우기'); drop.setObjectName('Danger'); drop.clicked.connect(self.discard)
        for b in (self.restore_btn, later, drop): btns.addWidget(b)
        self.choice = None

    def restore(self):
        w = self.app.work; buf = self.found['buffer']
        try:
            w.sync_scene(buf['scene'], buf['rows'])
        except ValueError:
            QMessageBox.warning(self, '복원 실패', '복구본의 일부 인물 연결이 지금 작품과 맞지 않아 복원하지 못했습니다. 원고는 바뀌지 않았습니다.'); return
        # 복원한 내용이 정상 저장되면 이 복구본도 정리되도록 이 세션 소유로 넘긴다
        p = self.app.draft._path(); self.app.draft._last_write = hashlib.sha256(p.read_bytes()).digest()
        self.app.autosave.changed(); self.app.set_save_state('복구본 복원 · 자동 저장 대기')
        self.app.editor.scene = None; self.app.editor.load_scene(buf['scene']); self.app.refresh_tree()
        self.choice = 'restore'; self.accept()

    def later(self):
        self.app.draft_paused = True   # 남은 복구본을 덮어쓰지 않도록 이번 세션에는 새 복구본을 기록하지 않음
        self.app.set_save_state('복구본 보존 중 · 이번 실행에서는 새 복구본을 만들지 않음', error=True)
        self.choice = 'later'; self.accept()

    def discard(self):
        if QMessageBox.question(self, '복구본 지우기', '저장되지 않았던 편집 내용(복구본)을 지웁니다. 현재 저장본은 그대로입니다.\n되돌릴 수 없습니다.',
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes: return
        self.app.draft.discard(confirmed=True); self.choice = 'discard'; self.accept()
