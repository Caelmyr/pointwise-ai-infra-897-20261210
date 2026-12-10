from clubpair.probes import partitions, throughput
from clubpair.specimens import card
from clubpair.standings import randomized_scores

from support import DeskCase, example


class TestStandings(DeskCase):
    def setUp(self):
        super().setUp()
        self.players('A', 'B', 'C', 'D')

    def test_empty_result_is_unrated(self):
        empty = self.read('/reports/standings', cutoff=130)
        self.assertEqual(empty['scorecards'], 0)
        for row in empty['members'].values():
            self.assertEqual(row['games'], 0)
            self.assertIsNone(row['results_fraction'])

    def test_identical_marginals_for_distinct_scorecards(self):
        views, cards = [], []
        for sample in ('matched-cycle', 'separate-tables'):
            new_season = sample.title()
            self.players('A', 'B', 'C', 'D', season=new_season)
            form = example(sample)
            self.meet.post('/scores/batch', {'season': new_season, 'cards': [item | {'season': new_season} for item in form['cards']]})
            views.append(self.read('/reports/standings', season=new_season, cutoff=100)['members'])
            games = self.read('/scores/evidence', season=new_season, limit=100)['games']
            cards.append({(item['first'], item['second']) for item in games})
        self.assertEqual(views[0], views[1])
        self.assertNotEqual(cards[0], cards[1])
        self.assertEqual(views[1]['C']['results_fraction'], [1, 2])

    def test_exact_sorted_ties_and_empty(self):
        self.meet.post('/scores/card', card('draw', 'A', 'C', home=2, away=2))
        result = self.read('/reports/ranking', cutoff=120, minimum=1)
        self.assertEqual([row['rank'] for row in result['rows']], [1, 1])
        self.assertEqual([row['player'] for row in result['rows']], ['A', 'C'])
        self.assertEqual(result['awaiting_games'], ['B', 'D'])

    def test_balance_and_delta_across_cutoff(self):
        self.meet.post('/scores/card', card('later', 'A', 'D', filed=101, home=2))
        view = self.read('/reports/balance', cutoff=101)
        self.assertTrue(view['balanced_points'] and view['paired_games'] and view['paired_results'])
        self.assertEqual(view['dispositions']['entries'], 2)
        form = self.read('/reports/compare', player='D', before=100, after=101)
        self.assertEqual(form['changes']['losses'], 1)
        self.assertEqual(form['changes']['score_against'], 2)

    def test_partitioned_totals_are_exact(self):
        for count, chunks in ((1, 17), (190, 1), (197, 13)):
            with self.subTest(count=count, chunks=chunks):
                result = partitions(count, 29, chunks)
                self.assertTrue(result['exact'] and result['balanced'])

    def test_seed_is_local_and_repeatable(self):
        control = randomized_scores(24, 3)
        randomized_scores(51, 22)
        self.assertEqual(control, randomized_scores(24, 3))
        self.assertNotEqual(control, randomized_scores(24, 4))
        self.assertEqual(throughput(4, 2, 1)['player_rows'], 8)

    def test_arrival_order_does_not_reorder_form(self):
        self.meet.post('/scores/card', card('two', 'A', 'B', played=72, filed=80))
        self.meet.post('/scores/card', card('one', 'C', 'A', played=71, filed=81))
        self.assertEqual([item['id'] for item in self.read('/scores/evidence', limit=81)['games']], ['one', 'two'])
        summary = self.read('/reports/standings', cutoff=100)
        self.assertEqual(summary['members']['A']['results_fraction'], [1, 2])

    def test_training_cards_never_add_visible_player_scores(self):
        baseline = self.read('/reports/standings', cutoff=130)
        self.meet.post('/scores/card', card('friendly', 'A', 'B', kind='friendly', home=12, away=21))
        self.meet.post('/scores/card', card('voided', 'C', 'D', status='void', home=15, away=19))
        self.assertEqual(self.read('/reports/standings', cutoff=130), baseline)
        player = self.read('/scores/player-cards', player='A', limit=130)['cards']
        self.assertEqual(player[0]['for'], 12)
        self.assertEqual(player[0]['kind'], 'friendly')
