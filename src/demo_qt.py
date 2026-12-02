"""Unexecuted Qt Widgets source prototype; disposable synthetic data only."""
import os
import sys

def main():
    if os.name != 'posix':
        raise SystemExit('Windows 저장 잠금 검증 전 실행 차단')
    from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
        QLabel, QLineEdit, QTextEdit, QListWidget, QPushButton, QMessageBox, QComboBox)
    from PySide6.QtCore import QTimer, Qt
    from demo_controller import Demo
    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.d = Demo(); self.setWindowTitle('드라마 집필실 — 가상 데이터 전용 시제품')
            self.resize(1100,720)
            self.setStyleSheet('QWidget{background:#F6F2E8;color:#3C3B30;font-size:14px} QTextEdit,QLineEdit,QListWidget,QComboBox{background:#FFFCF5;border:1px solid #D6D2C5;border-radius:7px;padding:7px} QPushButton{background:#EED583;border-radius:7px;padding:9px}')
            layout=QVBoxLayout(self); layout.addWidget(QLabel('DRAMA STUDIO  |  가상 작품 · 1화'))
            layout.addWidget(QLabel('실제 원고 입력 금지 · 종료하면 시험 자료 삭제'))
            layout.addWidget(QLabel('S#1. 가상 작업실 / 내부 / 밤'))
            row=QHBoxLayout(); layout.addLayout(row)
            self.blocks=QListWidget(); row.addWidget(self.blocks,1)
            pane=QVBoxLayout(); row.addLayout(pane,2)
            self.kind=QComboBox(); self.kind.addItems(['지문','대사','괄호 지문','전환','기타']); pane.addWidget(self.kind)
            self.search=QLineEdit(); self.search.setPlaceholderText('가상 화자 이름 또는 초성 검색'); pane.addWidget(self.search)
            self.names=QComboBox(); pane.addWidget(self.names)
            self.body=QTextEdit(); self.body.setAcceptRichText(False); pane.addWidget(self.body)
            self.status=QLabel('가상 자료 준비'); layout.addWidget(self.status)
            self.add=QPushButton('블록 추가'); self.apply=QPushButton('선택 블록 수정'); self.save=QPushButton('저장')
            pane.addWidget(self.add); pane.addWidget(self.apply); pane.addWidget(self.save)
            self.search.textChanged.connect(self.refresh_names); self.add.clicked.connect(self.append); self.apply.clicked.connect(self.edit); self.save.clicked.connect(self.flush)
            self.blocks.currentRowChanged.connect(self.select_block)
            self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(250)
            self.refresh_names(''); self.refresh()
        def refresh_names(self, text):
            self.names.clear(); self.names.addItem('미등록 화자 (검색창 이름 사용)',None)
            for id,name in self.d.candidates(text): self.names.addItem(name,id)
        def refresh(self):
            self.rows=self.d.work.blocks(self.d.scene); self.selected=-1; self.blocks.blockSignals(True); self.blocks.clear()
            for id,kind,speaker,label,body,style in self.rows: self.blocks.addItem((label or kind)+' | '+body[:60])
            self.blocks.blockSignals(False)
        def select_block(self,i):
            if self.body.document().isModified():
                self.blocks.blockSignals(True); self.blocks.setCurrentRow(self.selected); self.blocks.blockSignals(False)
                self.status.setText('미반영 입력이 있습니다. 추가 또는 수정 후 이동하세요.'); return
            self.selected=i
            if 0<=i<len(self.rows): self.body.setPlainText(self.rows[i][4]); self.body.document().setModified(False)
        def append(self):
            try:
                kind=['action','dialogue','parenthetical','transition','other'][self.kind.currentIndex()]
                speaker=self.names.currentData() if kind=='dialogue' else None
                label=self.search.text() if kind=='dialogue' and speaker is None else ''
                self.d.append(kind,self.body.toPlainText(),speaker,label); self.refresh(); self.body.clear(); self.body.document().setModified(False); self.status.setText('수정됨 · 자동 저장 대기')
            except Exception: self.status.setText('추가 실패 · 입력 내용 유지')
        def edit(self):
            i=self.blocks.currentRow()
            if i<0:return
            try: self.d.edit(self.rows[i][0],self.body.toPlainText()); self.refresh(); self.body.document().setModified(False); self.status.setText('수정됨 · 자동 저장 대기')
            except Exception: self.status.setText('수정 실패 · 입력 내용 유지')
        def flush(self):
            try: self.d.autosave.flush(); self.status.setText('반영된 블록 저장 완료')
            except Exception: self.status.setText('저장 실패 · 수정 내용 유지')
        def tick(self):
            try:
                if self.d.autosave.tick(): self.status.setText('반영된 블록 자동 저장 완료')
            except Exception: self.status.setText('자동 저장 실패 · 수동 재시도 필요')
        def closeEvent(self,e):
            # Unapplied editor text is not a stored block; refuse silent loss.
            if self.body.document().isModified():
                ans=QMessageBox.question(self,'미반영 입력','반영하지 않은 입력을 버릴까요?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)
                if ans!=QMessageBox.StandardButton.Yes: e.ignore(); return
            decision='cancel'
            if self.d.autosave.dirty:
                ans=QMessageBox.question(self,'저장 확인','반영된 블록을 저장할까요?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)
                decision={QMessageBox.StandardButton.Save:'save',QMessageBox.StandardButton.Discard:'discard'}.get(ans,'cancel')
            try:
                if self.d.close(decision): self.timer.stop(); e.accept()
                else: e.ignore()
            except Exception: self.status.setText('종료 실패 · 저장 재시도 필요'); e.ignore()
    app=QApplication([]); w=Window(); w.show(); return app.exec()
if __name__=='__main__': sys.exit(main())
