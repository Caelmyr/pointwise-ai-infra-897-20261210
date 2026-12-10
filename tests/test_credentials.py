from clubpair.specimens import board, permit

from support import DeskCase


class TestCredentials(DeskCase):
    def setUp(self):
        super().setUp()
        self.players('A', 'B', 'C')

    def test_issuance_replay_keeps_same_mark(self):
        form = permit('C')
        first = self.meet.post('/permits/issue', form)
        self.assertEqual(self.meet.post('/permits/issue', form), first)
        with self.assertRaisesRegex(ValueError, 'different permit'):
            self.meet.post('/permits/issue', form | {'hall': 'Studio'})
        self.assertEqual(self.read('/book/member-use', player='C')['permit']['mark'], first['mark'])

    def test_another_player_cannot_use_bridge_to_gain_ranking(self):
        self.appointment()
        self.score_trial()
        with self.assertRaisesRegex(ValueError, 'another entrant'):
            self.meet.post('/permits/issue', permit('A', at=135, bridge='Trial'))
        applied = self.meet.post('/permits/issue', permit('C', at=135, bridge='Trial'))
        self.assertEqual((applied['proof']['kind'], applied['fee']), ('challenge', 180))

    def test_home_permit_cannot_claim_ranked_bridge(self):
        with self.assertRaisesRegex(ValueError, 'home permit'):
            self.meet.post('/permits/issue', permit('C', mode='home', bridge='Trial'))
        home = self.meet.post('/permits/issue', permit('C', mode='home', hall='Club'))
        self.assertEqual(home['fee'], 0)
        self.assertEqual(home['proof']['kind'], 'registrar')

    def test_previous_season_mark_rejected(self):
        self.players('A', 'B', season='autumn')
        wrong = self.meet.post('/permits/issue', permit('A', season='autumn'))['mark']
        right = self.meet.post('/permits/issue', permit('B'))['mark']
        self.meet.post('/floor/fixture', board('Ordinary', 'A', 'B'))
        with self.assertRaisesRegex(ValueError, 'another season'):
            self.sign(wrong, right)
        self.assertIsNone(self.read('/book/member-use', player='B')['assignment'])

    def test_desk_scope_as_of_issuance(self):
        self.meet.post('/permits/issue', permit('C', at=131))
        for at, state in ((130, 'unissued'), (131, 'open'), (150, 'open'), (151, 'expired')):
            with self.subTest(at=at):
                self.assertEqual(self.read('/permits/desk', player='C', at=at)['state'], state)

    def test_inventory_recognizes_charge_at_actual_issuance(self):
        self.appointment()
        self.score_trial()
        self.meet.post('/permits/issue', permit('A'))
        self.meet.post('/permits/issue', permit('C', at=136, bridge='Trial'))
        early = self.read('/permits/proofs', mode='ranked', at=135)
        late = self.read('/permits/proofs', mode='ranked', at=151)
        self.assertEqual(early['recorded_fees'], 0)
        self.assertEqual(late['recorded_fees'], 180)
        self.assertTrue(late['evidence']['challenge'][0]['expired'])

    def test_scope_checks_use_against_historical_minute(self):
        self.meet.post('/members/enroll', {'season': 'winter', 'player': 'D', 'club': 'Cedar', 'entered': 100,
                                             'due': 150, 'anchor': 0, 'max_fee': 0})
        left = self.meet.post('/permits/issue', permit('A'))['mark']
        right = self.meet.post('/permits/issue', permit('B'))['mark']
        self.meet.post('/permits/issue', permit('D', mode='home'))
        self.meet.post('/floor/fixture', board('Ordinary', 'A', 'B'))
        self.sign(left, right, at=120)
        earlier = self.read('/permits/scope', hall='League', mode='ranked', at=119)
        later = self.read('/permits/scope', hall='League', mode='ranked', at=120)
        self.assertEqual(earlier['can_scan'], ['A', 'B'])
        self.assertEqual(earlier['other_mode'], ['D'])
        self.assertEqual(later['can_scan'], [])
        self.assertEqual([item['state'] for item in later['unavailable']], ['seated', 'seated'])
