"""Offline tests with a stand-in for the database; test_live.py talks to the real one."""

import h5py
import numpy as np
import pytest
import requests

from jhu_flow import database
from jhu_flow.blocks import plan
from jhu_flow.database import Database, DownloadError
from jhu_flow.export import check, export_step, validate
from jhu_flow.plot import plane, save


def field(x, y, z, c):
    return x + 1000 * y + 1e6 * z + 0.25 * c


class Fake:
    name, limit = "fake", 500

    def __init__(self, fail_at=None):
        self.calls, self.fail_at = [], fail_at

    def variables(self):
        return {"velocity": dict(grid=(64, 64, 64), periodic=(True, False, True), times=5)}

    def fetch(self, variable, ranges, t, strides):
        if len(self.calls) == self.fail_at:
            raise DownloadError("line dropped")
        self.calls.append(ranges)
        x, y, z = (np.arange(lo, hi + 1, s, dtype="f8") for (lo, hi), s in zip(ranges, strides))
        c = np.arange(3)
        a = field(x[None, None, :, None], y[None, :, None, None], z[:, None, None, None], c)
        # stretched y and a staggered z axis, as in the channel and the boundary layer
        return a, {"xcoor": (2, x), "ycoor": (1, y**2), "zcoor_uv": (0, z - 0.5), "zcoor_w": (0, z)}


@pytest.mark.parametrize("seed", range(20))
def test_blocks_tile_the_cutout_once(seed):
    rng = np.random.default_rng(seed)
    lo, n, strides = rng.integers(1, 50, 3), rng.integers(1, 90, 3), [int(s) for s in rng.integers(1, 5, 3)]
    ranges, limit = [(int(a), int(a + b - 1)) for a, b in zip(lo, n)], int(rng.integers(1, 3000))
    shape, blocks = plan(ranges, strides, limit)
    hits = np.zeros(shape, int)
    for b in blocks:
        hits[b.where] += 1
        assert np.prod([q - p + 1 for p, q in b.ranges]) <= limit
        for (p, q), w, (first, last), s in zip(b.ranges, b.where, ranges, strides):
            assert (p, q) == (first + w.start * s, first + (w.stop - 1) * s) and q <= last
    assert (hits == 1).all()


def test_seams_and_coordinates(tmp_path):
    ranges, strides = ((3, 40), (1, 20), (5, 30)), (3, 1, 2)
    path = export_step(Fake(), tmp_path, ["velocity"], ranges, 1, strides, log=lambda *_: None)
    x, y, z = np.arange(3, 41, 3), np.arange(1, 21), np.arange(5, 31, 2)
    with h5py.File(path) as f:
        g = f["velocity"]
        np.testing.assert_array_equal(
            g["data"][:], field(x[None, None, :, None], y[None, :, None, None], z[:, None, None, None], np.arange(3)).astype("f4"))
        np.testing.assert_array_equal(g["xcoor"], x)
        np.testing.assert_array_equal(g["ycoor"], y**2)
        np.testing.assert_array_equal(g["zcoor_w"], z)
    lines, problems = check(path)
    assert not problems and any("ycoor" in s and "stretched" in s for s in lines)


def test_interrupted_export_goes_on(tmp_path):
    ranges, broken = ((1, 16), (1, 16), (1, 16)), Fake(fail_at=5)
    with pytest.raises(DownloadError):
        export_step(broken, tmp_path, ["velocity"], ranges, 2, log=lambda *_: None)
    assert "blocks missing" in check(tmp_path / "fake_t0002.part")[1][0]
    again = Fake()
    path = export_step(again, tmp_path, ["velocity"], ranges, 2, log=lambda *_: None)
    assert not set(again.calls) & set(broken.calls) and len(again.calls) + len(broken.calls) == len(plan(ranges, (1, 1, 1), 500)[1])
    assert check(path)[1] == []
    final = Fake()
    export_step(final, tmp_path, ["velocity"], ranges, 2, log=lambda *_: None)
    assert final.calls == []


def test_other_cutout_is_not_overwritten(tmp_path):
    export_step(Fake(), tmp_path, ["velocity"], ((1, 4), (1, 4), (1, 4)), 1, log=lambda *_: None)
    with pytest.raises(ValueError, match="different cutout"):
        export_step(Fake(), tmp_path, ["velocity"], ((1, 5), (1, 4), (1, 4)), 1, log=lambda *_: None)


def test_bad_values_are_reported(tmp_path):
    path = export_step(Fake(), tmp_path, ["velocity"], ((1, 4), (1, 4), (1, 4)), 1, log=lambda *_: None)
    with h5py.File(path, "a") as f:
        f["velocity/data"][0, 0, 0] = np.nan
    assert "1 points are not finite" in check(path)[1][0]


@pytest.mark.parametrize("variables, ranges, times", [
    (["speed"], ((1, 4),) * 3, [1]), (["velocity"], ((1, 4), (0, 4), (1, 4)), [1]), (["velocity"], ((1, 4),) * 3, [6]),
])
def test_wrong_requests_stop_before_the_download(variables, ranges, times):
    with pytest.raises(ValueError):
        validate(Fake(), variables, ranges, times)


def test_periodic_axis_may_wrap():
    validate(Fake(), ["velocity"], ((-3, 4), (1, 4), (60, 70)), [1])


def test_token_never_shows_in_errors(monkeypatch):
    monkeypatch.setattr(database, "WAITS", (0,))
    db, tries = Database.__new__(Database), []
    db.token, db._cube = "my-secret", None

    def get(*a, **k):
        tries.append(1)
        raise requests.ConnectionError("https://host/?token=my-secret&x=1")

    db._get = get
    with pytest.raises(DownloadError) as e:
        db.fetch("velocity", ((1, 2),) * 3, 1, (1, 1, 1))
    assert "my-secret" not in str(e.value) and len(tries) == 2


def test_own_token_is_stored_privately(tmp_path, monkeypatch):
    monkeypatch.delenv("JHTDB_TOKEN", raising=False)
    monkeypatch.setattr(database, "TOKEN_FILE", tmp_path / "token")
    assert database.read_token() == database.TESTING_TOKEN
    database.save_token("abc")
    assert database.read_token() == "abc"
    assert (tmp_path / "token").stat().st_mode & 0o077 == 0


def test_planes(tmp_path):
    path = export_step(Fake(), tmp_path, ["velocity"], ((1, 6), (1, 5), (1, 4)), 1, log=lambda *_: None)
    h, x, v, z, a = plane(path, "velocity", "y", 2, 0)
    assert (h, v, a.shape) == ("x", "z", (4, 6))
    np.testing.assert_array_equal(a, field(np.arange(1, 7), 3, np.arange(1, 5)[:, None], 0))
    np.testing.assert_array_equal(z, np.arange(1, 5) - 0.5)
    np.testing.assert_array_equal(plane(path, "velocity", "y", 2, 2)[3], np.arange(1, 5))  # w sits half a cell higher
    save(path, "velocity", "z", 0, None, tmp_path / "p.png")
    assert (tmp_path / "p.png").stat().st_size > 5000
