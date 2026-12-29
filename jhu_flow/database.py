"""Connection to the database through its official client."""

from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np

TESTING_TOKEN = "edu.jhu.pha.turbulence.testing-201406"  # public, at most 4096 points per request
TOKEN_FILE = Path.home() / ".jhtdb_token"
WAITS = (2, 5, 15, 45)  # seconds before each new attempt


class DownloadError(RuntimeError):
    pass


def read_token() -> str:
    """$JHTDB_TOKEN, else the file written by `login`, else the public testing token."""
    token = os.environ.get("JHTDB_TOKEN", "").strip()
    if not token and TOKEN_FILE.exists():
        token = TOKEN_FILE.read_text().strip()
    return token or TESTING_TOKEN


def save_token(token: str):
    TOKEN_FILE.touch(mode=0o600)
    TOKEN_FILE.chmod(0o600)
    TOKEN_FILE.write_text(token.strip() + "\n")


def is_temporary(error: Exception) -> bool:
    """Worth another attempt: dropped connections, broken replies, busy server."""
    import requests

    text = str(error)
    return (isinstance(error, (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError))
            or isinstance(error, ValueError) and "JSON" in type(error).__name__
            or "HTTP Error 5" in text or "HTTP Error 429" in text or "not filled correctly" in text)


class Database:
    """One data set. On SciServer the client `giverny` reads the files directly, elsewhere
    `givernylocal` goes through the web service; both offer the same functions."""

    def __init__(self, name: str, folder, token: str | None = None):
        try:
            from giverny.turbulence_dataset import turb_dataset
            from giverny.turbulence_toolkit import getCutout
            self.cloud = True
        except ImportError:
            from givernylocal.turbulence_dataset import turb_dataset
            from givernylocal.turbulence_toolkit import getCutout
            self.cloud = False
        self.name = name
        self.token = token or read_token()
        self._get = getCutout
        self._cube = turb_dataset(dataset_title=name, output_path=str(folder), auth_token=self.token)
        self.meta = self._cube.metadata["datasets"][name]

    @property
    def limit(self) -> int:
        """Grid points per request that go through reliably."""
        if self.token == TESTING_TOKEN:
            return 4096
        return 256**3 if self.cloud else 128**3

    def variables(self) -> dict[str, dict]:
        """Every variable stored on the grid: its points in x, y, z, which axes wrap, and its time steps."""
        out, default = {}, self.meta["simulation"]
        for v in self.meta["physicalVariables"]:
            if v["isPersistent"]:
                axes = [v.get(k, default[k]) for k in ("xlims", "ylims", "zlims")]
                out[v["code"]] = dict(grid=tuple(a["n"] for a in axes), periodic=tuple(a["isPeriodic"] for a in axes),
                                      times=v.get("tlims", default["tlims"])["n"])
        return out

    def fetch(self, variable, ranges, t, strides):
        """Array (z, y, x, component) and its coordinates {name: (axis, values)}."""
        box = np.array([*ranges, (t, t)])
        for wait in (*WAITS, None):
            try:
                data = self._get(self._cube, variable, box, np.array([*strides, 1]), verbose=False)
                break
            except Exception as e:
                # the address in a connection error contains the token
                text = str(e).replace(self.token, "<token>")
                if wait is None or not is_temporary(e):
                    raise DownloadError(f"{variable}, t = {t}, x, y, z = {ranges}: {text}") from None
            print(f"  no answer, next attempt in {wait} s")
            time.sleep(wait)
        array = next(iter(data.data_vars.values()))
        axis = {"z": 0, "y": 1, "x": 2}
        coords = {k: (axis[k[0]], np.asarray(v.values)) for k, v in data.coords.items() if k[0] in axis}
        return np.asarray(array.values, "f4"), coords
