import os

import pytest


@pytest.mark.benchmark
def test_synthetic_500_entry_benchmark():
    if os.getenv("EMOSENSE_RUN_BENCHMARK") != "1":
        pytest.skip("Set EMOSENSE_RUN_BENCHMARK=1 to run the 500-entry benchmark.")

    from scripts.performance_benchmark import run_benchmark

    result = run_benchmark()
    assert result["dataset_size"] == 500
    assert result["success_count"] == 500
    assert result["failure_count"] == 0
    assert result["isolated_synthetic_row_count"] == 500
