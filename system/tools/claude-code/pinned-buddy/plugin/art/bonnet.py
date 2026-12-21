"""Grows the teal bonnet tuft on its fallen leaves in five ages, pins to old, as coded pixels.

    python3 plugin/art/bonnet.py            writes plugin/art/bonnet-1.json.gz .. bonnet-5.json.gz
    python3 plugin/art/bonnet.py out.png    only a 4x preview of the five ages side by side

Its pixels are traced off Erik's reference sheet (2026-11-11) by trace.py and kept as
letters in bonnet-parts.json; traced.py bends the whole tuft on the stalk skeleton: it
leans from its foot, and the seven lobes across it lift the caps that stand there, each
on its own. This file is what is its own: the moves of light caps on thin stalks.
"""

from kit import bump, main
from traced import AGES, RIM, Traced, bounce, bow, breathe, doze, pulse, rnd, settle, shimmy, stalk_move, sway

# Drops fall across the tuft, one cap after another: each dips and bobs back.
chime = stalk_move(lambda t: {'lobes': lambda n: -2.4 * bump(t, 4 + 3.5 * n, 1.1)})
# Damp air: the stalks stretch up and the caps open a little, slowly, then ease back.
reach = stalk_move(lambda t: {'press': -0.09 * pulse(t, 2, 24, 12, 12), 'spread': 0.05 * pulse(t, 2, 24, 12, 12)})
# Something brushes past: every cap is knocked at its own moment and trembles back.
scatter = stalk_move(lambda t: {'push': 2.4 * bump(t, 4, 1.2), 'lobes': lambda n: 2.6 * bump(t, 3 + 5 * rnd(n, 1, 7), 0.9) * (1 if rnd(n, 2, 7) < 0.5 else -1)},
                     period=12.0)

# The moves a click plays: name, frames as written, the move, where the eyes look.
MOVES = [
    ('sway', 56, sway, lambda f: 1 if 3 < f < 22 else 0), ('chime', 46, chime, None), ('bounce', 34, bounce, None),
    ('reach', 50, reach, None), ('shimmy', 34, shimmy, None), ('bow', 52, bow, lambda f: 1 if 8 < f < 28 else 0),
    ('scatter', 36, scatter, None), ('doze', 64, doze, None),
]
SPEC = Traced('bonnet').spec('#3FB8B0', MOVES, AGES, breathe, settle)

if __name__ == '__main__':
    main(SPEC)
