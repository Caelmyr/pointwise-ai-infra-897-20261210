from collections import defaultdict
from random import Random
from statistics import median
from time import perf_counter_ns
from tracemalloc import get_traced_memory, start, stop

from .roster import natural
from .standings import Record, distribute, randomized_scores


def throughput(games, rounds, seed):
    natural(rounds, 'repetitions', 1, 30)
    population = randomized_scores(games, seed)
    laps = []
    start()
    try:
        for _ in range(rounds):
            begin = perf_counter_ns()
            totals = distribute(population)
            laps.append(perf_counter_ns() - begin)
        _, peak = get_traced_memory()
    finally:
        stop()
    return {'games': games, 'rounds': rounds, 'players': len(totals), 'median_ms': median(laps) / 1e6,
            'max_ms': max(laps) / 1e6, 'peak_bytes': peak, 'player_rows': sum(v.expose()['games'] for v in totals.values())}


def partitions(games, seed, chunks):
    natural(chunks, 'partitions', 1, 64)
    sample = randomized_scores(games, seed)
    direct = distribute(sample)
    Random(seed + 1).shuffle(sample)
    combined = defaultdict(Record)
    for index in range(chunks):
        for player, piece in distribute(sample[index::chunks]).items():
            combined[player] = combined[player].merge(piece)
    patterns_hold = (sum(row.scored for row in combined.values()) == sum(row.yielded for row in combined.values())
                     and sum(row.wins for row in combined.values()) == sum(row.losses for row in combined.values()))
    return {'games': games, 'seed': seed, 'chunks': chunks, 'players': len(combined),
            'exact': dict(combined) == direct, 'balanced': patterns_hold}
