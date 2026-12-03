"""v1.54 환경설정 화면·알림 화면 (12-15). 가상 데이터만 사용."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class SettingsUi(unittest.TestCase):
    def test_settings_and_notices(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_settings, ui_notify
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QApplication, QDialog
        from PySide6.QtGui import QKeySequence
        from PySide6.QtCore import QTimer, Qt
        import shortcuts as sc
        app = app_main.make_app(['x'])
        answers = []; beeps = []; execs = []
        saved = {(QMessageBox, 'question'): QMessageBox.question, (QApplication, 'beep'): QApplication.beep,
                 (ui_notify.NoticeLogDialog, 'exec'): ui_notify.NoticeLogDialog.exec, (ui_notify.QuickMemoDialog, 'exec'): ui_notify.QuickMemoDialog.exec}
        QMessageBox.question = staticmethod(lambda *a, **k: answers.pop(0) if answers else QMessageBox.Yes)
        QApplication.beep = staticmethod(lambda: beeps.append(1))
        ui_notify.NoticeLogDialog.exec = lambda d: execs.append(('log', d.t.rowCount())) or 0
        def memo_exec(d):
            d.title.setText('가상 빠른 메모'); d.body.setPlainText('가상 메모 본문 문장'); d.save(); execs.append(('memo', d.result())); return 1
        ui_notify.QuickMemoDialog.exec = memo_exec
        try:
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic'); r = StudioCatalog(data, 'pw-synthetic')
            wid = r.create('가상 설정 작품', '웹드라마'); w = r.open(wid); c = w.add_character('가상인물 가람'); e = w.add_episode('1회'); w.add_scene(e, 'S#1'); w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data); settings.set('last_work', wid)
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            self.assertIsNotNone(mw.work)                                         # 마지막 작품 자동 열기(기본 켜짐)
            m = mw.minimumSizeHint(); self.assertLessEqual(m.width(), 1366); self.assertLessEqual(m.height(), 740)   # 1366×768 화면에 들어감 (B154-1)
            for k, p in mw.pages.items(): mw.go(k); self.assertIs(mw.stack.currentWidget(), p)
            mw.go('settings'); pg = mw.settings_page
            # (20)(21) 13종 분류, (35) 처음엔 '화면 및 테마'
            self.assertEqual(pg.cats.count(), 13); self.assertEqual(pg.cats.currentRow(), 1)
            mw.grab().save(os.path.join(out, 'settings_theme.png'))
            # (22) 설정 검색
            pg.search.setText('알림 기록'); vis = [ui_settings.CATS[i] for i in range(13) if not pg.cats.item(i).isHidden()]
            self.assertEqual(vis, ['단축키', '알림']); self.assertEqual(pg.cats.currentRow(), ui_settings.CATS.index('단축키'))   # 단축키 표의 '알림 기록'도 찾음
            pg.search.setText('없는설정키워드'); self.assertIn('없습니다', pg.result.text()); pg.search.clear()
            self.assertTrue(all(not pg.cats.item(i).isHidden() for i in range(13)))
            # (23)(29) UI 글꼴 즉시 반영
            pg.cats.setCurrentRow(1); pg.font.setValue(16); self.assertIn('font-size: 16px', app.styleSheet())
            pg.mode.setCurrentIndex(1); self.assertEqual(settings.get('mode'), 'dark'); pg.mode.setCurrentIndex(0)
            # 12-6 메뉴 순서 변경·숨김
            pg.cats.setCurrentRow(ui_settings.CATS.index('화면 배치')); ml = pg.menu_list
            i = pg._menu_keys().index('records'); ml.setCurrentRow(i); pg.move_menu(-1); pg.move_menu(-1)
            self.assertEqual(pg._menu_keys().index('records'), i - 2); self.assertEqual(settings.get('menu_order'), pg._menu_keys())
            mv = mw.menu_panel.layout(); order = [k for j in range(mv.count()) for k, b in mw.menu_buttons.items() if mv.itemAt(j).widget() is b]
            self.assertEqual(order, pg._menu_keys())
            ml.item(pg._menu_keys().index('timeline')).setCheckState(Qt.Unchecked); self.assertFalse(mw.menu_buttons['timeline'].isVisible())
            self.assertFalse(ml.item(pg._menu_keys().index('home')).flags() & Qt.ItemIsUserCheckable)
            app.processEvents(); mw.grab().save(os.path.join(out, 'settings_menu_order.png'))
            pg.default_menu_order(); self.assertEqual(pg._menu_keys()[:3], ['home', 'write', 'episodes'])
            ml.item(pg._menu_keys().index('timeline')).setCheckState(Qt.Checked); self.assertTrue(mw.menu_buttons['timeline'].isVisible())
            # 편집기 글자 크기·자동완성
            pg.ed_font.setValue(18); self.assertIn('18pt', mw.editor.editor.styleSheet())
            mw.zoom = 150; mw.apply_editor_settings(); self.assertIn('27pt', mw.editor.editor.styleSheet()); mw.zoom = 100; mw.apply_editor_settings()
            pg.auto.setChecked(False); self.assertFalse(mw.editor.editor.autocomplete); pg.auto.setChecked(True)
            # (24)(25) 단축키 변경·충돌
            pg.cats.setCurrentRow(ui_settings.CATS.index('단축키')); app.processEvents()
            mw.grab().save(os.path.join(out, 'settings_shortcuts.png'))
            pg.key_edits['memo'].setKeySequence(QKeySequence('Ctrl+S')); self.assertFalse(pg.apply_keys()); self.assertIn('겹치는', pg.key_msg.text())
            self.assertEqual(settings.get('shortcuts'), {})
            mw.grab().save(os.path.join(out, 'settings_shortcut_conflict.png'))
            pg.key_edits['memo'].setKeySequence(QKeySequence('Ctrl+C')); self.assertFalse(pg.apply_keys()); self.assertIn('복사', pg.key_msg.text())
            pg.key_edits['memo'].setKeySequence(QKeySequence('F9')); self.assertTrue(pg.apply_keys()); self.assertEqual(settings.get('shortcuts'), {'memo': 'F9'})
            keys = {q.key().toString() for q in mw._shortcuts}; self.assertIn('F9', keys); self.assertNotIn('Ctrl+M', keys)
            # (26) 기본 단축키 복원
            pg.reset_keys(); self.assertEqual(settings.get('shortcuts'), {}); self.assertIn('Ctrl+M', {q.key().toString() for q in mw._shortcuts})
            # 빠른 메모(스크랩북) → 자유 메모에 저장
            mw.quick_memo(); self.assertEqual(execs[-1], ('memo', QDialog.Accepted))
            self.assertTrue(any(m['title'] == '가상 빠른 메모' for m in mw.work.materials('자유 메모')))
            # (4)(13) 토스트, (15) 중복 제한
            mw.toast('수동 백업 완료'); mw.toast('수동 백업 완료'); app.processEvents()
            self.assertEqual(len(mw.toasts.cards), 2)          # '메모 저장' + '수동 백업 완료'
            self.assertEqual(mw.toasts.cards[-1].notice.count, 2); self.assertIn('×2', mw.toasts.cards[-1].text.text())
            self.assertEqual(beeps, [])                          # 완료 알림은 기본 무음 (17)
            mw.grab().save(os.path.join(out, 'notice_toast.png'))
            # (14) 저장 실패는 해결 전까지 유지, 소리는 중요 오류만
            mw.set_save_state('자동 저장 실패 · Ctrl+S로 다시 시도하세요', error=True); app.processEvents()
            self.assertEqual(len(mw.banner.cards), 1); self.assertEqual(beeps, [1])
            mw.notifier.clock = lambda: 10 ** 9; mw.set_save_state('자동 저장 실패 · Ctrl+S로 다시 시도하세요', error=True)
            self.assertEqual(len(mw.banner.cards), 1); self.assertGreaterEqual(mw.banner.cards[0].notice.count, 2)   # 새 카드가 쌓이지 않음
            import time; mw.notifier.clock = time.monotonic
            mw.notify('warn', '확인 필요: 가상 배너 알림', 'banner'); self.assertEqual(len(mw.banner.cards), 2)
            app.processEvents(); mw.grab().save(os.path.join(out, 'notice_banner_critical.png'))
            mw.set_save_state('자동 저장 완료'); self.assertEqual(len(mw.banner.cards), 1)      # 해결 시 사라짐
            mw.banner.close_card(mw.banner.cards[0]); self.assertFalse(mw.banner.isVisible())
            # (18)(19) 집중 모드
            mw.toggle_focus(); n_before = len(mw.toasts.cards)
            self.assertIsNone(mw.notify('info', '집중 중 일반 알림', 'toast')); self.assertEqual(len(mw.toasts.cards), n_before)
            self.assertIsNotNone(mw.notify('error', '집중 중 저장 실패', 'critical', 'error')); self.assertEqual(len(mw.banner.cards), 1)
            mw.banner.close_card(mw.banner.cards[0]); mw.toggle_focus(); mw.go('settings')
            # (16) 로컬 알림 기록 — 메모리에만
            mw.show_notices(); self.assertGreaterEqual(execs[-1][1], 5)
            # 소리 설정 (17)
            pg.cats.setCurrentRow(ui_settings.CATS.index('알림')); pg.sound['backup'].setChecked(True); self.assertTrue(settings.get('sound_categories')['backup'])
            pg.mute.setChecked(True); beeps.clear(); mw.notify('error', '무음 시험 오류', 'critical', 'error'); self.assertEqual(beeps, []); pg.mute.setChecked(False)
            mw.banner.resolve_where(lambda n: True)
            pg.t_sec.setCurrentIndex(pg.t_sec.findData(8)); self.assertEqual(mw.notifier.duration_ms(), 8000)
            app.processEvents(); mw.grab().save(os.path.join(out, 'settings_notice.png'))
            # 인물 이미지 설정 연동
            pg.c_size.setCurrentIndex(pg.c_size.findData('large')); self.assertEqual(mw.characters.thumb.currentData(), 'large')
            # 집필 목표 연동
            pg.r_unit.setCurrentIndex(pg.r_unit.findData('nonspace')); self.assertEqual(mw.records.unit.currentData(), 'nonspace')
            # (33)(34) 보안 정책·버전
            pg.cats.setCurrentRow(ui_settings.CATS.index('보안 및 개인정보')); app.processEvents(); mw.grab().save(os.path.join(out, 'settings_security.png'))
            pg.cats.setCurrentRow(ui_settings.CATS.index('프로그램 정보')); app.processEvents(); mw.grab().save(os.path.join(out, 'settings_about.png'))
            # (27)(28) 분류별 초기화 — 작품 데이터는 그대로
            pg.cats.setCurrentRow(ui_settings.CATS.index('알림')); pg.reset_cat('알림')
            self.assertEqual(settings.get('toast_seconds'), 5); self.assertEqual(settings.get('sound_categories'), {})
            self.assertEqual(settings.get('char_thumb_size'), 'large')             # 다른 분류는 그대로
            pg = mw.settings_page; self.assertEqual(pg.cats.currentRow(), ui_settings.CATS.index('알림'))   # (35) 위치 유지
            answers.append(QMessageBox.Cancel); pg.reset_all(); self.assertEqual(settings.get('char_thumb_size'), 'large')   # 취소
            pg.reset_all(); pg = mw.settings_page
            self.assertEqual(settings.get('char_thumb_size'), 'medium'); self.assertEqual(settings.get('editor_font_pt'), 13); self.assertEqual(settings.get('data_folder'), data)
            self.assertEqual(mw.characters.thumb.currentData(), 'medium')
            self.assertEqual([x['name'] for x in mw.work.characters()][:1], ['가상인물 가람'])
            self.assertTrue(any(m['title'] == '가상 빠른 메모' for m in mw.work.materials('자유 메모')))
            self.assertTrue(r.path(wid).is_file())
            # 자동 열기 끄기
            pg.cats.setCurrentRow(0); settings.set('open_last_work', False); settings.save(); mw.flush_all()
            mw2 = app_main.MainWindow(r, DeviceSettings()); self.assertIsNone(mw2.work); mw2.close()
            # (30) 설정 저장 실패 → 배너, 기존 파일 보호
            good = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            orig = settings.save; settings.save = lambda: False
            try: pg.set('toast_seconds', 12)
            finally: settings.save = orig
            self.assertTrue(any('설정 파일을 저장하지 못했습니다' in c.notice.text for c in mw.banner.cards))
            self.assertEqual((Path(sdir) / 'device.json').read_text(encoding='utf-8'), good)
            # 기기 설정에 원고 글자 없음, 알림 기록은 파일로 남지 않음
            settings.save(); dev = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            for t in ('가상인물', '가상 빠른 메모', '메모 본문', '가상 설정 작품', '저장 실패'): self.assertNotIn(t, dev)
            files = [p.name for p in Path(data).rglob('*') if p.is_file()] + [p.name for p in Path(sdir).rglob('*') if p.is_file()]
            self.assertFalse(any('notice' in f or 'log' in f.lower() for f in files), files)
            mw.flush_all(); mw.close()
        finally:
            for (cls, name), fn in saved.items(): setattr(cls, name, fn)


if __name__ == '__main__':
    unittest.main()
