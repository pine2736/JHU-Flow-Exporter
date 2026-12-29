"""One HDF5 file per time step, filled block by block, so that an interrupted export can go on."""

from __future__ import annotations

import json
import time
from pathlib import Path

import h5py
import numpy as np

from .blocks import plan


def say(text):
    print(text, flush=True)


def validate(db, variables, ranges, times):
    known = db.variables()
    for v in variables:
        if v not in known:
            raise ValueError(f"{db.name} has no variable '{v}'; it has {', '.join(known)}")
        for axis, (lo, hi), n, wraps in zip("xyz", ranges, known[v]["grid"], known[v]["periodic"]):
            if lo > hi or not wraps and not 1 <= lo <= hi <= n:
                raise ValueError(f"{axis} = {lo}..{hi} is outside 1..{n} for {db.name} {v}")
        if not 1 <= times[0] <= times[-1] <= known[v]["times"]:
            raise ValueError(f"time steps must be within 1..{known[v]['times']} for {db.name} {v}")


def export_step(db, folder, variables, ranges, t, strides=(1, 1, 1), limit=None, log=say) -> Path:
    """Download one time step. A finished file is left alone, an unfinished one is continued."""
    path = Path(folder) / f"{db.name}_t{t:04d}.h5"
    part = path.with_suffix(".part")
    request = json.dumps(dict(dataset=db.name, t=t, variables=list(variables), strides=list(strides),
                              ranges=[list(r) for r in ranges]))
    for old in (path, part):
        if old.exists():
            with h5py.File(old, "r") as f:
                if f.attrs["request"] != request:
                    raise ValueError(f"{old} holds a different cutout: {f.attrs['request']}. Use another folder.")
    if path.exists():
        log(f"{path.name}: already complete")
        return path

    shape, blocks = plan(ranges, strides, limit or db.limit)
    with h5py.File(part, "a") as f:
        f.attrs.update(request=request, dataset=db.name, t=t, start=[r[0] for r in ranges], strides=strides)
        for v in variables:
            g = f.require_group(v)
            if "done" in g and len(g["done"]) != len(blocks):
                raise ValueError(f"{part} was started with another block size; use the same one or delete it")
            done = g["done"] if "done" in g else g.create_dataset("done", (len(blocks),), "?")
            began, count = time.time(), 0
            left = len(blocks) - int(done[:].sum())
            for i, block in enumerate(blocks):
                if done[i]:
                    continue
                data, coords = db.fetch(v, block.ranges, t, strides)
                where = block.where[::-1]
                if "data" not in g:
                    full = (*shape[::-1], data.shape[-1])
                    d = g.create_dataset("data", full, "f4", chunks=tuple(min(n, 64) for n in full))
                    for k, name in enumerate(("z", "y", "x", "component")):
                        d.dims[k].label = name
                    for name, (axis, _) in coords.items():
                        c = g.create_dataset(name, (full[axis],), "f8")
                        c.attrs["axis"] = "zyx"[axis]
                g["data"][where] = data
                for name, (axis, values) in coords.items():
                    g[name][where[axis]] = values
                f.flush()
                done[i] = True
                f.flush()
                count += 1
                rest = (time.time() - began) / count * (left - count)
                log(f"{path.name}  {v}  block {i + 1}/{len(blocks)}  about {rest:.0f} s left")
    part.rename(path)
    return path


def check(path) -> tuple[list[str], list[str]]:
    """(summary lines, problems) of an exported file."""
    lines, problems = [], []
    with h5py.File(path, "r") as f:
        for v in json.loads(f.attrs["request"])["variables"]:
            if v not in f or "data" not in f[v]:
                problems.append(f"{v}: nothing downloaded")
                continue
            g, d = f[v], f[v]["data"]
            if not g["done"][:].all():
                problems.append(f"{v}: {int((~g['done'][:]).sum())} of {len(g['done'])} blocks missing")
            n = bad = 0
            total, square = np.zeros(d.shape[-1]), np.zeros(d.shape[-1])
            for k in range(0, d.shape[0], 64):
                a = d[k : k + 64].astype("f8").reshape(-1, d.shape[-1])
                good = np.isfinite(a).all(1)
                bad += int((~good).sum())
                n += int(good.sum())
                total += a[good].sum(0)
                square += (a[good] ** 2).sum(0)
            if bad:
                problems.append(f"{v}: {bad} points are not finite")
            mean = total / max(n, 1)
            std = np.sqrt(np.maximum(square / max(n, 1) - mean**2, 0))
            nz, ny, nx, nc = d.shape
            lines.append(f"{v}: {nx} x {ny} x {nz}, {nc} component{'s' * (nc > 1)}, "
                         f"mean {np.array2string(mean, precision=4)}, std {np.array2string(std, precision=4)}")
            for name, c in g.items():
                if "axis" in c.attrs and len(c) > 1:
                    step = np.diff(c[:])
                    if not (step > 0).all():
                        problems.append(f"{v}: {name} does not increase")
                    even = np.allclose(step, step[0], rtol=1e-3)
                    lines.append(f"  {name}: {c[0]:.5g} to {c[-1]:.5g}, " + ("even spacing" if even else "stretched"))
    return lines, problems
