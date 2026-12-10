from pathlib import Path
from tempfile import TemporaryDirectory

from .meet import Meet


def member(player, club='Cedar', *, season='winter', anchor=0, entered=100, due=150, max_fee=200):
    return {'season': season, 'player': player, 'club': club, 'entered': entered, 'due': due,
            'anchor': anchor, 'max_fee': max_fee}


def card(number, first, second, *, season='winter', official='Judge', kind='rated', status='accepted',
         played=70, filed=80, home=1, away=0):
    return {'id': number, 'season': season, 'first': first, 'second': second, 'official': official,
            'kind': kind, 'status': status, 'played': played, 'filed': filed, 'home': home, 'away': away}


def permit(player, *, mode='ranked', hall='League', at=100, bridge=None, season='winter'):
    return {'season': season, 'player': player, 'mode': mode, 'hall': hall, 'at': at,
            'bridge': bridge, 'registrar': 'Desk'}


def board(number, first, second, *, hall='League', mode='ranked', opens=100, closes=150, season='winter'):
    return {'board': number, 'season': season, 'hall': hall, 'first': first, 'second': second,
            'mode': mode, 'opens': opens, 'closes': closes}


def checkin(number, first, second, *, at=100, season='winter'):
    return {'board': number, 'season': season, 'first_mark': first, 'second_mark': second,
            'at': at, 'attendant': 'Door'}


def ordinary():
    with TemporaryDirectory(prefix='chess-floors-') as temporary:
        path = Path(temporary) / 'demo.db'
        meet = Meet(path)
        meet.post('/members/enroll', member('A', anchor=1))
        meet.post('/members/enroll', member('E', 'Birch'))
        meet.post('/scores/card', card('earlier', 'A', 'E'))
        standing = meet.get('/reports/standings', {'season': 'winter', 'cutoff': 100})
        left = meet.post('/permits/issue', permit('A'))
        right = meet.post('/permits/issue', permit('E'))
        meet.post('/floor/fixture', board('M0', 'A', 'E'))
        signed = meet.post('/floor/admit', checkin('M0', left['mark'], right['mark']))
        proof = Meet(path).get('/book/pair-proof', {'season': 'winter', 'board': 'M0'})
        return {'standing': standing, 'seating': signed, 'reopened': proof['receipt'] == signed,
                'players': [item['player'] for item in proof['bindings']]}
