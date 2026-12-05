"""Helpers for comparing the results of repeated requests, shared by the probe and the replay runner."""


def distinct_results(results: list) -> list:
    """Return each different result once, in the order first seen.

    Results are compared with ==, not hashed, so a result may hold lists, such as the alternative
    tokens of an answer.
    """
    distinct = []
    for result in results:
        if result not in distinct:
            distinct.append(result)
    return distinct
