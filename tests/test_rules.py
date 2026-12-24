from copilot import rules


def test_failures_are_in_order_and_only_in_the_test_period():
    times = [t for pair in rules.FAILURES.values() for t in pair]
    assert times == sorted(times)
    assert times[0] - rules.WARN >= rules.TEST_FROM > rules.CHOOSE_FROM
