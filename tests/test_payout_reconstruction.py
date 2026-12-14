
from src.payout_reconstruction import (
    find_combinations,
    reconstruct_operations,
    resolve_conflicts
)


def test_single_transaction():

    candidates = [("L1", 5000)]

    solutions = find_combinations(candidates, 5000)

    assert len(solutions) == 1
    assert solutions[0] == (("L1", 5000),)


def test_multiple_transactions():

    candidates = [
        ("L1", 934),
        ("L2", 3786)
    ]

    solutions = find_combinations(candidates, 4720)

    assert len(solutions) == 1
    assert len(solutions[0]) == 2


def test_no_solution():

    candidates = [
        ("L1", 1000),
        ("L2", 2000)
    ]

    solutions = find_combinations(candidates, 5000)

    assert solutions == []


def test_multiple_solutions():

    candidates = [
        ("L1", 5000),
        ("L2", 2000),
        ("L3", 3000)
    ]

    solutions = find_combinations(candidates, 5000)

    assert len(solutions) == 2


def test_negative_amount():

    candidates = [
        ("L1", 7000),
        ("L2", -2000)
    ]

    solutions = find_combinations(candidates, 5000)

    assert len(solutions) == 1
    assert len(solutions[0]) == 2


def test_empty_candidates():

    solutions = find_combinations([], 5000)

    assert solutions == []


def test_conflicting_operations():

    operations = {
        "B1": {
            "amount_minor": 5000,
            "candidates": [("L1", 5000)]
        },
        "B2": {
            "amount_minor": 5000,
            "candidates": [("L1", 5000)]
        }
    }

    results = reconstruct_operations(operations)
    results = resolve_conflicts(results)

    assert results["B1"]["status"] == "AMBIGUOUS"
    assert results["B2"]["status"] == "AMBIGUOUS"


def test_independent_operations():

    operations = {
        "B1": {
            "amount_minor": 5000,
            "candidates": [("L1", 5000)]
        },
        "B2": {
            "amount_minor": 3000,
            "candidates": [("L2", 3000)]
        }
    }

    results = reconstruct_operations(operations)
    results = resolve_conflicts(results)

    assert results["B1"]["status"] == "MATCHED"
    assert results["B2"]["status"] == "MATCHED"


def test_conflict_with_ambiguous_operation():

    operations = {
        "B1": {
            "amount_minor": 5000,
            "candidates": [("L1", 5000)]
        },
        "B2": {
            "amount_minor": 5000,
            "candidates": [
                ("L1", 5000),
                ("L2", 5000)
            ]
        }
    }

    results = reconstruct_operations(operations)
    results = resolve_conflicts(results)

    assert results["B1"]["status"] == "AMBIGUOUS"
    assert results["B2"]["status"] == "AMBIGUOUS"
