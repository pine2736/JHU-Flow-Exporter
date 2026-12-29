"""Needs the internet: python -m pytest -m live. Uses the public testing token, five small requests."""

import h5py
import numpy as np
import pytest

from jhu_flow.database import TESTING_TOKEN, Database
from jhu_flow.export import check, export_step


@pytest.mark.live
def test_split_download_equals_one_request(tmp_path):
    ranges, files = ((101, 132), (1, 32), (7, 7)), []
    for limit in (4096, 256):
        folder = tmp_path / str(limit)
        folder.mkdir()
        db = Database("isotropic1024coarse", folder, TESTING_TOKEN)
        files.append(export_step(db, folder, ["pressure"], ranges, 3, limit=limit))
        assert check(files[-1])[1] == []
    with h5py.File(files[0]) as a, h5py.File(files[1]) as b:
        for name in ("data", "xcoor", "ycoor", "zcoor"):
            np.testing.assert_array_equal(a["pressure"][name], b["pressure"][name])
