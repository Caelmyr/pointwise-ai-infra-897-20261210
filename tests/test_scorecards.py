from clubpair.specimens import card

from support import DeskCase, example


class TestScorecards(DeskCase):
    def setUp(self):
        super().setUp()
        self.players('A', 'B', 'C', 'D')

    def test_conflicting_id_rolls_batch_back(self):
        self.meet.post('/scores/card', card('g1', 'A', 'B'))
        batch = {'season': 'winter', 'cards': [card('g2', 'B', 'C'), card('g1', 'A', 'B', home=4)]}
        with self.assertRaisesRegex(ValueError, 'already filed'):
            self.meet.post('/scores/batch', batch)
        evidence = self.read('/scores/evidence', limit=120)
        self.assertEqual([row['id'] for row in evidence['games']], ['g1'])
        self.assertEqual(evidence['games'][0]['home'], 1)

    def test_late_file_cutoff_and_void(self):
        self.meet.post('/scores/card', card('late', 'A', 'C', filed=111))
        self.meet.post('/scores/card', card('voided', 'A', 'B', status='void'))
        a = self.read('/scores/evidence', limit=110)
        b = self.read('/scores/evidence', limit=111)
        self.assertEqual(a['filed_later'], 1)
        self.assertEqual(a['excluded'], {'void': 1})
        self.assertFalse(a['games'])
        self.assertEqual([row['id'] for row in b['games']], ['late'])

    def test_repeat_submission_keeps_one_sheet(self):
        one = card('C010', 'A', 'B')
        two = card('C10', 'C', 'D')
        for form in one, two, one:
            self.assertEqual(self.meet.post('/scores/card', form), form)
        rows = self.read('/scores/evidence', limit=100)['games']
        self.assertEqual([item['id'] for item in rows], ['C010', 'C10'])

    def test_same_match_reverse_player_result(self):
        self.meet.post('/scores/card', card('g', 'B', 'D', home=1, away=0))
        head = self.read('/scores/encounter', left='D', right='B', cutoff=100)
        self.assertEqual(head['results'], {'loss': 1})
        perspective = self.read('/scores/player-cards', player='D', limit=100)['cards'][0]
        self.assertEqual((perspective['opponent'], perspective['for'], perspective['against']), ('B', 0, 1))

    def test_friendly_score_has_separate_report(self):
        self.meet.post('/scores/batch', example('matched-cycle'))
        status = self.read('/scores/filings', first=80, last=100)
        self.assertEqual(status['dispositions'], {'league': 4, 'practice': 1})
        self.assertEqual(status['entries'][-1]['report_delay'], 1)
        self.assertEqual(self.read('/scores/evidence', limit=100)['excluded'], {'friendly': 1})

    def test_season_scoped_score_ids(self):
        self.players('A', 'B', season='autumn')
        self.meet.post('/scores/card', card('s', 'A', 'B', season='autumn'))
        self.meet.post('/scores/card', card('s', 'B', 'A'))
        returned = self.read('/scores/evidence', limit=100)['games'][0]
        self.assertEqual((returned['season'], returned['first']), ('winter', 'B'))

    def test_referee_receives_signed_and_void_counts(self):
        self.meet.post('/scores/card', card('s1', 'A', 'B'))
        self.meet.post('/scores/card', card('s2', 'B', 'C', status='void'))
        view = self.read('/scores/referees', first=80, last=80)
        self.assertEqual(view['season'], 'winter')
        self.assertIn('Judge', str(view))
        self.assertEqual(self.read('/scores/filings', first=80, last=80)['dispositions'], {'league': 1, 'voided': 1})
