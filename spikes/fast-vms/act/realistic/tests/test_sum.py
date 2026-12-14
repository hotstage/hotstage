import pytest


@pytest.mark.parametrize("n", range(1, 51))
def test_sum(n):
    assert sum(range(n)) == n * (n - 1) // 2
