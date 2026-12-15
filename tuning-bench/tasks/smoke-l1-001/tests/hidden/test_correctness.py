#!/usr/bin/env python3
"""隐藏正确性测试：与独立参考实现对比，覆盖边界与随机用例。"""
import os
import random
import sys
import unittest

sys.path.insert(0, os.environ["TB_WS"])
from app import count_duplicates  # noqa: E402


def ref(items):
    return len(items) - len(set(items))


class TestCorrectness(unittest.TestCase):
    def test_edges(self):
        cases = [[], [1], [1, 1], [1, 2, 3], [5] * 100, [-1, -1, 0, 2], [0, 0, 0, 1, 1, 2]]
        for c in cases:
            self.assertEqual(count_duplicates(c), ref(c))

    def test_random(self):
        rng = random.Random(123)
        for _ in range(50):
            n = rng.randrange(0, 500)
            items = [rng.randrange(-50, 50) for _ in range(n)]
            self.assertEqual(count_duplicates(items), ref(items))

    def test_large(self):
        rng = random.Random(7)
        items = [rng.randrange(0, 2000) for _ in range(4000)]
        self.assertEqual(count_duplicates(items), ref(items))


if __name__ == "__main__":
    unittest.main(verbosity=0)