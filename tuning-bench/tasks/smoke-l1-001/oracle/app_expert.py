"""被测模块：重复元素计数。"""


def count_duplicates(items):
    """返回 items 中重复出现的元素次数（总个数 - 不同元素个数）。"""
    return len(items) - len(set(items))