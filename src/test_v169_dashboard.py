"""v1.69 시작 화면 작품 현황·카드 순서·홈 단축키(2-9): 전체 통계·집필 중·즐겨찾기·고정·진행률·가까운 목표일·최근 백업·저장 공간,
카드 표시/숨김/순서/기본값, Ctrl+F 목록 검색·Ctrl+D 복제·Ctrl+Shift+B 백업. 가상 데이터만."""
import os, tempfile, unittest
from datetime import date
from pathlib import Path
from unittest import mock
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import dashboard


def row(id, title, **k):
    return {'id': id, 'title': title, 'status': k.get('status', '기획 중'), 'favorite': k.get('fav', False), 'pinned': k.get('pin', False),
            'archived': k.get('arch', False), 'num': {'chars': k.get('chars', 0), 'episodes': k.get('eps', 0)},
            'prog': {'percent': k.get('pct')}, 'search': {'target_date': k.get('due')}}


class Logic(unittest.TestCase):
    def test_summary(self):
        rows = [row('a', '가상A', status='집필 중', fav=True, chars=1200, eps=2, pct=50.0, due='2026-12-10'),
                row('b', '가상B', pin=True, chars=300, eps=1, pct=10.0, due='2026-12-01'),
                row('c', '가상C', status='완결', due='2026-11-01'), row('d', '가상D', arch=True, chars=999, eps=9)]
        s = {k: (t, w) for k, _n, t, w in dashboard.summary(rows, today=date(2026, 12, 3), last_backup_text='어제', free_text='10 GB', used_text='1 MB')}
        self.assertEqual(s['stats'][0], '작품 3개 (보관함 1개) · 회차 3개 · 글자 1,500자')                    # 보관함은 따로
        self.assertEqual(s['writing'], ('1개 · 가상A', 'a')); self.assertEqual(s['favorite'][1], 'a'); self.assertEqual(s['pinned'], ('1개 · 가상B', 'b'))
        self.assertEqual(s['progress'], ('평균 30% (2개 작품) · 가장 높은 작품 가상A 50%', 'a'))
        self.assertEqual(s['deadline'], ('가상B 2026-12-01 (2일 지남) · 목표일 있는 작품 2개', 'b'))          # 완결 작품 제외
        self.assertEqual(s['backup'][0], '어제'); self.assertIn('10 GB', s['storage'][0])
        s = {k: t for k, _n, t, _w in dashboard.summary([], today=date(2026, 12, 3))}
        self.assertIn('아직 백업이 없습니다', s['backup']); self.assertIn('없습니다', s['deadline'])
        many = [row(str(i), f'가상{i}', fav=True) for i in range(5)]
        self.assertTrue(dashboard.summary(many)[2][2].endswith('외 2개'))

    def test_order(self):
        self.assertEqual(dashboard.clean_order([]), list(dashboard.CARD_KEYS))
        self.assertEqual(dashboard.clean_order(['todo', 'x', 'todo', 'last']), ['todo', 'last', 'recent', 'overview', 'today', 'memo'])

    def test_no_network(self):
        src = (Path(__file__).parent / 'dashboard.py').read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_home(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QMessageBox
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        a = r.create('가상 현황 A', '웹드라마'); b = r.create('가상 현황 B', '웹드라마')
        w = r.open(a); w.set_status('집필 중'); w.set_favorite(True); w.update_info({'target_date': '2099-01-01'}); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1100); mw.show(); app.processEvents(); hp = mw.home; hp.refresh()
        lines = {hp.overview.item(i).data(Qt.UserRole + 1): hp.overview.item(i) for i in range(hp.overview.count())}
        self.assertEqual(set(lines), {'stats', 'writing', 'favorite', 'pinned', 'progress', 'deadline', 'backup', 'storage'})
        self.assertIn('가상 현황 A', lines['writing'].text()); self.assertEqual(lines['deadline'].data(Qt.UserRole), a)
        self.assertRegex(lines['backup'].text(), r'최근 백업: \d{4}-\d{2}-\d{2}')                       # 저장 시 하루 1회 자동 백업
        st.set('home_hidden', []); hp.apply_hidden()     # 기본은 일부 카드 숨김 → 순서 시험은 모두 켠 상태에서
        # 카드 순서: 기본은 마지막 작품이 첫 칸
        pos = lambda k: hp.card_grid.getItemPosition(hp.card_grid.indexOf(hp.home_cards[k]))[:2]
        self.assertEqual(pos('last'), (0, 0)); self.assertEqual(pos('overview'), (0, 2))
        saved = QDialog.exec
        def ex(dlg):
            _, lst, move = hp._card_dialog
            keys = lambda: [lst.item(i).data(Qt.UserRole) for i in range(lst.count())]
            lst.setCurrentRow(keys().index('overview')); move(-1); move(-1); move(-1)           # 맨 앞까지(위쪽 고정 카드는 못 넘음)
            self.assertEqual(keys()[:3], ['status', 'detail', 'overview'])
            lst.item(keys().index('memo')).setCheckState(Qt.Unchecked)
            dlg.resize(420, 480); dlg.grab().save(os.path.join(out, 'home_card_order.png')); return QDialog.Accepted
        QDialog.exec = ex
        try: hp.card_settings()
        finally: QDialog.exec = saved
        self.assertEqual(st.get('home_card_order')[:2], ['overview', 'last']); self.assertIn('memo', st.get('home_hidden'))
        self.assertEqual(pos('overview'), (0, 0)); self.assertTrue(hp.home_cards['memo'].isHidden())
        self.assertEqual(pos('todo'), (1, 1))                                                             # 숨긴 카드 자리는 비우지 않음
        app.processEvents(); mw.grab().save(os.path.join(out, 'home_overview.png'))
        # 단축키: Ctrl+F → 목록 검색창, Ctrl+D 복제, Ctrl+Shift+B 백업
        mw.activateWindow(); app.processEvents(); mw.find_dispatch(); self.assertTrue(hp.sb.q.hasFocus() or app.focusWidget() is hp.sb.q)
        with mock.patch.object(hp, 'duplicate_selected') as dup, mock.patch.object(hp, 'backup_selected') as bk:
            from PySide6.QtGui import QShortcut
            keys = {s.key().toString(): s for s in hp.findChildren(QShortcut)}
            self.assertIn('Ctrl+D', keys); self.assertIn('Ctrl+Shift+B', keys); self.assertIn('Ctrl+A', keys)
        hp.works.setFocus(); keys['Ctrl+A'].activated.emit(); self.assertEqual(len(hp.works.selectedItems()), hp.works.count())
        mw.flush_all(); mw.close(); st.save()
        self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
