from collections import Counter

from .forms import Member, label, natural


class Roster:
    def __init__(self, db):
        self.db = db

    def enroll(self, body):
        member = Member.parse(body)
        known = self.db.execute('SELECT * FROM members WHERE season=? AND player=?', (member.season, member.player)).fetchone()
        if known:
            if dict(known) != member.details():
                raise ValueError('enrollment differs from confirmed entry')
            return dict(known)
        if member.anchor and self.db.execute('SELECT 1 FROM members WHERE season=? AND anchor=1', (member.season,)).fetchone():
            raise ValueError('reference player already registered for season')
        self.db.execute('INSERT INTO members VALUES (?,?,?,?,?,?,?)', tuple(member.details().values()))
        return member.details()

    def get(self, season, player):
        label(season, 'season')
        label(player, 'player')
        stored = self.db.execute('SELECT * FROM members WHERE season=? AND player=?', (season, player)).fetchone()
        if stored is None:
            raise LookupError('player not enrolled in this season')
        return Member(**dict(stored))

    def groups(self, season, cutoff):
        label(season, 'season')
        natural(cutoff, 'cutoff')
        players = self.db.execute('SELECT * FROM members WHERE season=? ORDER BY club, player', (season,))
        clubs = {}
        anchor = None
        for row in players:
            if row['anchor']:
                anchor = row['player']
            known = clubs.setdefault(row['club'], {'members': [], 'current': [], 'expired': []})
            known['members'].append(row['player'])
            if row['entered'] <= cutoff <= row['due']:
                known['current'].append(row['player'])
            elif cutoff > row['due']:
                known['expired'].append(row['player'])
        return {'season': season, 'cutoff': cutoff, 'anchor': anchor, 'clubs': clubs}

    def applications(self, season, club, first, last):
        label(season, 'season')
        label(club, 'club')
        natural(first, 'first minute')
        natural(last, 'last minute', first)
        values = self.db.execute(
            'SELECT m.*, p.mode FROM members m LEFT JOIN permits p ON p.season=m.season AND p.player=m.player '
            'WHERE m.season=? AND m.club=? AND m.due BETWEEN ? AND ? ORDER BY m.due,m.player', (season, club, first, last),
        )
        records = []
        totals = Counter()
        for row in values:
            status = row['mode'] or 'waiting'
            records.append({'player': row['player'], 'due': row['due'], 'budget': row['max_fee'], 'state': status})
            totals[status] += 1
        return {'season': season, 'club': club, 'records': records, 'by_state': dict(sorted(totals.items()))}

    def opponent_book(self, season, player):
        member = self.get(season, player)
        pool = self.db.execute('SELECT player,club,anchor FROM members WHERE season=? AND player<>? ORDER BY player', (season, player))
        separated, local = [], []
        for row in pool:
            profile = {'player': row['player'], 'club': row['club'], 'reference': bool(row['anchor'])}
            if row['club'] == member.club:
                local.append(profile)
            else:
                separated.append(profile)
        return {'player': player, 'same_club': local, 'other_clubs': separated}

    def handover(self, season, club, cutoff):
        label(season, 'season')
        label(club, 'club')
        natural(cutoff, 'roster handover minute')
        cursor = self.db.execute(
            'SELECT player,entered,due,max_fee,anchor FROM members WHERE season=? AND club=? ORDER BY due,player',
            (season, club),
        )
        rows = []
        projected = 0
        for row in cursor:
            opened, deadline = row['entered'], row['due']
            if cutoff < opened:
                label_ = 'future'
                minutes = opened - cutoff
            elif cutoff <= deadline:
                label_ = 'accepting'
                minutes = deadline - cutoff
                projected += row['max_fee']
            else:
                label_ = 'closed'
                minutes = cutoff - deadline
            item = {'player': row['player'], 'state': label_, 'minutes': minutes, 'deadline': deadline}
            if row['anchor']:
                item['reference'] = True
            rows.append(item)
        return {'season': season, 'club': club, 'cutoff': cutoff, 'available_fee_ceiling': projected, 'roster': rows}

    def reference(self, season):
        label(season, 'season')
        row = self.db.execute('SELECT * FROM members WHERE season=? AND anchor=1', (season,)).fetchone()
        if row is None:
            raise LookupError('season reference has yet to be entered')
        return {'season': season, 'reference': row['player'], 'club': row['club'], 'due': row['due']}

    def check_pair(self, season, first, second, local_only=False):
        left = self.get(season, first)
        right = self.get(season, second)
        if left.player == right.player:
            raise ValueError('pair requires different enrolled people')
        if local_only and left.club != right.club:
            raise ValueError('club practice uses two members of the same club')
        return left, right

    def local_register(self, season, player, at):
        member = self.get(season, player)
        natural(at, 'local registration minute')
        members = self.handover(season, member.club, at)
        active = [item['player'] for item in members['roster'] if item['state'] == 'accepting' and item['player'] != player]
        return {'season': season, 'club': member.club, 'player': player, 'at': at, 'available_partners': sorted(active)}
