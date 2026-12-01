import argparse

import pytest

from vedic_engine.cli import _validate_out


@pytest.mark.parametrize(
    "bad_path",
    [
        "data/exports/my_batch.csv",
        "data/exports/daily_snapshot.json",
        "output.parquet",
        "RESULTS.CSV",
    ],
)
def test_validate_out_rejects_file_suffixes(bad_path):
    with pytest.raises(argparse.ArgumentTypeError):
        _validate_out(bad_path)


@pytest.mark.parametrize(
    "good_path",
    [
        "data/exports",
        "data/exports/my_batch_run",
        "exports/run_2024_01",
    ],
)
def test_validate_out_accepts_directories(good_path):
    assert _validate_out(good_path) == good_path
