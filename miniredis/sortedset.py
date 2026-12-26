"""A sorted set: members with a score, always in order.

Two structures hold the same data. The dictionary finds the score of a member
at once. The sorted list knows the order, and binary search finds a place in it
without looking at every entry.
"""

from bisect import bisect_left, insort


class SortedSet:
    def __init__(self):
        self.scores: dict[bytes, float] = {}
        self._order: list[tuple[float, bytes]] = []  # equal scores: sorted by member

    def __len__(self) -> int:
        return len(self.scores)

    def add(self, member: bytes, score: float) -> bool:
        """Add a member or move it to a new score. True if it is new."""
        old = self.scores.get(member)
        if old == score:
            return False
        if old is not None:
            del self._order[self._position(member, old)]
        self.scores[member] = score
        insort(self._order, (score, member))
        return old is None

    def remove(self, member: bytes) -> bool:
        score = self.scores.pop(member, None)
        if score is None:
            return False
        del self._order[self._position(member, score)]
        return True

    def rank(self, member: bytes) -> int | None:
        """The place of a member, counted from 0 for the lowest score."""
        score = self.scores.get(member)
        return None if score is None else self._position(member, score)

    def range(self, start: int, stop: int, reverse: bool = False) -> list[tuple[float, bytes]]:
        if reverse:
            start, stop = len(self) - stop, len(self) - start
        found = self._order[max(start, 0) : max(stop, 0)]
        return found[::-1] if reverse else found

    def _position(self, member: bytes, score: float) -> int:
        return bisect_left(self._order, (score, member))
