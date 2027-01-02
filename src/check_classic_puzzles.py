"""Work the classic puzzles out again, to check the book's answers.

Out-of-band, run by hand when a puzzle is added. Each check solves the puzzle
from its own numbers and stops if the answer we print is wrong. The
rest were checked by eye or by reasoning: `checked` in `picks.json` says how.

Usage:
    uv run python src/check_classic_puzzles.py
"""

from fractions import Fraction
from functools import cache
from itertools import combinations, permutations
from math import comb, dist, isclose, sqrt


def millers_puzzle() -> None:
    start, found = "728196345", {}
    for sacks in map("".join, permutations(start)):
        a, bc, middle, gh, i = int(sacks[0]), int(sacks[1:3]), int(sacks[3:6]), int(sacks[6:8]), int(sacks[8])
        if a * bc == middle == gh * i:
            found[sacks] = sum(x != y for x, y in zip(sacks, start, strict=True))
    assert found == {"278156394": 5, "439156782": 7, "358174296": 7, "629174583": 7}


def jampots() -> None:
    pots = [3, 1, 2, 15, 8, 21, 17, 6, 18, 24, 12, 10, 13, 9, 16, 4, 20, 5, 19, 7, 23, 14, 22, 11]
    loops, seen = 0, set()
    for pot in pots:
        loops += pot not in seen
        while pot not in seen:
            seen.add(pot)
            pot = pots[pot - 1]
    assert 24 - loops == 17  # a swap can close at most one loop
    his = ["3-1", "2-3", "15-4", "16-15", "17-7", "20-17", "24-10", "11-24", "12-11", "8-5", "6-8", "21-6", "23-21", "22-23", "14-22", "9-14", "18-9"]
    for swap in his:
        i, j = (pots.index(int(n)) for n in swap.split("-"))
        pots[i], pots[j] = pots[j], pots[i]
    assert len(his) == 17 and pots == sorted(pots)


def twelve_pennies() -> None:
    piles = dict.fromkeys(range(1, 13), 1)
    for frm, to in [(12, 3), (7, 4), (10, 6), (8, 1), (9, 5), (11, 2)]:
        ways = ([(frm - 1 + step * k) % 12 + 1 for k in range(1, 12)] for step in (1, -1))
        assert 2 in [sum(piles[p] for p in way[: way.index(to)]) for way in ways]
        assert piles[frm] == piles[to] == 1
        piles[frm], piles[to] = 0, 2
    assert [p for p, n in piles.items() if n == 2] == [1, 2, 3, 4, 5, 6]


def after_a_move(rows: tuple[int, ...]) -> set[tuple[int, ...]]:
    """Every position one Kayles move away: take one pin, or two together."""
    out = set()
    for i, n in enumerate(rows):
        for take in (1, 2):
            for left in range(n - take + 1):
                out.add(tuple(sorted(r for r in (*rows[:i], *rows[i + 1 :], left, n - take - left) if r)))
    return out


@cache
def lost(rows: tuple[int, ...]) -> bool:
    """Whether the player to move loses, if the other plays well."""
    return not any(lost(r) for r in after_a_move(rows))


def kayles() -> None:
    # Pins 1 and 3 to 13 stand. Taking the 6th or 10th leaves rows of 1, 3, 7.
    assert {r for r in after_a_move((1, 11)) if lost(r)} == {(1, 3, 7)}
    # He says that from 2 and 7 you can always reach 3, 3 or 1, 2, 3. Not after 2, 2, 4.
    short = {r for r in after_a_move((2, 7)) if not after_a_move(r) & {(3, 3), (1, 2, 3)}}
    assert short == {(2, 2, 4)} and lost((1, 1, 2, 2))


def grangemoor() -> None:
    """Hands in divisions of the dial. The two main hands are 20 apart 22 times in
    twelve hours. The hour hand leads, and the seconds hand is nearly 22 behind the minute hand."""
    fits = []
    for lead in (20, 40):  # the hour hand ahead by 20, or behind by 20
        for k in range(11):
            seconds = Fraction(12 * 3600, 11) * (k + Fraction(60 - lead, 60)) % (12 * 3600)
            hour, minute, second = seconds / 720 % 60, seconds / 60 % 60, seconds % 60
            assert (hour - minute) % 60 == lead
            if lead == 20 and 21 < (minute - second) % 60 < 22:
                fits.append(seconds)
    assert fits == [2 * 3600 + 54 * 60 + 32 + Fraction(8, 11)]


def haberdasher() -> None:
    """His construction, on a triangle with sides of 2: the square's side is EH."""
    be, ae = 1, sqrt(3)
    af = ae + be
    eh = sqrt((af / 2) ** 2 - (af / 2 - be) ** 2)
    assert isclose(eh**2, sqrt(3))  # the triangle's area


def bridging_the_ditch() -> None:
    """A simpler bridge than the picture's, with five of the eight planks. Outer
    corner at (0, 0), its banks along the axes; inner corner at (10, 10)."""
    inner = (10, 10)
    assert dist((9 / sqrt(8), 9 / sqrt(8)), inner) > 9  # one plank across the corner leaves too big a gap
    first = ((6, 0), (0, 6))  # bank to bank
    second = ((8, 0), (1, 5))  # bank to the first plank; a third mirrors it
    assert sum(second[1]) == 6
    rest = 5 * (8 - 7) / (8 - 1)  # the second plank's height at x = 7, where the crossbeam lies on it
    beam = ((7, rest), (rest, 7))
    assert all(dist(*plank) < 9 for plank in (first, second, beam))
    middle = (7 + rest) / 2
    assert dist((middle, middle), inner) < 8.7


def chalked_numbers() -> None:
    assert sum([1, 2, 3, 4, 5, 7, 8, 9]) % 2
    lads = {1, 2, 3, 4, 5, 6, 7, 8}  # the 9 on its head
    groups = {frozenset([g, tuple(sorted(lads - set(g)))]) for g in combinations(sorted(lads), 4) if sum(g) == 18}
    his = ["1278 3456", "1368 2457", "1467 2358", "2367 1458"]
    assert groups == {frozenset(tuple(map(int, g)) for g in pair.split()) for pair in his}


def buried_treasure() -> None:
    """In furlongs. Corners A (0, 0), B (x, 0), C (x, x); the treasure is 2, 3 and 4 from them."""
    for square, inside, acres in [(10 + sqrt(63), True, 179.37254), (10 - sqrt(63), False, 20.62746)]:
        x = sqrt(square)
        across = (2**2 - 3**2 + square) / (2 * x)
        up = (3**2 - 4**2 + square) / (2 * x)
        assert all(isclose(dist((across, up), corner), d) for corner, d in [((0, 0), 2), ((x, 0), 3), ((x, x), 4)])
        assert (0 < across < x and 0 < up < x) == inside
        assert round(square * 10, 5) == acres
    # His other field, with the first two distances swapped: 2s² - 50s + 169 = 0.
    assert round((50 + sqrt(50**2 - 8 * 169)) / 4 * 10, 5) == 209.70537


def number_blocks() -> None:
    sums: dict[int, list[set[str]]] = {}
    for blocks in map("".join, permutations("0123456789", 5)):
        for i in (3, 4):  # a multiplier of two figures, or one
            if blocks[0] != "0" and blocks[i] != "0":
                sums.setdefault(int(blocks[:i]) * int(blocks[i:]), []).append(set(blocks))
    both = [total for total, used in sums.items() if any(not a & b for a, b in combinations(used, 2))]
    assert (min(both), max(both)) == (6970, 58560)
    assert 915 * 64 == 732 * 80 == 58560


def ten_apples() -> None:
    apples = {1, 2, 3, 4, 5, 8, 9, 12, 13, 16} - {8} | {10}
    for frm, to in ((9, 11), (1, 9), (13, 5), (16, 8), (4, 12), (12, 10), (3, 1), (1, 9), (9, 11)):
        over = (frm + to) // 2
        rows = [(n - 1) // 4 for n in (frm, over, to)]
        assert abs(frm - to) == 8 or (abs(frm - to) == 2 and len(set(rows)) == 1)
        assert frm in apples and over in apples and to not in apples
        apples = apples - {frm, over} | {to}
    assert apples == {11}


def bank_holiday() -> None:
    towns = [(row, town) for row in range(10) for town in range(12) if comb(row + town, row) == 1365]
    assert towns == [(4, 11)]  # fifth row, twelfth town


if __name__ == "__main__":
    first = (millers_puzzle, jampots, twelve_pennies, kayles, grangemoor)
    for check in (*first, haberdasher, bridging_the_ditch, chalked_numbers, buried_treasure, number_blocks, ten_apples, bank_holiday):
        check()
        print(f"{check.__name__}: fine")
