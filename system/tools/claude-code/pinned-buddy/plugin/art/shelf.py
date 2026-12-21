"""Grows the shelf mushrooms on their dead trunk in five ages, knob to old, as coded pixels.

    python3 plugin/art/shelf.py            writes plugin/art/shelf-1.json.gz .. shelf-5.json.gz
    python3 plugin/art/shelf.py out.png    only a 4x preview of the five ages side by side

Its pixels are traced off Erik's reference sheet (2026-11-11) by trace.py and kept as
letters in shelf-parts.json; traced.py bends each shelf from where it meets the trunk and
has the moves shelves make.
"""

from kit import main
from traced import AGES, SHELF_MOVES, Traced, shelf_breathe, shelf_settle

SPEC = Traced('shelf').spec('#8FA24F', SHELF_MOVES, AGES, shelf_breathe, shelf_settle)

if __name__ == '__main__':
    main(SPEC)
