from dataclasses import asdict, dataclass
from re import fullmatch


def label(value, name='label'):
    if not isinstance(value, str) or not fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,35}', value):
        raise ValueError(f'invalid {name}')
    return value


def natural(value, name, minimum=0, maximum=10000000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f'{name} must be integer in [{minimum}, {maximum}]')
    return value


def option(value, name, choices):
    if value not in choices:
        raise ValueError(f'invalid {name}')
    return value


@dataclass(frozen=True, slots=True)
class Member:
    season: str
    player: str
    club: str
    entered: int
    due: int
    max_fee: int
    anchor: int

    @classmethod
    def parse(cls, row):
        if set(row) != set(cls.__dataclass_fields__):
            raise ValueError('member requires season, player, club, window and reference status')
        entered = natural(row['entered'], 'enrollment minute')
        return cls(label(row['season'], 'season'), label(row['player'], 'player'), label(row['club'], 'club'),
                   entered, natural(row['due'], 'application deadline', entered),
                   natural(row['max_fee'], 'maximum fee'), natural(row['anchor'], 'reference flag', 0, 1))

    def terms(self, now, fee):
        if not self.entered <= now <= self.due:
            raise ValueError('outside member enrollment window')
        if fee > self.max_fee:
            raise ValueError('above member budget')

    def details(self):
        return asdict(self)
