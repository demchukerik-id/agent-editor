"""Grows the chanterelle in five ages, button to old, as coded pixels.

    python3 plugin/art/chant.py            writes plugin/art/chant-1.json.gz .. chant-5.json.gz
    python3 plugin/art/chant.py out.png    only a 4x preview of the five ages side by side

Its pixels are traced off Erik's reference sheet (2026-11-11) by trace.py and kept as
letters in chant-parts.json; traced.py bends them on the stalk skeleton. This file is what
is its own: the moves of its ruffled rim.
"""

import math

from kit import bump, main
from traced import AGES, Traced, across, bounce, bow, breathe, doze, pulse, rnd, settle, shimmy, stalk_move, sway

# A gust catches the frilled rim: it flutters, each lobe in its own time, like a hem.
ruffle = stalk_move(lambda t: {'push': 1.4 * pulse(t, 2, 24, 6, 6),
                               'lobes': lambda n: 1.5 * pulse(t, 2, 24, 4, 6) * (math.sin(0.9 * t - 3.4 * across(n) + 6 * rnd(n, 1, 2))
                                                                                  + 0.5 * math.sin(1.7 * t + 9 * rnd(n, 2, 2)))})
# Damp air: the cap spreads and its lobes lift, slowly, then it dries back.
bloom = stalk_move(lambda t: {'spread': 0.13 * pulse(t, 2, 24, 12, 12), 'press': -0.04 * pulse(t, 2, 24, 12, 12),
                              'lobes': lambda n: 1.3 * pulse(t, 2, 24, 12, 12) * (0.6 + 0.8 * rnd(n, 1, 4))})
# A drop lands in the middle of the funnel: the jolt runs out to the rim, lobe after lobe.
fountain = stalk_move(lambda t: {'press': 0.1 * bump(t, 5, 1.4),
                                 'lobes': lambda n: -2.4 * bump(t, 6 + abs(across(n) - 0.5) * 16, 1.4)})

# The moves a click plays: name, frames as written, the move, where the eyes look.
MOVES = [
    ('sway', 56, sway, lambda f: 1 if 3 < f < 22 else 0), ('ruffle', 46, ruffle, None), ('bounce', 34, bounce, None),
    ('bloom', 50, bloom, None), ('shimmy', 34, shimmy, None), ('bow', 52, bow, lambda f: 1 if 8 < f < 28 else 0),
    ('fountain', 44, fountain, None), ('doze', 64, doze, None),
]
SPEC = Traced('chant').spec('#EFA42B', MOVES, AGES, breathe, settle)

if __name__ == '__main__':
    main(SPEC)
