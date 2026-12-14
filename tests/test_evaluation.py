
import pytest

from src.evaluation import calculate_metrics


def test_perfect_matching():

    result = calculate_metrics(100, 0, 0)

    assert result["precision"] == 1.0
    assert result["recall"] == 1.0
    assert result["f1_score"] == 1.0


def test_imperfect_matching():

    result = calculate_metrics(80, 20, 20)

    assert result["precision"] == pytest.approx(0.8)
    assert result["recall"] == pytest.approx(0.8)
    assert result["f1_score"] == pytest.approx(0.8)


def test_no_predictions():

    result = calculate_metrics(0, 0, 100)

    assert result["precision"] == 0.0
    assert result["recall"] == 0.0
    assert result["f1_score"] == 0.0


def test_empty_dataset():

    result = calculate_metrics(0, 0, 0)

    assert result["precision"] == 0.0
    assert result["recall"] == 0.0
    assert result["f1_score"] == 0.0


def test_false_predictions():

    result = calculate_metrics(0, 10, 10)

    assert result["precision"] == 0.0
    assert result["recall"] == 0.0
    assert result["f1_score"] == 0.0
