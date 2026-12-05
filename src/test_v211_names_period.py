"""v2.11 이름 모음집 기간 필터(최근 수정). 가상 데이터만."""
import unittest
from datetime import datetime, timezone
import nameview as nv

NOW = datetime(2026, 12, 5, tzinfo=timezone.utc)
ROWS = [{'name': '가상A', 'status': '미사용', 'modified': '2026-12-03T00:00:00+00:00'},
        {'name': '가상B', 'status': '미사용', 'modified': '2026-11-01T00:00:00+00:00'},
        {'name': '가상C', 'status': '미사용', 'modified': ''}]


class Period(unittest.TestCase):
    def test_days(self):
        n = lambda d: [r['name'] for r in nv.filter_rows(ROWS, days=d, now=NOW)]
        self.assertEqual(n(0), ['가상A', '가상B', '가상C']); self.assertEqual(n(7), ['가상A'])
        self.assertEqual(n(30), ['가상A']); self.assertEqual(n(365), ['가상A', '가상B'])


if __name__ == '__main__': unittest.main()
