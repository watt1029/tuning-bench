"""被测模块：重复元素计数。"""


def count_duplicates(items):
    """返回 items 中重复出现的元素次数（总个数 - 不同元素个数）。"""
    seen = []
    dup = 0
    for x in items:
        if x in seen:
            dup += 1
        else:
            seen.append(x)
    return dup