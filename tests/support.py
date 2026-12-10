from json import loads
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from clubpair.meet import Meet
from clubpair.specimens import board, checkin, member, permit


EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


def example(filename):
    return loads((EXAMPLES / (filename + '.json')).read_text(encoding='utf-8'))


class DeskCase(TestCase):
    def setUp(self):
        self.home = TemporaryDirectory(prefix='chess-check-')
        self.addCleanup(self.home.cleanup)
        self.path = Path(self.home.name) / 'window.sqlite'
        self.meet = Meet(self.path)

    def read(self, path, **params):
        return self.meet.get(path, {'season': 'winter', **params})

    def players(self, *names, season='winter'):
        for player in names:
            form = member(player, anchor=int(player == 'A'), season=season)
            self.meet.post('/members/enroll', form)

    def appointment(self, **changes):
        form = {'season': 'winter', 'session': 'Trial', 'entrant': 'C', 'partner': 'B', 'judge': 'Judge',
                'booked': 100, 'at': 135, 'cost': 180}
        return self.meet.post('/trials/book', form | changes)

    def score_trial(self, **changes):
        form = {'season': 'winter', 'session': 'Trial', 'judge': 'Judge', 'at': 135,
                'entrant_score': 1, 'partner_score': 0}
        return self.meet.post('/trials/file', form | changes)

    def ranked_fixture(self):
        self.players('A', 'E', 'D')
        permits = [self.meet.post('/permits/issue', permit(name)) for name in ('A', 'E', 'D')]
        self.meet.post('/floor/fixture', board('Ordinary', 'A', 'E'))
        return tuple(item['mark'] for item in permits)

    def sign(self, first, second, **changes):
        return self.meet.post('/floor/admit', checkin('Ordinary', first, second, **changes))
