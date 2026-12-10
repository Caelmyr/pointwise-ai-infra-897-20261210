from dataclasses import dataclass
from fractions import Fraction
from random import Random

from ..roster import natural


@dataclass(frozen=True, slots=True)
class Record:
    wins: int = 0
    losses: int = 0
    draws: int = 0
    scored: int = 0
    yielded: int = 0

    def add(self, scored, yielded):
        return Record(self.wins + (scored > yielded), self.losses + (scored < yielded),
                      self.draws + (scored == yielded), self.scored + scored, self.yielded + yielded)

    def merge(self, other):
        return Record(self.wins + other.wins, self.losses + other.losses, self.draws + other.draws,
                      self.scored + other.scored, self.yielded + other.yielded)

    def expose(self):
        total = self.wins + self.losses + self.draws
        decimal = Fraction(2 * self.wins + self.draws, 2 * total) if total else None
        return {'games': total, 'wins': self.wins, 'losses': self.losses, 'draws': self.draws,
                'score_for': self.scored, 'score_against': self.yielded,
                'results_fraction': [decimal.numerator, decimal.denominator] if decimal is not None else None}


def distribute(games):
    board = {}
    for first, second, home, away in games:
        board[first] = board.get(first, Record()).add(home, away)
        board[second] = board.get(second, Record()).add(away, home)
    return board


def randomized_scores(size, seed):
    natural(size, 'samples', 1, 1000000)
    local = Random(seed)
    fixtures = []
    for _ in range(size):
        first, second = local.sample(range(36), 2)
        points = local.randrange(9), local.randrange(9)
        fixtures.append((f'M-{first}', f'M-{second}', *points))
    return fixtures
