from argparse import ArgumentParser
from json import dump, load
from pathlib import Path
import sys

from .http_gateway import serve
from .league import seat_with_anchor
from .meet import Meet
from .probes import partitions, throughput
from .specimens import ordinary


def commands():
    app = ArgumentParser(description='Chess club desk and pairing register')
    app.add_argument('--book', type=Path, default=Path('var/chess.db'))
    sub = app.add_subparsers(dest='command', required=True)
    send = sub.add_parser('send', help='file a desk form')
    send.add_argument('path')
    send.add_argument('form', type=Path)
    read = sub.add_parser('read', help='read a register')
    read.add_argument('path')
    read.add_argument('fields', nargs='*', metavar='key=value')
    sub.add_parser('demo', help='ordinary two-player seating in a disposable book')
    league = sub.add_parser('league', help='review league evidence and seat the player with the reference')
    league.add_argument('--season', default='winter')
    league.add_argument('--player', required=True)
    league.add_argument('--at', type=int, required=True)
    league.add_argument('--hall', default='League')
    league.add_argument('--board', default='L1')
    bench = sub.add_parser('bench', help='time an in-memory standings scan')
    bench.add_argument('--games', type=int, default=800)
    bench.add_argument('--rounds', type=int, default=5)
    bench.add_argument('--seed', type=int, default=17)
    fuzz = sub.add_parser('fuzz', help='compare score totals across partitions')
    fuzz.add_argument('--games', type=int, default=1800)
    fuzz.add_argument('--seed', type=int, default=31)
    fuzz.add_argument('--chunks', type=int, default=7)
    endpoint = sub.add_parser('serve', help='start the desk HTTP gateway')
    endpoint.add_argument('--host', default='127.0.0.1')
    endpoint.add_argument('--port', type=int, default=8080)
    return app


def arguments(fields):
    given = {}
    for field in fields:
        key, sep, value = field.partition('=')
        if not (key and sep) or key in given:
            raise ValueError('register arguments must be distinct key=value pairs')
        given[key] = value
    return given


def perform(args):
    if args.command == 'demo':
        return ordinary()
    if args.command == 'bench':
        return throughput(args.games, args.rounds, args.seed)
    if args.command == 'fuzz':
        result = partitions(args.games, args.seed, args.chunks)
        if not (result['exact'] and result['balanced']):
            raise ValueError('inconsistent score totals')
        return result
    meet = Meet(args.book)
    if args.command == 'serve':
        serve(meet, args.host, args.port)
        return None
    if args.command == 'league':
        return seat_with_anchor(meet, args.season, args.player, args.at, args.hall, args.board)
    if args.command == 'read':
        return meet.get(args.path, arguments(args.fields))
    with args.form.open(encoding='utf-8') as stream:
        return meet.post(args.path, load(stream))


def main(argv=None):
    try:
        result = perform(commands().parse_args(argv))
    except (ValueError, OSError, LookupError, TypeError) as error:
        dump({'error': str(error)}, sys.stderr, ensure_ascii=False)
        sys.stderr.write('\n')
        return 2
    if result is not None:
        dump(result, sys.stdout, sort_keys=True, ensure_ascii=False)
        sys.stdout.write('\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
