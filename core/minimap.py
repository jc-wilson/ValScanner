"""Lines up positions with Riot's map pictures.

Real kills were checked against the pictures of nine maps, and callouts against the others.
All of them line up except Sunset, where Riot's own numbers put the callouts about 9% too far
left and 6% too low. No real Sunset match was available to check, so the kills themselves decide:
whichever position puts more of them on the walkable part of the map is used.
"""
SHIFTS = {"Sunset": (0.092, -0.061)}
SIZE = 49
# The walkable part of the map as a 49x49 grid, one hex number per row.
_WALKABLE = {
    "Sunset": """
        0000002000000 000003ffe0000 000007ffe0000 00000fffe0000 00000fffe0000 00000fffe0000 00000fffe0000
        00000efefff00 00000e7cfffc0 00000e00fffc0 00000600fffc0 00000600c0700 003ffe00fc780 007ffefffe7c0
        007f8ffffe7fe 007f8ffffe7fe 007d8ff80effe 07ff80380efde 07ff81f80ffdc 07ff81f80ffd8 079fc1f80ffde
        039fffff8ffde 01ffffff8e01e 01fff9ff8fffe 03fff9fb8fffe 07fff9ff8ff7e 07f001ff08f00 07e001fffef00
        01c0003ffef00 03fffffbdff00 03ffffffdff00 03ffffff9ff00 03fbfe001c000 0003fe001c000 0003fe001c000
        00007ff81e000 00007ff81e000 00007ff81e000 000030781e000 000000383c000 0000003bf8000 0000003ff0000
        0000003fe0000 0000003fc0000 0000003f80000 0000003f80000 0000003f80000 0000003f80000 0000003f80000
    """.split(),
}


def _share_on_map(name, dots, shift):
    rows, hits = _WALKABLE[name], 0
    for x, y in dots:
        column, row = int((x + shift[0]) * SIZE), int((y + shift[1]) * SIZE)
        hits += 0 <= column < SIZE and 0 <= row < SIZE and int(rows[row], 16) >> (SIZE - 1 - column) & 1
    return hits / max(1, len(dots))


def shift(name, dots):
    """How far to move every position on this map: (right, down), as a share of the picture."""
    if name not in SHIFTS:
        return 0.0, 0.0
    moved = SHIFTS[name]
    return moved if _share_on_map(name, dots, moved) >= _share_on_map(name, dots, (0.0, 0.0)) else (0.0, 0.0)
