from fractions import Fraction
from collections import defaultdict

from ..roster import natural
from ..scorecards import outcome
from .tally import Record, distribute


class Standings:
    def __init__(self, roster, desk):
        self.roster = roster
        self.desk = desk

    def snapshot(self, season, cutoff):
        clubs = self.roster.groups(season, cutoff)['clubs']
        results = self.desk.search(season, cutoff, listed_only=True)
        totals = distribute((row.first, row.second, row.home, row.away) for row in results)
        names = sorted(player for group in clubs.values() for player in group['members'])
        return {'season': season, 'cutoff': cutoff, 'scorecards': len(results),
                'members': {player: totals.get(player, Record()).expose() for player in names}}

    def form(self, season, player, cutoff, limit):
        self.roster.get(season, player)
        natural(limit, 'recent matches', 1, 100)
        recent = []
        for game in self.desk.search(season, cutoff, listed_only=True):
            if player == game.first:
                other, scored, allowed = game.second, game.home, game.away
            elif player == game.second:
                other, scored, allowed = game.first, game.away, game.home
            else:
                continue
            recent.append({'match': game.id, 'opponent': other, 'minute': game.played, 'scored': scored,
                           'allowed': allowed, 'result': outcome(scored, allowed)})
        sliced = recent[-limit:]
        summary = Record()
        for term in sliced:
            summary = summary.add(term['scored'], term['allowed'])
        return {'season': season, 'player': player, 'recent': sliced, 'summary': summary.expose()}

    def clubs(self, season, cutoff):
        directory = self.roster.groups(season, cutoff)['clubs']
        club_for = {player: club for club, group in directory.items() for player in group['members']}
        internal = defaultdict(Record)
        visiting = defaultdict(Record)
        for game in self.desk.search(season, cutoff, listed_only=True):
            left, right = club_for[game.first], club_for[game.second]
            records = internal if left == right else visiting
            records[left] = records[left].add(game.home, game.away)
            records[right] = records[right].add(game.away, game.home)
        return {'season': season, 'clubs': {club: {'within': internal[club].expose(), 'between': visiting[club].expose()}
                                           for club in sorted(directory)}}

    def interval(self, season, first, last, width):
        natural(first, 'first captured')
        natural(last, 'last captured', first)
        natural(width, 'minute block', 1, 1440)
        entries = defaultdict(list)
        for game in self.desk.search(season, last, listed_only=True):
            if game.filed < first:
                continue
            bucket = first + (game.filed - first) // width * width
            entries[bucket].append(game)
        periods = []
        for start in range(first, last + 1, width):
            end = min(last, start + width - 1)
            items = entries.get(start, [])
            tied = sum(game.home == game.away for game in items)
            counts = len({name for game in items for name in (game.first, game.second)})
            periods.append({'start': start, 'through': end, 'games': len(items), 'draws': tied, 'player_count': counts})
            if len(periods) == 2000 and end < last:
                raise ValueError('reduce interval to at most 2000 time buckets')
        return {'season': season, 'periods': periods}

    def compare_published(self, season, player, before, after):
        self.roster.get(season, player)
        natural(before, 'earlier checkpoint')
        natural(after, 'later checkpoint', before)
        prior = self.snapshot(season, before)['members'][player]
        later = self.snapshot(season, after)['members'][player]
        deltas = {key: later[key] - prior[key] for key in ('games', 'wins', 'losses', 'draws', 'score_for', 'score_against')}
        return {'season': season, 'player': player, 'before': prior, 'after': later, 'changes': deltas}

    def score_balance(self, season, cutoff):
        natural(cutoff, 'standing checkpoint')
        rows = self.snapshot(season, cutoff)
        fields = ('games', 'wins', 'losses', 'draws', 'score_for', 'score_against')
        summary = {field: sum(entry[field] for entry in rows['members'].values()) for field in fields}
        dispositions = {'games': rows['scorecards'], 'entries': summary['games'], 'score_units': summary['score_for'],
                        'decided': summary['wins'], 'drawn': summary['draws'] // 2}
        return {'season': season, 'cutoff': cutoff, 'dispositions': dispositions,
                'paired_games': summary['games'] == 2 * rows['scorecards'],
                'paired_results': summary['wins'] == summary['losses'] and summary['draws'] % 2 == 0,
                'balanced_points': summary['score_for'] == summary['score_against']}

    def ranking_sheet(self, season, cutoff, minimum):
        natural(minimum, 'minimum games', 1, 5000)
        totals = self.snapshot(season, cutoff)['members']
        order = []
        waiting = []
        for player, record in totals.items():
            if record['games'] < minimum:
                waiting.append(player)
                continue
            numerator, denominator = record['results_fraction']
            order.append((Fraction(numerator, denominator), player, record))
        order.sort(key=lambda item: (-item[0], item[1]))
        view, rank, previous = [], 0, None
        for index, (result, player, record) in enumerate(order, 1):
            if previous != result:
                rank = index
                previous = result
            view.append({'rank': rank, 'player': player, 'games': record['games'], 'fraction': record['results_fraction']})
        return {'season': season, 'cutoff': cutoff, 'minimum_games': minimum, 'rows': view, 'awaiting_games': waiting}
