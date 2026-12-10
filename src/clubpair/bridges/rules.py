from dataclasses import asdict, dataclass

from ..roster import label, natural


@dataclass(frozen=True, slots=True)
class Trial:
    session: str
    season: str
    entrant: str
    partner: str
    judge: str
    booked: int
    at: int
    cost: int

    @classmethod
    def parse(cls, body):
        if set(body) != set(cls.__dataclass_fields__):
            raise ValueError('trial form is incomplete')
        slots = tuple(label(body[field], field) for field in ('session', 'season', 'entrant', 'partner', 'judge'))
        if len({slots[2], slots[3], slots[4]}) != 3:
            raise ValueError('challenge uses two players and an independent official')
        start = natural(body['booked'], 'booking minute')
        return cls(*slots, start, natural(body['at'], 'trial appointment', start), natural(body['cost'], 'trial fee'))

    def details(self):
        return asdict(self)

    def scorecard(self, body):
        if set(body) != {'season', 'session', 'judge', 'at', 'entrant_score', 'partner_score'}:
            raise ValueError('challenge report fields do not match')
        if label(body['judge'], 'official') != self.judge:
            raise ValueError('challenge result came from another official')
        minute = natural(body['at'], 'actual trial minute')
        if minute < self.at:
            raise ValueError('challenge cannot report before scheduled match')
        return {'season': self.season, 'id': self.session, 'first': self.entrant, 'second': self.partner,
                'official': self.judge, 'kind': 'rated', 'status': 'accepted', 'played': minute,
                'filed': minute, 'home': natural(body['entrant_score'], 'entrant score', 0, 99),
                'away': natural(body['partner_score'], 'partner score', 0, 99)}
