"""Orchestration from registration-evidence review to a seated pair.

Every write goes through the existing desk forms (permit issuance, fixture
registration, pair check-in); this module only sequences them around the
league evidence review.
"""


def ranked_pair(meet, season, player, at, hall, board):
    """Review the player's evidence and, when ranked-eligible, issue both
    permits and register the fixture. Returns the preparation context; when
    the evidence does not support a ranked table, nothing is written and the
    context carries the default disposition instead."""
    review = meet.get('/league/review', {'season': season, 'player': player, 'at': at})
    context = {'season': season, 'player': player, 'at': at, 'hall': hall, 'board': board,
               'review': review, 'disposition': review['disposition'], 'ready': False}
    if review['disposition']['plan'] != 'ranked':
        return context
    anchor = review['anchor']
    marks, fees = {}, {}
    for who, bridge in ((player, review['disposition']['bridge']), (anchor, None)):
        permit = meet.post('/permits/issue', {'season': season, 'player': who, 'mode': 'ranked',
                                              'hall': hall, 'registrar': 'Desk', 'at': at, 'bridge': bridge})
        marks[who], fees[who] = permit['mark'], permit['fee']
    meet.post('/floor/fixture', {'board': board, 'season': season, 'hall': hall, 'mode': 'ranked',
                                 'first': player, 'second': anchor, 'opens': at,
                                 'closes': review['window'][1]})
    context.update(ready=True, anchor=anchor, marks=marks, fees=fees)
    return context


def check_in(meet, season, board, first_mark, second_mark, at):
    """Present two permit marks at the floor desk for pair admission."""
    return meet.post('/floor/admit', {'season': season, 'board': board, 'first_mark': first_mark,
                                      'second_mark': second_mark, 'at': at, 'attendant': 'Desk'})


def seat_with_anchor(meet, season, player, at, hall='League', board='L1'):
    """Default league flow: review evidence, issue permits, register the
    board and seat the player with the season reference at the ranked table."""
    context = ranked_pair(meet, season, player, at, hall, board)
    if context['ready']:
        context['seating'] = check_in(meet, season, board, context['marks'][player],
                                      context['marks'][context['anchor']], at)
    return context
