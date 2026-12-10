from json import dumps, loads

from ..roster import label, natural
from .identity import Enrollment, code, paper_id


class PermitDesk:
    def __init__(self, db, roster, challenges):
        self.db = db
        self.roster = roster
        self.challenges = challenges

    def issue(self, body):
        request = Enrollment.parse(body)
        member = self.roster.get(request.season, request.player)
        recorded = self.db.execute('SELECT body FROM permits WHERE season=? AND player=?', (request.season, request.player)).fetchone()
        if recorded:
            original = loads(recorded['body'])
            if original['request'] == request.details():
                return original
            raise ValueError('a different permit already signs this player')
        cost = 0
        proof = {'kind': 'registrar', 'label': request.registrar}
        if request.bridge is not None:
            confirmed = self.challenges.confirmed_for(request.season, request.bridge, request.player, request.at)
            cost = confirmed['fee']
            proof = {'kind': 'challenge', 'label': confirmed['session'], 'filed': confirmed['confirmed']}
        member.terms(request.at, cost)
        agreed = {'season': request.season, 'player': request.player, 'mode': request.mode,
                  'hall': request.hall, 'opens': request.at, 'through': member.due, 'fee': cost, 'proof': proof}
        granted = agreed | {'mark': paper_id(agreed), 'request': request.details()}
        self.db.execute('INSERT INTO permits VALUES (?,?,?,?,?,?)',
                        (request.season, request.player, request.mode, request.hall, granted['mark'], dumps(granted, sort_keys=True)))
        return granted

    def get(self, mark):
        code(mark)
        ledger = self.db.execute('SELECT body FROM permits WHERE mark=?', (mark,)).fetchone()
        if ledger is None:
            raise LookupError('no such permit mark')
        return loads(ledger['body'])

    def whose(self, season, player):
        self.roster.get(season, player)
        stored = self.db.execute('SELECT body FROM permits WHERE season=? AND player=?', (season, player)).fetchone()
        if stored is None:
            raise LookupError('player has no signed permit')
        return loads(stored['body'])

    def compare(self, mark, board, player, instant):
        permit = self.get(mark)
        mismatches = []
        if permit['season'] != board.season or permit['hall'] != board.hall:
            mismatches.append('permit belongs to another season or hall')
        if permit['player'] != player:
            mismatches.append(f'permit owner is not assigned player {player}')
        if permit['mode'] != board.mode:
            mismatches.append('permit mode differs from the fixture')
        if not permit['opens'] <= instant <= permit['through']:
            mismatches.append('permit is outside its admission window')
        return permit, mismatches

    def registers(self, season, hall, instant):
        label(season, 'season')
        label(hall, 'hall')
        natural(instant, 'registry minute')
        rows = self.db.execute(
            'SELECT p.body,c.board FROM permits p LEFT JOIN used_permits u ON u.mark=p.mark '
            'LEFT JOIN checkins c ON u.season=c.season AND u.board=c.board AND c.minute<=? '
            'WHERE p.season=? AND p.hall=? ORDER BY p.player', (instant, season, hall),
        )
        archive = []
        for row in rows:
            item = loads(row['body'])
            if row['board'] is not None:
                state = 'seated'
            elif instant < item['opens']:
                state = 'waiting'
            elif instant > item['through']:
                state = 'expired'
            else:
                state = 'available'
            archive.append({'player': item['player'], 'mode': item['mode'], 'state': state, 'board': row['board'], 'fee': item['fee']})
        return {'season': season, 'hall': hall, 'at': instant, 'permits': archive}

    def proof_inventory(self, season, mode, at):
        label(season, 'season')
        if mode not in ('ranked', 'home'):
            raise ValueError('invalid permit mode')
        natural(at, 'proof inventory minute')
        rows = self.db.execute('SELECT player,body FROM permits WHERE season=? AND mode=? ORDER BY player', (season, mode))
        source = {'registrar': [], 'challenge': []}
        for row in rows:
            record = loads(row['body'])
            if record['opens'] > at:
                continue
            proof = record['proof']
            source[proof['kind']].append({'player': row['player'], 'hall': record['hall'],
                                          'proof': proof['label'], 'fee': record['fee'], 'expired': record['through'] < at})
        return {'season': season, 'mode': mode, 'at': at, 'evidence': source,
                'recorded_fees': sum(item['fee'] for group in source.values() for item in group)}

    def desk_confirmation(self, season, player, at):
        natural(at, 'desk check minute')
        permit = self.whose(season, player)
        if at < permit['opens']:
            return {'player': player, 'as_of': at, 'state': 'unissued'}
        assignment = self.db.execute('SELECT c.board,c.minute FROM used_permits u '
                                     'JOIN checkins c ON u.season=c.season AND u.board=c.board WHERE u.mark=?',
                                     (permit['mark'],)).fetchone()
        if assignment is not None and assignment['minute'] <= at:
            return {'player': player, 'as_of': at, 'state': 'used', 'board': assignment['board'], 'mode': permit['mode']}
        state = 'open' if at <= permit['through'] else 'expired'
        return {'player': player, 'as_of': at, 'state': state, 'hall': permit['hall'], 'mode': permit['mode']}

    def compare_scope(self, season, hall, mode, at):
        if mode not in ('ranked', 'home'):
            raise ValueError('invalid permit mode')
        roster = self.registers(season, hall, at)
        pending, available, others = [], [], []
        for item in roster['permits']:
            if item['mode'] != mode:
                others.append(item['player'])
            elif item['state'] == 'available':
                available.append(item['player'])
            else:
                pending.append({'player': item['player'], 'state': item['state']})
        return {'season': season, 'hall': hall, 'mode': mode, 'as_of': at,
                'can_scan': available, 'other_mode': others, 'unavailable': pending}
