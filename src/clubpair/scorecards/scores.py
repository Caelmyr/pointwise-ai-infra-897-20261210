from dataclasses import asdict, dataclass

from ..roster import label, natural, option


@dataclass(frozen=True, slots=True)
class Game:
    id: str
    season: str
    first: str
    second: str
    official: str
    kind: str
    status: str
    played: int
    filed: int
    home: int
    away: int

    @classmethod
    def parse(cls, row):
        if set(row) != set(cls.__dataclass_fields__):
            raise ValueError('score sheet fields do not match club form')
        first, second = label(row['first'], 'first player'), label(row['second'], 'second player')
        if first == second:
            raise ValueError('a player cannot be their own opponent')
        played = natural(row['played'], 'played minute')
        return cls(label(row['id'], 'score id'), label(row['season'], 'season'), first, second,
                   label(row['official'], 'official'), option(row['kind'], 'game class', ('rated', 'friendly')),
                   option(row['status'], 'score status', ('accepted', 'void')), played,
                   natural(row['filed'], 'filed minute', played), natural(row['home'], 'first points', 0, 99),
                   natural(row['away'], 'second points', 0, 99))

    def details(self):
        return asdict(self)

    def qualifies(self, cutoff):
        return self.filed <= cutoff and self.status == 'accepted' and self.kind == 'rated'


def outcome(first, other):
    return 'win' if first > other else 'loss' if first < other else 'draw'
