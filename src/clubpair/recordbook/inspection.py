from collections import Counter
from json import loads

from ..roster import label, natural


class Inspection:
    def __init__(self, db):
        self.db = db

    def pair_proof(self, season, board):
        label(season, 'season')
        label(board, 'board')
        found = self.db.execute('SELECT first,second,mode,hall FROM boards WHERE season=? AND board=?',
                                (season, board)).fetchone()
        if found is None:
            raise LookupError('unknown fixture')
        row = self.db.execute('SELECT body FROM checkins WHERE season=? AND board=?', (season, board)).fetchone()
        used = self.db.execute('SELECT u.seat,u.mark,p.player FROM used_permits u JOIN permits p ON u.mark=p.mark '
                               'WHERE u.season=? AND u.board=? ORDER BY u.seat', (season, board))
        return {'season': season, 'board': board, 'fixture': dict(found), 'bindings': [dict(item) for item in used],
                'receipt': loads(row['body']) if row else None}

    def permit_history(self, season, player):
        label(season, 'season')
        label(player, 'player')
        row = self.db.execute('SELECT p.body, u.board, u.seat, c.minute FROM permits p '
                              'LEFT JOIN used_permits u ON p.mark=u.mark LEFT JOIN checkins c ON '
                              'u.season=c.season AND u.board=c.board WHERE p.season=? AND p.player=?',
                              (season, player)).fetchone()
        if row is None:
            raise LookupError('player has no entry receipt')
        used = {'board': row['board'], 'seat': row['seat'], 'at': row['minute']} if row['board'] else None
        return {'permit': loads(row['body']), 'assignment': used}

    def closeout(self, season, hall, start, end):
        label(season, 'season')
        label(hall, 'hall')
        natural(start, 'first minute')
        natural(end, 'last minute', start)
        raw = self.db.execute('SELECT body FROM checkins WHERE season=? AND hall=? AND minute BETWEEN ? AND ? '
                              'ORDER BY minute,board', (season, hall, start, end))
        entries, by_mode, fees = [], Counter(), Counter()
        for row in raw:
            item = loads(row['body'])
            entries.append({field: item[field] for field in ('board', 'players', 'at', 'checkin')})
            by_mode[item['mode']] += 1
            fees[item['mode']] += item['total_fee']
        return {'season': season, 'hall': hall, 'entries': entries,
                'paired': dict(sorted(by_mode.items())), 'fees': dict(sorted(fees.items()))}

    def reconcile_seating(self, season, hall):
        label(season, 'season')
        label(hall, 'hall')
        raw = self.db.execute('SELECT c.board,c.body,b.first,b.second FROM checkins c JOIN boards b '
                              'ON c.season=b.season AND c.board=b.board WHERE c.season=? AND c.hall=? ORDER BY c.board',
                              (season, hall))
        checked, issues = 0, []
        for row in raw:
            checked += 1
            proof = self.pair_proof(season, row['board'])
            players = [item['player'] for item in proof['bindings']]
            fields = [item['mark'] for item in proof['bindings']]
            record = loads(row['body'])
            scan = record['scan']
            if players != record['players'] or players != [row['first'], row['second']]:
                issues.append({'board': row['board'], 'reason': 'named seat disagrees with assignment'})
            if fields != [scan['first_mark'], scan['second_mark']]:
                issues.append({'board': row['board'], 'reason': 'scanned mark disagrees with assignment'})
        return {'season': season, 'hall': hall, 'receipts': checked, 'issues': issues}
