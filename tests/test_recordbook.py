from sqlite3 import OperationalError

from clubpair.meet import Meet

from support import DeskCase


class TestRecordbook(DeskCase):
    def test_closeout_includes_only_recorded_pairs(self):
        left, right, _ = self.ranked_fixture()
        self.assertEqual(self.read('/book/closeout', hall='League', start=100, end=150)['entries'], [])
        receipt = self.sign(left, right, at=115)
        view = self.read('/book/closeout', hall='League', start=115, end=150)
        self.assertEqual(view['paired'], {'ranked': 1})
        self.assertEqual(view['fees'], {'ranked': 0})
        self.assertEqual(view['entries'][0]['checkin'], receipt['checkin'])
        self.assertEqual(self.read('/book/closeout', hall='League', start=100, end=114)['entries'], [])

    def test_reopening_preserves_both_bindings_and_seat_order(self):
        left, right, _ = self.ranked_fixture()
        receipt = self.sign(left, right)
        self.meet = Meet(self.path)
        left_used = self.read('/book/member-use', player='A')
        right_used = self.read('/book/member-use', player='E')
        self.assertEqual(left_used['assignment'], {'board': 'Ordinary', 'seat': 1, 'at': 100})
        self.assertEqual(right_used['assignment']['seat'], 2)
        self.assertEqual(self.read('/book/pair-proof', board='Ordinary')['receipt'], receipt)

    def test_read_transaction_disallows_writes(self):
        with self.meet.book.transaction() as db:
            with self.assertRaises(OperationalError):
                db.execute('DELETE FROM members')

    def test_failed_atomic_write_leaves_before_image(self):
        self.players('A')
        with self.assertRaisesRegex(RuntimeError, 'stop'):
            with self.meet.book.transaction(writes=True) as db:
                db.execute('DELETE FROM members')
                raise RuntimeError('stop')
        self.assertEqual(self.read('/members/reference')['reference'], 'A')

    def test_reconciliation_diagnoses_incomplete_storage(self):
        left, right, _ = self.ranked_fixture()
        self.sign(left, right)
        self.assertEqual(self.read('/book/reconcile', hall='League')['issues'], [])
        with self.meet.book.transaction(writes=True) as db:
            db.execute('DELETE FROM used_permits WHERE mark=?', (right,))
        damaged = self.read('/book/reconcile', hall='League')
        self.assertEqual(damaged['receipts'], 1)
        self.assertEqual({item['reason'] for item in damaged['issues']},
                         {'named seat disagrees with assignment', 'scanned mark disagrees with assignment'})

    def test_hidden_mark_reports_until_used(self):
        left, right, _ = self.ranked_fixture()
        early = self.read('/book/member-use', player='A')
        self.assertIsNone(early['assignment'])
        self.sign(left, right, at=118)
        later = self.read('/book/member-use', player='A')
        self.assertEqual(later['permit']['mark'], early['permit']['mark'])
        self.assertEqual(later['assignment']['at'], 118)

    def test_reject_future_schema_instead_of_modifying(self):
        with self.meet.book.transaction(writes=True) as db:
            db.execute('PRAGMA user_version=99')
        with self.assertRaisesRegex(ValueError, 'newer'):
            Meet(self.path)
        with self.meet.book.transaction() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 99)
