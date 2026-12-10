from contextlib import redirect_stdout
from io import StringIO
from json import loads
from pathlib import Path

from clubpair.__main__ import main
from clubpair.league import check_in, ranked_pair, seat_with_anchor
from clubpair.meet import Meet

from support import DeskCase, example


class LeagueBook(DeskCase):
    def build(self, results):
        for form in example('members'):
            self.meet.post('/members/enroll', form)
        self.meet.post('/scores/batch', example(results))

    def review(self, player, at):
        return self.meet.get('/league/review', {'season': 'winter', 'player': player, 'at': at})

    def second_book(self, results):
        other = Meet(Path(self.home.name) / 'second.db')
        for form in example('members'):
            other.post('/members/enroll', form)
        other.post('/scores/batch', example(results))
        return other


class TestSameRecordDifferentVerdicts(LeagueBook):
    def test_identical_standings_allow_different_destinations(self):
        self.build('matched-cycle')
        other = self.second_book('separate-tables')
        here = self.read('/reports/standings', cutoff=100)['members']
        there = other.get('/reports/standings', {'season': 'winter', 'cutoff': 100})['members']
        for player in ('A', 'B', 'C', 'D'):
            self.assertEqual((here[player]['wins'], here[player]['losses']), (1, 1))
            self.assertEqual(here[player], there[player])
        cycle = self.review('C', 100)
        self.assertTrue(cycle['eligible'])
        self.assertEqual(cycle['opponents'], ['B', 'D'])
        self.assertEqual(cycle['route'], {'players': ['C', 'B', 'A'], 'games': ['S2', 'S1']})
        self.assertEqual(cycle['disposition'], {'plan': 'ranked', 'bridge': None, 'fee': 0})
        separate = other.get('/league/review', {'season': 'winter', 'player': 'C', 'at': 100})
        self.assertFalse(separate['eligible'])
        self.assertEqual(separate['opponents'], ['D'])
        self.assertEqual(separate['opponent_count'], 1)
        self.assertIsNone(separate['route'])
        for verdict in (cycle, separate):
            self.assertEqual(verdict['valid_rated_games'], 4)
            self.assertEqual(verdict['excluded'], {'friendly': 1})
            self.assertEqual(verdict['filed_later'], 0)


class TestMatchedCycleSeating(LeagueBook):
    def setUp(self):
        super().setUp()
        self.build('matched-cycle')

    def test_flow_issues_same_day_permit_and_seats_pair(self):
        context = seat_with_anchor(self.meet, 'winter', 'C', 100)
        self.assertTrue(context['ready'])
        seating = context['seating']
        self.assertEqual(seating['players'], ['C', 'A'])
        self.assertEqual((seating['hall'], seating['mode'], seating['at']), ('League', 'ranked', 100))
        self.assertTrue(seating['counts_for_league'])
        self.assertEqual(seating['total_fee'], 0)
        permit = self.read('/book/member-use', player='C')['permit']
        self.assertEqual(permit['proof'], {'kind': 'registrar', 'label': 'Desk'})
        self.meet = Meet(self.path)
        proof = self.read('/book/pair-proof', board='L1')
        self.assertEqual([(item['seat'], item['player']) for item in proof['bindings']], [(1, 'C'), (2, 'A')])
        self.assertEqual(proof['receipt'], seating)


class TestSeparateTablesTrialDefault(LeagueBook):
    def setUp(self):
        super().setUp()
        self.build('separate-tables')

    def test_default_disposition_is_referee_trial_then_ranked(self):
        first = self.review('C', 100)
        self.assertFalse(first['eligible'])
        self.assertEqual(first['disposition']['plan'], 'trial')
        self.assertEqual(first['disposition']['available_fee'], 200)
        attempt = seat_with_anchor(self.meet, 'winter', 'C', 100)
        self.assertFalse(attempt['ready'])
        with self.assertRaises(LookupError):
            self.read('/permits/desk', player='C', at=100)
        booked = self.meet.post('/trials/book', example('trial-c'))
        self.assertEqual(booked['cost'], 180)
        waiting = self.review('C', 100)
        self.assertFalse(waiting['eligible'])
        self.assertEqual(waiting['disposition']['plan'], 'await_trial')
        with self.assertRaisesRegex(ValueError, 'not confirmed'):
            self.meet.post('/permits/issue', {'season': 'winter', 'player': 'C', 'mode': 'ranked',
                                              'hall': 'League', 'registrar': 'Desk', 'at': 135,
                                              'bridge': 'BridgeCB'})
        receipt = self.meet.post('/trials/file', example('trial-result'))
        self.assertEqual((receipt['confirmed'], receipt['fee']), (135, 180))
        second = self.review('C', 135)
        self.assertTrue(second['eligible'])
        self.assertEqual(second['opponents'], ['B', 'D'])
        self.assertEqual(second['route'], {'players': ['C', 'B', 'A'], 'games': ['BridgeCB', 'S1']})
        self.assertEqual(second['disposition'], {'plan': 'ranked', 'bridge': 'BridgeCB', 'fee': 180})
        context = seat_with_anchor(self.meet, 'winter', 'C', 135)
        seating = context['seating']
        self.assertEqual(seating['players'], ['C', 'A'])
        self.assertEqual((seating['at'], seating['total_fee']), (135, 180))
        self.assertTrue(seating['counts_for_league'])
        permit = self.read('/book/member-use', player='C')['permit']
        self.assertEqual(permit['proof']['kind'], 'challenge')
        self.assertEqual(permit['proof']['label'], 'BridgeCB')
        self.assertEqual(permit['fee'], 180)
        closeout = self.read('/book/closeout', hall='League', start=100, end=150)
        self.assertEqual(closeout['paired'], {'ranked': 1})
        self.assertEqual(closeout['fees'], {'ranked': 180})

    def test_wrong_mark_rejected_then_correct_pair_replays(self):
        self.meet.post('/trials/book', example('trial-c'))
        self.meet.post('/trials/file', example('trial-result'))
        context = ranked_pair(self.meet, 'winter', 'C', 135, 'League', 'L1')
        self.assertTrue(context['ready'])
        marks = context['marks']
        self.meet = Meet(self.path)
        wrong = self.meet.post('/permits/issue', {'season': 'winter', 'player': 'D2', 'mode': 'ranked',
                                                  'hall': 'League', 'registrar': 'Desk', 'at': 135,
                                                  'bridge': None})
        with self.assertRaisesRegex(ValueError, 'seat 2.*assigned player A'):
            check_in(self.meet, 'winter', 'L1', marks['C'], wrong['mark'], 135)
        proof = self.read('/book/pair-proof', board='L1')
        self.assertIsNone(proof['receipt'])
        self.assertEqual(proof['bindings'], [])
        for player in ('C', 'A', 'D2'):
            self.assertIsNone(self.read('/book/member-use', player=player)['assignment'])
        for player in ('C', 'A'):
            self.assertEqual(self.read('/permits/desk', player=player, at=135)['state'], 'open')
        seating = check_in(self.meet, 'winter', 'L1', marks['C'], marks['A'], 135)
        self.assertEqual(seating['players'], ['C', 'A'])
        self.meet = Meet(self.path)
        replay = check_in(self.meet, 'winter', 'L1', marks['C'], marks['A'], 135)
        self.assertEqual(replay, seating)
        proof = self.read('/book/pair-proof', board='L1')
        self.assertEqual([(item['seat'], item['player']) for item in proof['bindings']], [(1, 'C'), (2, 'A')])
        self.assertEqual(proof['receipt'], seating)
        self.assertEqual(self.read('/floor/receipt', board='L1'), seating)


class TestLeagueCommand(LeagueBook):
    def run_league(self, *argv):
        stream = StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main(['--book', str(self.path), *argv]), 0)
        return loads(stream.getvalue())

    def test_cli_seats_player_with_reference(self):
        self.build('matched-cycle')
        data = self.run_league('league', '--player', 'C', '--at', '100')
        self.assertTrue(data['ready'])
        self.assertEqual(data['seating']['players'], ['C', 'A'])
        self.assertEqual(data['seating']['total_fee'], 0)
        verdict = self.run_league('read', '/league/review', 'season=winter', 'player=C', 'at=100')
        self.assertTrue(verdict['eligible'])
        self.assertEqual(verdict['disposition']['plan'], 'ranked')

    def test_cli_reports_default_disposition_without_seating(self):
        self.build('separate-tables')
        data = self.run_league('league', '--player', 'C', '--at', '100')
        self.assertFalse(data['ready'])
        self.assertEqual(data['disposition']['plan'], 'trial')
        with self.assertRaises(LookupError):
            self.read('/permits/desk', player='C', at=100)
