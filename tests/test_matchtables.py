from concurrent.futures import ThreadPoolExecutor

from clubpair.meet import Meet
from clubpair.specimens import board, checkin, member, permit

from support import DeskCase


class TestMatchtables(DeskCase):
    def test_wrong_same_mode_mark_keeps_both_seats_empty(self):
        left, right, wrong = self.ranked_fixture()
        self.meet = Meet(self.path)
        with self.assertRaisesRegex(ValueError, 'seat 2.*assigned player E'):
            self.sign(left, wrong)
        proof = self.read('/book/pair-proof', board='Ordinary')
        self.assertIsNone(proof['receipt'])
        self.assertEqual(proof['bindings'], [])
        for player in ('A', 'E', 'D'):
            self.assertIsNone(self.read('/book/member-use', player=player)['assignment'])
        self.assertEqual(self.sign(left, right)['players'], ['A', 'E'])

    def test_existing_receipt_is_replayed_after_reopening(self):
        left, right, _ = self.ranked_fixture()
        receipt = self.sign(left, right)
        self.meet = Meet(self.path)
        self.assertEqual(self.sign(left, right), receipt)
        self.assertEqual(self.read('/floor/receipt', board='Ordinary'), receipt)
        with self.assertRaisesRegex(ValueError, 'already seated'):
            self.sign(right, left)

    def test_opening_and_closing_are_inclusive(self):
        left, right, _ = self.ranked_fixture()
        with self.assertRaisesRegex(ValueError, 'not accepting'):
            self.sign(left, right, at=99)
        self.assertEqual(self.sign(left, right, at=150)['at'], 150)

    def test_fixture_with_overlapping_player_rejected(self):
        self.ranked_fixture()
        with self.assertRaisesRegex(ValueError, 'overlaps'):
            self.meet.post('/floor/fixture', board('Other', 'A', 'D', opens=130, closes=140))
        work = self.read('/floor/lane', hall='League', cutoff=130)
        self.assertEqual([(item['board'], item['state']) for item in work['boards']], [('Ordinary', 'ready')])

    def test_same_permit_cannot_fill_both_roles(self):
        left, _, _ = self.ranked_fixture()
        with self.assertRaisesRegex(ValueError, 'each seat'):
            self.sign(left, left)
        self.assertEqual(self.read('/book/pair-proof', board='Ordinary')['bindings'], [])

    def test_concurrent_identical_scans_record_one_pair(self):
        left, right, _ = self.ranked_fixture()
        scan = checkin('Ordinary', left, right)
        with ThreadPoolExecutor(max_workers=2) as team:
            results = list(team.map(lambda _: Meet(self.path).post('/floor/admit', scan), range(2)))
        self.assertEqual(results[0], results[1])
        self.assertEqual(len(self.read('/book/pair-proof', board='Ordinary')['bindings']), 2)

    def test_call_sheet_distinguishes_wrong_hall_and_unsigned(self):
        self.players('A', 'E')
        self.meet.post('/permits/issue', permit('A', hall='Annex'))
        self.meet.post('/floor/fixture', board('Ordinary', 'A', 'E'))
        todo = self.read('/floor/call-sheet', hall='League', at=122)['to_call']
        self.assertEqual(todo[0]['pending'], [{'player': 'A', 'reason': 'wrong hall or game type'},
                                               {'player': 'E', 'reason': 'unsigned'}])

    def test_local_pair_serializes_practice_scope(self):
        self.players('H', 'C')
        self.meet.post('/members/enroll', member('Visitor', 'Other'))
        first = self.meet.post('/permits/issue', permit('C', mode='home', hall='Club'))
        second = self.meet.post('/permits/issue', permit('H', mode='home', hall='Club'))
        with self.assertRaisesRegex(ValueError, 'same club'):
            self.meet.post('/floor/fixture', board('VisitorPair', 'C', 'Visitor', mode='home', hall='Club'))
        self.meet.post('/floor/fixture', board('Practice', 'C', 'H', mode='home', hall='Club'))
        scan = checkin('Practice', first['mark'], second['mark'])
        outbound = self.meet.post('/floor/admit', scan)
        self.assertEqual(outbound['players'], ['C', 'H'])
        self.assertFalse(outbound['counts_for_league'])
        self.assertEqual(outbound['total_fee'], 0)
        self.assertEqual(self.read('/book/closeout', hall='Club', start=90, end=110)['paired'], {'home': 1})
