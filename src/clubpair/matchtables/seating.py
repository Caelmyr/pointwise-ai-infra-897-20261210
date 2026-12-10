from json import dumps, loads

from ..credentials import paper_id
from ..roster import label, natural
from .boards import Arrival, Board


class Floor:
    def __init__(self, db, roster, permits):
        self.db = db
        self.roster = roster
        self.permits = permits

    def install(self, row):
        board = Board.parse(row)
        self.roster.check_pair(board.season, board.first, board.second, local_only=board.mode == 'home')
        stored = self.db.execute('SELECT * FROM boards WHERE season=? AND board=?', (board.season, board.board)).fetchone()
        if stored:
            if dict(stored) != board.details():
                raise ValueError('board already scheduled under different terms')
            return dict(stored)
        overlap = self.db.execute(
            'SELECT board FROM boards WHERE season=? AND opens<=? AND closes>=? '
            'AND (first IN (?,?) OR second IN (?,?)) ORDER BY board LIMIT 1',
            (board.season, board.closes, board.opens, board.first, board.second, board.first, board.second),
        ).fetchone()
        if overlap:
            raise ValueError('fixture overlaps a player commitment at ' + overlap['board'])
        self.db.execute('INSERT INTO boards VALUES (?,?,?,?,?,?,?,?)', tuple(board.details().values()))
        return board.details()

    def get(self, season, board):
        label(season, 'season')
        label(board, 'board')
        found = self.db.execute('SELECT * FROM boards WHERE season=? AND board=?', (season, board)).fetchone()
        if found is None:
            raise LookupError('board not on this fixture list')
        return Board.parse(dict(found))

    def receipt(self, season, board):
        self.get(season, board)
        query = self.db.execute('SELECT body FROM checkins WHERE season=? AND board=?', (season, board)).fetchone()
        if query is None:
            raise LookupError('no pair has checked in')
        return loads(query['body'])

    def prepare(self, arrival, board):
        violations = []
        if not board.opens <= arrival.at <= board.closes:
            violations.append('board is not accepting pairs at that time')
        passes = []
        for seat, token, player in [(1, arrival.first_mark, board.first), (2, arrival.second_mark, board.second)]:
            permit, reasons = self.permits.compare(token, board, player, arrival.at)
            used = self.db.execute('SELECT board FROM used_permits WHERE mark=?', (token,)).fetchone()
            if used:
                reasons.append('permit has already assigned a seat')
            violations.extend(f'seat {seat}: {reason}' for reason in reasons)
            passes.append(permit)
        if violations:
            raise ValueError('admission denied: ' + ', '.join(violations))
        return passes

    def admit(self, body):
        arrival = Arrival.parse(body)
        board = self.get(arrival.season, arrival.board)
        prior = self.db.execute('SELECT body FROM checkins WHERE season=? AND board=?', (arrival.season, arrival.board)).fetchone()
        if prior is not None:
            receipt = loads(prior['body'])
            if receipt['scan'] == arrival.details():
                return receipt
            raise ValueError('this board has already seated another request')
        permits = self.prepare(arrival, board)
        record = {'season': board.season, 'board': board.board, 'hall': board.hall, 'mode': board.mode,
                  'at': arrival.at, 'players': [item['player'] for item in permits], 'counts_for_league': board.mode == 'ranked',
                  'total_fee': sum(item['fee'] for item in permits), 'scan': arrival.details()}
        record['checkin'] = paper_id(record)
        self.db.execute('INSERT INTO checkins VALUES (?,?,?,?,?)', (board.season, board.board, board.hall, arrival.at, dumps(record, sort_keys=True)))
        self.db.executemany('INSERT INTO used_permits VALUES (?,?,?,?)', [(pass_['mark'], board.season, board.board, index) for index, pass_ in enumerate(permits, 1)])
        return record

    def lane(self, season, hall, cutoff):
        label(season, 'season')
        label(hall, 'hall')
        natural(cutoff, 'board report cutoff')
        rows = self.db.execute('SELECT b.*, c.minute FROM boards b LEFT JOIN checkins c ON b.season=c.season AND b.board=c.board '
                               'WHERE b.season=? AND b.hall=? ORDER BY b.opens,b.board', (season, hall))
        reports = []
        for row in rows:
            if row['minute'] is not None and row['minute'] <= cutoff:
                state = 'paired'
            else:
                state = 'upcoming' if cutoff < row['opens'] else 'closed' if cutoff > row['closes'] else 'ready'
            reports.append({'board': row['board'], 'mode': row['mode'], 'players': [row['first'], row['second']], 'state': state})
        return {'season': season, 'hall': hall, 'minute': cutoff, 'boards': reports}

    def call_sheet(self, season, hall, at):
        label(season, 'season')
        label(hall, 'hall')
        natural(at, 'call sheet minute')
        rows = self.db.execute('SELECT b.board,b.mode,b.first,b.second,b.closes FROM boards b WHERE b.season=? AND b.hall=? '
                               'AND b.opens<=? AND b.closes>=? AND NOT EXISTS (SELECT 1 FROM checkins c '
                               'WHERE c.season=b.season AND c.board=b.board AND c.minute<=?) ORDER BY b.closes,b.board',
                               (season, hall, at, at, at))
        report = []
        for row in rows:
            players = (row['first'], row['second'])
            pending = []
            for player in players:
                try:
                    known = self.permits.desk_confirmation(season, player, at)
                except LookupError:
                    pending.append({'player': player, 'reason': 'unsigned'})
                    continue
                if known['state'] != 'open':
                    pending.append({'player': player, 'reason': known['state']})
                elif known['hall'] != hall or known['mode'] != row['mode']:
                    pending.append({'player': player, 'reason': 'wrong hall or game type'})
            report.append({'board': row['board'], 'players': list(players), 'closes': row['closes'], 'pending': pending})
        return {'season': season, 'hall': hall, 'time': at, 'to_call': report}
