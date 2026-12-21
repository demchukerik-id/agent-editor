"""Grows the turkey tail on its weathered stump in five ages, button to old, as coded pixels.

    python3 plugin/art/tail.py            writes plugin/art/tail-1.json.gz .. tail-5.json.gz
    python3 plugin/art/tail.py out.png    only a 4x preview of the five ages side by side

Its pixels are traced off Erik's reference sheet (2026-11-11) by trace.py and kept as
letters in tail-parts.json; traced.py bends each bracket from its end at the stump and has
the moves shelves make. The stump is the same at every age: a dead tree does not grow.
"""

from kit import main
from traced import AGES, SHELF_MOVES, Traced, shelf_breathe, shelf_settle

SPEC = Traced('tail').spec('#C8683F', SHELF_MOVES, AGES, shelf_breathe, shelf_settle)

if __name__ == '__main__':
    main(SPEC)
