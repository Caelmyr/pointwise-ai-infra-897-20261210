from json import dumps, loads

from ..roster import label, natural
from .rules import Trial


class ChallengeDesk:
    def __init__(self, db, roster, scores):
        self.db = db
        self.roster = roster
        self.scores = scores

    def plan(self, body):
        booking = Trial.parse(body)
        entrant, _ = self.roster.check_pair(booking.season, booking.entrant, booking.partner)
        entrant.terms(booking.booked, booking.cost)
        entrant.terms(booking.at, booking.cost)
        earlier = self.db.execute('SELECT * FROM challenges WHERE season=? AND session=?', (booking.season, booking.session)).fetchone()
        if earlier:
            if {key: earlier[key] for key in booking.details()} != booking.details():
                raise ValueError('match already booked under different terms')
            return booking.details()
        clash = self.db.execute(
            'SELECT session FROM challenges WHERE season=? AND at=? '
            'AND (judge=? OR entrant IN (?,?) OR partner IN (?,?)) ORDER BY session LIMIT 1',
            (booking.season, booking.at, booking.judge, booking.entrant, booking.partner, booking.entrant, booking.partner),
        ).fetchone()
        if clash:
            raise ValueError('appointment conflicts with ' + clash['session'])
        committed = self.budget(booking.season, booking.entrant)['committed']
        if committed + booking.cost > entrant.max_fee:
            raise ValueError('total appointment commitments exceed the member budget')
        self.db.execute('INSERT INTO challenges VALUES (?,?,?,?,?,?,?,?,NULL)', tuple(booking.details().values()))
        return booking.details()

    def get(self, season, number):
        label(season, 'season')
        label(number, 'session')
        record = self.db.execute('SELECT * FROM challenges WHERE season=? AND session=?', (season, number)).fetchone()
        if record is None:
            raise LookupError('unknown challenge session')
        data = dict(record)
        evidence = data.pop('receipt')
        return Trial.parse(data), loads(evidence) if evidence else None

    def complete(self, body):
        challenge, before = self.get(body['season'], body['session'])
        posted = challenge.scorecard(body)
        if before is not None:
            if before['score'] == posted:
                return before
            raise ValueError('challenge already signed with different score')
        self.roster.get(challenge.season, challenge.entrant).terms(posted['filed'], challenge.cost)
        collision = self.db.execute('SELECT 1 FROM games WHERE season=? AND id=?', (challenge.season, challenge.session)).fetchone()
        if collision is not None:
            raise ValueError('challenge must use its own original score id')
        scored = self.scores.register(posted)
        receipt = {'season': challenge.season, 'session': challenge.session, 'confirmed': posted['filed'],
                   'fee': challenge.cost, 'score': scored}
        wire = dumps(receipt, sort_keys=True)
        self.db.execute('UPDATE challenges SET receipt=? WHERE season=? AND session=?', (wire, challenge.season, challenge.session))
        return receipt

    def confirmed_for(self, season, number, player, minute):
        challenge, receipt = self.get(season, number)
        if receipt is None or receipt['confirmed'] > minute:
            raise ValueError('challenge result not confirmed at issuance')
        if player != challenge.entrant:
            raise ValueError('challenge belongs to another entrant')
        return receipt

    def docket(self, season, judge, first, last):
        label(season, 'season')
        label(judge, 'referee')
        natural(first, 'first appointment')
        natural(last, 'last appointment', first)
        cursor = self.db.execute('SELECT session,entrant,partner,at,receipt FROM challenges WHERE season=? AND judge=? AND at BETWEEN ? AND ? ORDER BY at,session',
                                 (season, judge, first, last))
        return {'season': season, 'judge': judge, 'sessions': [
            {'session': row['session'], 'players': [row['entrant'], row['partner']], 'at': row['at'], 'confirmed': row['receipt'] is not None} for row in cursor]}

    def applicant_trials(self, season, player, cutoff):
        member = self.roster.get(season, player)
        natural(cutoff, 'challenge snapshot minute')
        rows = self.db.execute('SELECT * FROM challenges WHERE season=? AND entrant=? AND booked<=? ORDER BY at,session',
                               (season, player, cutoff))
        output, used = [], 0
        for row in rows:
            receipt = loads(row['receipt']) if row['receipt'] else None
            if receipt is not None and receipt['confirmed'] <= cutoff:
                state = 'filed'
                used += row['cost']
                filed = receipt['confirmed']
            else:
                state = 'booked' if cutoff <= row['at'] else 'awaiting_signature'
                filed = None
            output.append({'session': row['session'], 'opponent': row['partner'], 'judge': row['judge'],
                           'state': state, 'appointment': row['at'], 'filed': filed, 'fee': row['cost']})
        return {'season': season, 'player': player, 'at': cutoff, 'filed_fees': used,
                'single_trial_ceiling': member.max_fee, 'trials': output}

    def evidence_record(self, season, number, cutoff):
        natural(cutoff, 'challenge evidence cutoff')
        trial, receipt = self.get(season, number)
        if trial.booked > cutoff:
            raise LookupError('challenge was not booked at that time')
        report = None
        if receipt is not None and receipt['confirmed'] <= cutoff:
            report = receipt
        return {'terms': trial.details(), 'receipt': report}

    def budget(self, season, player):
        applicant = self.roster.get(season, player)
        result = self.db.execute('SELECT COALESCE(SUM(cost),0) AS fees, COUNT(*) AS count, '
                                 'COALESCE(SUM(CASE WHEN receipt IS NOT NULL THEN cost ELSE 0 END),0) AS filed '
                                 'FROM challenges WHERE season=? AND entrant=?', (season, player)).fetchone()
        return {'season': season, 'player': player, 'maximum': applicant.max_fee, 'committed': result['fees'],
                'available': applicant.max_fee - result['fees'], 'filed': result['filed'], 'appointments': result['count']}
