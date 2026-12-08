"""Temporary: proves CI's Tests job turns red on a failing test (W1.1). Reverted next."""


def test_ci_turns_red_on_a_failing_test():
    assert sum([1, 1]) == 3, "deliberate failure: W1.1's red-check proof"
