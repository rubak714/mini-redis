import random

from miniredis.sortedset import SortedSet


def test_order_by_score_then_by_member():
    board = SortedSet()
    for member, score in [(b"cem", 5), (b"ada", 9), (b"bob", 5)]:
        assert board.add(member, score)
    assert board.range(0, 3) == [(5, b"bob"), (5, b"cem"), (9, b"ada")]
    assert board.range(0, 1, reverse=True) == [(9, b"ada")]
    assert board.rank(b"ada") == 2
    assert board.rank(b"nobody") is None


def test_new_score_moves_a_member_instead_of_copying_it():
    board = SortedSet()
    board.add(b"ada", 1)
    board.add(b"bob", 2)
    assert not board.add(b"ada", 3)
    assert board.range(0, 9) == [(2, b"bob"), (3, b"ada")]
    assert board.remove(b"ada")
    assert not board.remove(b"ada")
    assert len(board) == 1


def test_same_order_as_sorting_everything_again():
    rng, board, scores = random.Random(1), SortedSet(), {}
    for _ in range(5000):
        member = b"%d" % rng.randrange(300)
        if rng.random() < 0.3:
            assert board.remove(member) == (scores.pop(member, None) is not None)
        else:
            scores[member] = rng.randrange(20)
            board.add(member, scores[member])
        start, stop = sorted(rng.choices(range(300), k=2))
        expected = sorted((score, member) for member, score in scores.items())
        assert board.range(start, stop) == expected[start:stop]
        assert board.range(start, stop, reverse=True) == expected[::-1][start:stop]
