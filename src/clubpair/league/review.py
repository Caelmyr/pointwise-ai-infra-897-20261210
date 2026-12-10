from collections import deque

from ..roster import natural


class Review:
    """League admission review over the filed score evidence.

    Evidence is limited to valid formal games: this season, both players on the
    roster, accepted, rated, and filed no later than the review minute. A ranked
    cross-club permit needs at least two distinct opponents (repeat games against
    the same opponent count once) and a chain of such games reaching the season
    reference player.
    """

    def __init__(self, roster, scores, trials):
        self.roster = roster
        self.scores = scores
        self.trials = trials

    def review(self, season, player, at):
        verdict = self.verdict(season, player, at)
        verdict['disposition'] = self.decide(season, player, at, verdict)
        return verdict

    def verdict(self, season, player, at):
        member = self.roster.get(season, player)
        natural(at, 'review minute')
        anchor = self.roster.reference(season)['reference']
        games = self.scores.search(season, at, listed_only=True)
        opponents = set()
        for game in games:
            if game.first == player:
                opponents.add(game.second)
            elif game.second == player:
                opponents.add(game.first)
        route = self.route(games, player, anchor)
        scope = self.scores.eligible(season, at)
        return {'season': season, 'player': player, 'at': at, 'anchor': anchor,
                'window': [member.entered, member.due], 'valid_rated_games': len(games),
                'opponents': sorted(opponents), 'opponent_count': len(opponents),
                'route': route, 'connected': route is not None,
                'eligible': len(opponents) >= 2 and route is not None,
                'excluded': scope['excluded'], 'filed_later': scope['filed_later']}

    @staticmethod
    def route(games, start, goal):
        adjacency = {}
        for game in games:
            adjacency.setdefault(game.first, []).append(game)
            adjacency.setdefault(game.second, []).append(game)
        previous = {start: (None, None)}
        queue = deque([start])
        while queue and goal not in previous:
            current = queue.popleft()
            for game in adjacency.get(current, []):
                neighbor = game.second if game.first == current else game.first
                if neighbor not in previous:
                    previous[neighbor] = (current, game)
                    queue.append(neighbor)
        if goal not in previous:
            return None
        players, ids, node = [goal], [], goal
        while node != start:
            parent, game = previous[node]
            ids.append(game.id)
            players.append(parent)
            node = parent
        return {'players': players[::-1], 'games': ids[::-1]}

    def decide(self, season, player, at, verdict):
        member = self.roster.get(season, player)
        trials = self.trials.applicant_trials(season, player, at)['trials']
        if verdict['eligible']:
            filed = [item for item in trials if item['state'] == 'filed']
            if filed:
                return {'plan': 'ranked', 'bridge': filed[-1]['session'], 'fee': filed[-1]['fee']}
            return {'plan': 'ranked', 'bridge': None, 'fee': 0}
        pending = [item for item in trials if item['state'] != 'filed']
        if pending:
            return {'plan': 'await_trial', 'session': pending[-1]['session'],
                    'appointment': pending[-1]['appointment']}
        budget = self.trials.budget(season, player)
        if at < member.due and budget['available'] > 0:
            return {'plan': 'trial', 'deadline': member.due, 'available_fee': budget['available']}
        return {'plan': 'practice', 'hall': 'Club', 'fee': 0}
