from .bridges import ChallengeDesk
from .credentials import PermitDesk
from .league import Review
from .matchtables import Floor
from .recordbook import Inspection, Recordbook
from .roster import Roster
from .scorecards import ScoreDesk
from .standings import Standings


POST = {
    '/members/enroll': ('roster', 'enroll'), '/scores/card': ('scores', 'register'),
    '/scores/batch': ('scores', 'import_batch'), '/trials/book': ('trials', 'plan'),
    '/trials/file': ('trials', 'complete'), '/permits/issue': ('permits', 'issue'),
    '/floor/fixture': ('floor', 'install'), '/floor/admit': ('floor', 'admit'),
}
GET = {
    '/members/practice': ('roster', 'local_register', 'season', 'player', '#at'),
    '/trials/budget': ('trials', 'budget', 'season', 'player'),
    '/permits/scope': ('permits', 'compare_scope', 'season', 'hall', 'mode', '#at'),
    '/members/handover': ('roster', 'handover', 'season', 'club', '#cutoff'),
    '/members/reference': ('roster', 'reference', 'season'),
    '/league/review': ('league', 'review', 'season', 'player', '#at'),
    '/scores/filings': ('scores', 'filing_book', 'season', '#first', '#last'),
    '/scores/player-cards': ('scores', 'player_cards', 'season', 'player', '#limit'),
    '/reports/balance': ('reports', 'score_balance', 'season', '#cutoff'),
    '/reports/ranking': ('reports', 'ranking_sheet', 'season', '#cutoff', '#minimum'),
    '/trials/applicant': ('trials', 'applicant_trials', 'season', 'player', '#cutoff'),
    '/trials/evidence': ('trials', 'evidence_record', 'season', 'number', '#cutoff'),
    '/permits/proofs': ('permits', 'proof_inventory', 'season', 'mode', '#at'),
    '/permits/desk': ('permits', 'desk_confirmation', 'season', 'player', '#at'),
    '/floor/call-sheet': ('floor', 'call_sheet', 'season', 'hall', '#at'),
    '/book/reconcile': ('book', 'reconcile_seating', 'season', 'hall'),
    '/members/groups' : ('roster', 'groups', 'season', '#cutoff'),
    '/members/applications': ('roster', 'applications', 'season', 'club', '#first', '#last'),
    '/members/opponents': ('roster', 'opponent_book', 'season', 'player'),
    '/scores/evidence': ('scores', 'eligible', 'season', '#limit'),
    '/scores/encounter': ('scores', 'encounter', 'season', 'left', 'right', '#cutoff'),
    '/scores/referees': ('scores', 'referees', 'season', '#first', '#last'),
    '/reports/standings': ('reports', 'snapshot', 'season', '#cutoff'),
    '/reports/player': ('reports', 'form', 'season', 'player', '#cutoff', '#limit'),
    '/reports/clubs': ('reports', 'clubs', 'season', '#cutoff'),
    '/reports/interval': ('reports', 'interval', 'season', '#first', '#last', '#width'),
    '/reports/compare': ('reports', 'compare_published', 'season', 'player', '#before', '#after'),
    '/trials/docket': ('trials', 'docket', 'season', 'judge', '#first', '#last'),
    '/permits/register': ('permits', 'registers', 'season', 'hall', '#instant'),
    '/floor/receipt': ('floor', 'receipt', 'season', 'board'),
    '/floor/lane': ('floor', 'lane', 'season', 'hall', '#cutoff'),
    '/book/pair-proof': ('book', 'pair_proof', 'season', 'board'),
    '/book/member-use': ('book', 'permit_history', 'season', 'player'),
    '/book/closeout': ('book', 'closeout', 'season', 'hall', '#start', '#end'),
}


def desks(db):
    roster = Roster(db)
    scores = ScoreDesk(db, roster)
    trials = ChallengeDesk(db, roster, scores)
    permits = PermitDesk(db, roster, trials)
    return {'roster': roster, 'scores': scores, 'trials': trials, 'permits': permits,
            'floor': Floor(db, roster, permits), 'reports': Standings(roster, scores),
            'book': Inspection(db), 'league': Review(roster, scores, trials)}


class Meet:
    def __init__(self, path):
        self.book = Recordbook(path)

    def post(self, path, body):
        if path not in POST:
            raise LookupError('unknown intake')
        if not isinstance(body, dict):
            raise ValueError('intake accepts a JSON object')
        unit, call = POST[path]
        with self.book.transaction(writes=True) as db:
            return getattr(desks(db)[unit], call)(body)

    def get(self, path, params):
        if path == '/healthz':
            with self.book.transaction() as db:
                return {'state': 'open', 'schema': db.execute('PRAGMA user_version').fetchone()[0]}
        if path == '/routes':
            return {'read': sorted(GET), 'send': sorted(POST)}
        if path not in GET:
            raise LookupError('unknown register')
        unit, call, *fields = GET[path]
        expected = {field.lstrip('#') for field in fields}
        if set(params) != expected:
            raise ValueError('query expects ' + ', '.join(sorted(expected)))
        args = [int(params[field[1:]]) if field.startswith('#') else params[field] for field in fields]
        with self.book.transaction() as db:
            return getattr(desks(db)[unit], call)(*args)
