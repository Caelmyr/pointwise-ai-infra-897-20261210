from collections import Counter

from ..roster import label, natural
from .scores import Game, outcome


class ScoreDesk:
    def __init__(self, db, roster):
        self.db = db
        self.roster = roster

    def register(self, body):
        game = Game.parse(body)
        self.roster.check_pair(game.season, game.first, game.second)
        recorded = self.db.execute('SELECT * FROM games WHERE season=? AND id=?', (game.season, game.id)).fetchone()
        if recorded:
            if dict(recorded) != game.details():
                raise ValueError('score id already filed with different match terms')
            return dict(recorded)
        self.db.execute('INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?,?,?)', tuple(game.details().values()))
        return game.details()

    def import_batch(self, batch):
        if set(batch) != {'season', 'cards'}:
            raise ValueError('batch requires one season and its score cards')
        rows = batch['cards']
        if not isinstance(rows, list) or not 1 <= len(rows) <= 4000:
            raise ValueError('score batch requires 1 to 4000 cards')
        season = label(batch['season'], 'season')
        output = []
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError('score card must be a JSON object')
            if row.get('season') != season:
                raise ValueError('foreign season in score batch')
            output.append(self.register(row)['id'])
        return {'season': season, 'games': output}

    def search(self, season, limit, listed_only=False):
        label(season, 'season')
        natural(limit, 'filing cutoff')
        query = 'SELECT * FROM games WHERE season=? AND filed<=? ORDER BY played,id'
        found = (Game(**dict(row)) for row in self.db.execute(query, (season, limit)))
        return [game for game in found if not listed_only or game.qualifies(limit)]

    def eligible(self, season, limit):
        rows = self.search(season, limit)
        exclusions = Counter()
        recorded = []
        for game in rows:
            if game.status == 'void':
                exclusions['void'] += 1
            elif game.kind == 'friendly':
                exclusions['friendly'] += 1
            else:
                recorded.append(game.details())
        later = self.db.execute('SELECT COUNT(*) FROM games WHERE season=? AND filed>?', (season, limit)).fetchone()[0]
        return {'season': season, 'at': limit, 'games': recorded, 'excluded': dict(sorted(exclusions.items())), 'filed_later': later}

    def encounter(self, season, left, right, cutoff):
        self.roster.check_pair(season, left, right)
        matches, results = [], Counter()
        for stored in self.search(season, cutoff, listed_only=True):
            if {left, right} != {stored.first, stored.second}:
                continue
            tag = outcome(stored.home, stored.away) if stored.first == left else outcome(stored.away, stored.home)
            results[tag] += 1
            matches.append({'id': stored.id, 'official': stored.official, 'left_result': tag, 'played': stored.played})
        return {'season': season, 'players': [left, right], 'results': dict(sorted(results.items())), 'matches': matches}

    def referees(self, season, first, last):
        natural(first, 'from minute')
        natural(last, 'through minute', first)
        referees = {}
        for game in self.search(season, last):
            if game.filed < first:
                continue
            item = referees.setdefault(game.official, {'rated': [], 'friendly': [], 'void': []})
            group = 'void' if game.status == 'void' else game.kind
            item[group].append(game.id)
        return {'season': season, 'interval': [first, last], 'by_official': dict(sorted(referees.items()))}

    def filing_book(self, season, first, last):
        label(season, 'season')
        natural(first, 'filing start')
        natural(last, 'filing end', first)
        raw = self.db.execute('SELECT * FROM games WHERE season=? AND filed BETWEEN ? AND ? ORDER BY filed,id',
                              (season, first, last))
        entries, dispositions = [], Counter()
        for row in raw:
            sheet = Game(**dict(row))
            if sheet.status == 'void':
                state = 'voided'
            elif sheet.kind == 'friendly':
                state = 'practice'
            else:
                state = 'league'
            dispositions[state] += 1
            entries.append({'score': sheet.id, 'filed': sheet.filed, 'played': sheet.played,
                            'report_delay': sheet.filed - sheet.played, 'state': state, 'official': sheet.official})
        return {'season': season, 'window': [first, last], 'entries': entries, 'dispositions': dict(sorted(dispositions.items()))}

    def player_cards(self, season, player, limit):
        self.roster.get(season, player)
        natural(limit, 'filing cutoff')
        rows = self.db.execute('SELECT * FROM games WHERE season=? AND filed<=? AND (first=? OR second=?) ORDER BY played,id',
                               (season, limit, player, player))
        view = []
        for row in rows:
            item = Game(**dict(row))
            if item.first == player:
                opponent, scored, conceded = item.second, item.home, item.away
            else:
                opponent, scored, conceded = item.first, item.away, item.home
            view.append({'score_id': item.id, 'opponent': opponent, 'played': item.played, 'visible_at': item.filed,
                         'status': item.status, 'kind': item.kind, 'for': scored, 'against': conceded})
        return {'season': season, 'player': player, 'at': limit, 'cards': view}
