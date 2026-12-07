"""v1.52 시작 화면 작품 검색·필터·정렬 막대 (synthetic data only)."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class WorkSearchUi(unittest.TestCase):
    def test_search_filter_sort_saved(self):
        sdir = tempfile.mkdtemp(); os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_worksearch
        import worksearch as ws
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QInputDialog, QDialog
        from PySide6.QtCore import Qt
        saved = {(QMessageBox, 'question'): QMessageBox.question, (QInputDialog, 'getText'): QInputDialog.getText,
                 (ui_worksearch.FilterDialog, 'exec'): ui_worksearch.FilterDialog.exec}
        texts = []; picks = []
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        QInputDialog.getText = staticmethod(lambda *a, **k: (texts.pop(0), True))
        def fake_filter(dlg):
            for k, vals in picks.pop(0).items():
                if k in dlg.lists:
                    lst = dlg.lists[k]
                    for i in range(lst.count()): lst.item(i).setCheckState(Qt.Checked if lst.item(i).text() in vals else Qt.Unchecked)
                elif k == 'category': dlg.cat.setCurrentIndex(dlg.cat.findData(vals))
                elif k == 'chars': dlg.ranges['chars'].on.setChecked(True); dlg.ranges['chars'].a.setValue(vals[0]); dlg.ranges['chars'].b.setValue(vals[1])
                elif k == 'remember': dlg.remember.setChecked(vals)
            return QDialog.Accepted
        ui_worksearch.FilterDialog.exec = fake_filter
        try:
            app = app_main.make_app(['x'])
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic'); r = StudioCatalog(data, 'pw-synthetic')
            ids = {}
            for title, kind, genre, author in (('가상 바다 이야기', '일반 방송 드라마', '로맨스', '가상작가 하나'), ('가상 밤의 기록', '웹드라마', '스릴러', '가상작가 둘'),
                                               ('가상 산장', '숏드라마', '로맨스', '가상작가 둘'), ('가상 겨울 편지', '웹드라마', '멜로', '가상작가 하나')):
                id = r.create(title, kind); w = r.open(id); w.update_info({'main_genre': genre, 'author': author}); ids[title] = id
                if title == '가상 산장': w.add_character('도윤재', '윤재'); w.set_favorite(True)
                w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data); settings.set('home_view', 'list')
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents(); mw.go('home'); app.processEvents()
            hp = mw.home; sb = hp.sb
            titles = lambda: [hp._rows[hp.works.item(i).data(Qt.UserRole)]['title'] for i in range(hp.works.count()) if hp.works.item(i).data(Qt.UserRole)]
            self.assertEqual(len(titles()), 4); self.assertEqual(sb.sort.currentData(), 'worked', '작업일 최신순 기본')
            # 실시간 검색 (초성, 인물 별명) + 일치 정보
            sb.q.setText('ㄱㅅㅅㅈ'); sb.timer.timeout.emit(); self.assertEqual(titles(), ['가상 산장'])
            sb.q.setText('윤재'); sb.timer.timeout.emit(); self.assertEqual(titles(), ['가상 산장']); self.assertIn('일치: 인물', hp.works.item(0).text())
            self.assertIn('결과 1개', sb.applied.text())
            sb.q.setText('없는 낱말'); sb.timer.timeout.emit(); self.assertIn('검색 결과가 없습니다', hp.works._empty_hint.text())
            sb.q.clear(); sb.timer.timeout.emit(); self.assertEqual(len(titles()), 4)
            # 필터: 같은 항목 OR, 다른 항목 AND
            picks.append({'types': ['웹드라마'], 'authors': ['가상작가 하나', '가상작가 둘']}); sb.edit_filters(); self.assertEqual(sorted(titles()), ['가상 겨울 편지', '가상 밤의 기록'])
            picks.append({'types': ['웹드라마'], 'main_genres': ['멜로']}); sb.edit_filters(); self.assertEqual(titles(), ['가상 겨울 편지'])
            self.assertIn('유형: 웹드라마', sb.applied.text())
            mw.grab().save(os.path.join(out, 'home_search_filter.png'))
            sb.reset_filters(); self.assertEqual(len(titles()), 4)
            # 정렬: 제목 오름차순, 즐겨찾기 먼저
            sb.sort.setCurrentIndex(sb.sort.findData('title')); sb.dir.setChecked(False)
            self.assertEqual(titles(), ['가상 겨울 편지', '가상 바다 이야기', '가상 밤의 기록', '가상 산장'])
            sb.fav.setChecked(True); self.assertEqual(titles()[0], '가상 산장'); sb.fav.setChecked(False)
            self.assertEqual((settings.get('home_sort'), settings.get('home_sort_desc')), ('title', False), '마지막 정렬 기억')
            # 자유 정렬: 위·아래 이동 자동 저장, 검색 중 변경 제한, 새 작품은 맨 뒤
            sb.sort.setCurrentIndex(sb.sort.findData('free')); first = titles()
            hp.works.setCurrentRow(1); hp.move_selected(-1); self.assertEqual(titles()[0], first[1])
            self.assertEqual(settings.get('work_order')[0], ids[first[1]])
            self.assertEqual(hp.works.dragDropMode(), hp.works.DragDropMode.InternalMove)
            sb.q.setText('가상'); sb.timer.timeout.emit(); self.assertFalse(sb.up.isEnabled()); self.assertEqual(hp.works.dragDropMode(), hp.works.DragDropMode.NoDragDrop)
            before = list(settings.get('work_order')); hp.move_selected(1); self.assertEqual(settings.get('work_order'), before, '검색 중에는 순서 변경 안 됨')
            sb.q.clear(); sb.timer.timeout.emit()
            new = r.create('가상 새 작품', '숏드라마'); hp.refresh(); self.assertEqual(titles()[-1], '가상 새 작품')
            # 검색 조건 저장·적용 (암호화 파일에만, 기기 설정에는 작품 글자 없음)
            sb.q.setText('바다'); sb.timer.timeout.emit(); texts.append('가상 저장 조건'); sb.save_current()
            sb.q.clear(); sb.sort.setCurrentIndex(sb.sort.findData('worked')); sb.timer.timeout.emit(); self.assertEqual(len(titles()), 5)
            c = sb.prefs().saved()[0]; self.assertEqual(c['name'], '가상 저장 조건'); sb.set_state(c); self.assertEqual(titles(), ['가상 바다 이야기'])
            self.assertEqual(sb.sort.currentData(), 'free')
            raw = (Path(data) / 'search.vault').read_bytes(); self.assertNotIn('바다'.encode(), raw)
            # 최근 검색어: 기본 꺼짐 → 저장 안 함, 켜면 저장
            sb.remember_query(); self.assertEqual(sb.prefs().data['recent'], [])
            settings.set('search_recent_on', True); sb.q.setText('산장'); sb.remember_query(); self.assertEqual(sb.prefs().data['recent'], ['산장'])
            # 필터 기억 (선택)
            sb.q.clear(); picks.append({'main_genres': ['로맨스'], 'remember': True}); sb.edit_filters(); self.assertTrue(settings.get('search_remember'))
            settings.save(); dev = json.loads((Path(sdir) / 'device.json').read_text(encoding='utf-8'))
            for word in ('바다', '로맨스', '산장', '가상'): self.assertNotIn(word, json.dumps(dev, ensure_ascii=False), '기기 설정에 작품 글자 없음')
            mw2 = app_main.MainWindow(r, DeviceSettings()); mw2.go('home'); app.processEvents()
            self.assertEqual(mw2.home.sb.filters['main_genres'], ['로맨스']); mw2.close()
            # 휴지통은 따로 검색
            w = r.open(ids['가상 밤의 기록']); w.trash(True); w.save(); w.close()
            hp.sb.filters = ws.empty_filters(); hp.show_trash.setChecked(True); app.processEvents(); self.assertEqual(titles(), ['가상 밤의 기록'])
            sb.q.setText('바다'); sb.timer.timeout.emit(); self.assertEqual(titles(), [])
            hp.show_trash.setChecked(False); sb.q.clear(); sb.timer.timeout.emit()
            hp.view_mode.setCurrentIndex(hp.view_mode.findData('gallery')); app.processEvents(); mw.grab().save(os.path.join(out, 'home_gallery_sort.png'))
        finally:
            for (c, n), v in saved.items(): setattr(c, n, v)


if __name__ == '__main__':
    unittest.main()
