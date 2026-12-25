"""src/disk.py against the metric: every check runs through experiments/validate_disk.py,
so the test suite and the results table cannot disagree."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))


def test_disk_against_metric():
    from validate_disk import disk_checks
    failed, count = [], [0]

    def add(check, reference, value, limit=None, text=None):
        if limit is not None:
            count[0] += 1
            if not value < limit:
                failed.append((check, value, limit))
    disk_checks(add)
    assert count[0] >= 12
    assert not failed, failed


def test_isco_known_values():
    import disk
    assert abs(disk.isco(0.0) - 6) < 1e-12
    assert abs(disk.isco(0.998) - 1.237) < 5e-4
    assert abs(disk.isco(1.0) - 1) < 1e-12
