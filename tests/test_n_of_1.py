import pytest

from longevidade.algorithms.n_of_1 import INFERENCE_METHOD, analyze_n_of_1

def test_n_of_1_analysis():
    # 14 dias de controle (HRV média ~50 ms)
    control = [48, 52, 50, 49, 51, 50, 47, 53, 51, 49, 50, 52, 48, 50]
    # 14 dias de tratamento com melhora (HRV média ~65 ms)
    treatment = [63, 67, 65, 64, 66, 65, 62, 68, 66, 64, 65, 67, 63, 65]

    res = analyze_n_of_1(control, treatment)
    assert res["control_mean"] == 50.0
    assert res["treatment_mean"] == 65.0
    assert res["diff_mean"] == 15.0
    assert res["cohens_d"] > 1.5  # Efeito grande
    assert res["statistically_significant"] is True
    assert res["effect_interpretation"] == "Grande"
    assert res["inference"]["method"] == INFERENCE_METHOD


@pytest.mark.parametrize(
    ("control", "treatment", "reason", "difference"),
    [
        ([4, 4, 4], [4, 4, 4], "zero_variance", 0),
        ([4, 4, 4], [9, 9, 9], "zero_variance", 5),
        ([4, 4, 4], [8, 9, 7], "zero_variance", 4),
        ([1, 2, 2, 3], [5, 7, 6, 6], "temporal_trend", 4),
        ([1, None, 3], [8, 6, 7], "insufficient_observations", 5),
        ([], [8, 6, 7], "insufficient_observations", None),
        ([1, 3, float("inf"), 2], [8, 6, 7], "incompatible_observations", 5),
    ],
)
def test_unavailable_inference_preserves_observed_difference(control, treatment, reason, difference):
    result = analyze_n_of_1(control, treatment)
    assert result["diff_mean"] == difference
    assert result["inference"]["status"] == "unavailable"
    assert result["inference"]["reason"] == reason
    assert result["inference"]["method"] is None
    assert all(result[field] is None for field in (
        "cohens_d", "p_value", "statistically_significant", "effect_interpretation",
    ))


def test_equal_nonconstant_series_and_observed_zero():
    result = analyze_n_of_1([0, -1, 1], [0, -1, 1])
    assert result["diff_mean"] == 0
    assert result["diff_pct"] is None
    assert result["inference"]["status"] == "exploratory"
    assert result["p_value"] == 1.0
    assert result["cohens_d"] == 0
    assert result["statistically_significant"] is False
