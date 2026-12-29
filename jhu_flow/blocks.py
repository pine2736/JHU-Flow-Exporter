"""Split a cutout into requests that the server accepts."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from math import prod


@dataclass(frozen=True)
class Block:
    where: tuple[slice, slice, slice]              # x, y, z position in the exported array
    ranges: tuple[tuple[int, int], ...]            # x, y, z grid indices to request, both ends included


def _raw(points: int, stride: int) -> int:
    """Grid points spanned by `points` samples. The server counts these, not the samples."""
    return (points - 1) * stride + 1


def plan(ranges, strides, limit: int) -> tuple[tuple[int, int, int], list[Block]]:
    """Shape of the export, and the blocks that tile it with at most `limit` grid points each.

    The longest side is halved until a block fits. Every block starts on a sampled point, so the
    stride runs through the seams.
    """
    shape = tuple((hi - lo) // s + 1 for (lo, hi), s in zip(ranges, strides))
    size = list(shape)
    while prod(_raw(n, s) for n, s in zip(size, strides)) > limit:
        side = max(range(3), key=lambda i: _raw(size[i], strides[i]))
        size[side] = (size[side] + 1) // 2

    blocks = []
    for corner in product(*(range(0, n, m) for n, m in zip(shape[::-1], size[::-1]))):
        start = corner[::-1]
        stop = [min(a + m, n) for a, m, n in zip(start, size, shape)]
        blocks.append(Block(
            tuple(slice(a, b) for a, b in zip(start, stop)),
            tuple((lo + a * s, lo + (b - 1) * s) for (lo, _), a, b, s in zip(ranges, start, stop, strides)),
        ))
    return shape, blocks
