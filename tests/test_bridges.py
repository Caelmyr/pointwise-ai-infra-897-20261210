from clubpair.specimens import card, permit

from support import DeskCase


class TestBridges(DeskCase):
    def setUp(self):
        super().setUp()
        self.players('A', 'B', 'C')

    def test_booked_does_not_make_signed_evidence(self):
        self.appointment()
        before = self.read('/trials/evidence', number='Trial', cutoff=135)
        self.assertIsNone(before['receipt'])
        with self.assertRaisesRegex(ValueError, 'not confirmed'):
            self.meet.post('/permits/issue', permit('C', at=135, bridge='Trial'))
        self.assertEqual(self.read('/scores/evidence', limit=135)['games'], [])

    def test_score_replay_does_not_charge_or_duplicate(self):
        self.appointment()
        signed = self.score_trial()
        self.assertEqual(signed['fee'], 180)
        self.assertEqual(signed, self.score_trial())
        with self.assertRaisesRegex(ValueError, 'different score'):
            self.score_trial(entrant_score=9)
        self.assertEqual(len(self.read('/scores/evidence', limit=135)['games']), 1)
        self.assertEqual(self.read('/trials/applicant', player='C', cutoff=135)['filed_fees'], 180)

    def test_cannot_file_before_play_or_from_other_judge(self):
        self.appointment()
        for change in ({'at': 134}, {'judge': 'Another'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.score_trial(**change)
        view = self.read('/trials/docket', judge='Judge', first=130, last=140)
        self.assertFalse(view['sessions'][0]['confirmed'])

    def test_enrollment_deadline_and_fee_ceiling(self):
        for change in ({'at': 151}, {'cost': 201}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.appointment(**change)
        self.assertEqual(self.read('/trials/docket', judge='Judge', first=100, last=150)['sessions'], [])

    def test_collision_with_filed_score_stays_unsigned(self):
        self.appointment()
        self.meet.post('/scores/card', card('Trial', 'A', 'B'))
        with self.assertRaisesRegex(ValueError, 'own original'):
            self.score_trial()
        self.assertIsNone(self.read('/trials/evidence', number='Trial', cutoff=135)['receipt'])
        rows = self.read('/scores/evidence', limit=135)['games']
        self.assertEqual(rows[0]['first'], 'A')

    def test_applicant_view_excludes_future_filing(self):
        self.appointment()
        self.score_trial(at=138)
        waiting = self.read('/trials/applicant', player='C', cutoff=136)
        filed = self.read('/trials/applicant', player='C', cutoff=138)
        self.assertEqual(waiting['trials'][0]['state'], 'awaiting_signature')
        self.assertEqual(waiting['filed_fees'], 0)
        self.assertEqual(filed['trials'][0]['state'], 'filed')
        self.assertEqual(filed['filed_fees'], 180)

    def test_conflicting_appointments_do_not_double_book_official(self):
        self.appointment()
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            self.appointment(session='Other', entrant='A')
        view = self.read('/trials/docket', judge='Judge', first=135, last=135)
        self.assertEqual([item['session'] for item in view['sessions']], ['Trial'])

    def test_budget_reserves_appointments_without_counting_replay(self):
        initial = self.appointment()
        self.assertEqual(initial, self.appointment())
        snapshot = self.read('/trials/budget', player='C')
        self.assertEqual(snapshot['committed'], 180)
        self.assertEqual(snapshot['available'], 20)
        self.assertEqual(snapshot['filed'], 0)
        with self.assertRaisesRegex(ValueError, 'commitments'):
            self.appointment(session='Second', at=140, cost=21)
        self.appointment(session='Second', at=140, cost=20)
        self.score_trial()
        closed = self.read('/trials/budget', player='C')
        self.assertEqual(closed['appointments'], 2)
        self.assertEqual(closed['filed'], 180)
        self.assertEqual(closed['available'], 0)
