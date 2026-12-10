from dataclasses import asdict, dataclass

from ..roster import label, natural, option


@dataclass(frozen=True, slots=True)
class Board:
    board: str
    season: str
    hall: str
    mode: str
    first: str
    second: str
    opens: int
    closes: int

    @classmethod
    def parse(cls, row):
        if set(row) != set(cls.__dataclass_fields__):
            raise ValueError('board form requires both scheduled players')
        first, second = label(row['first'], 'first seat'), label(row['second'], 'second seat')
        if first == second:
            raise ValueError('same player cannot occupy both seats')
        opened = natural(row['opens'], 'board opens')
        return cls(label(row['board'], 'board'), label(row['season'], 'season'), label(row['hall'], 'hall'),
                   option(row['mode'], 'board mode', ('home', 'ranked')), first, second, opened,
                   natural(row['closes'], 'board closes', opened))

    def details(self):
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Arrival:
    season: str
    board: str
    first_mark: str
    second_mark: str
    at: int
    attendant: str

    @classmethod
    def parse(cls, row):
        if set(row) != set(cls.__dataclass_fields__):
            raise ValueError('check-in requires two marks, board, season and attendant')
        if row['first_mark'] == row['second_mark']:
            raise ValueError('each seat requires its own permit')
        return cls(label(row['season'], 'season'), label(row['board'], 'board'), row['first_mark'],
                   row['second_mark'], natural(row['at'], 'check-in time'), label(row['attendant'], 'attendant'))

    def details(self):
        return asdict(self)
