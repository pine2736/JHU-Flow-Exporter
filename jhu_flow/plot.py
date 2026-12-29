"""Picture of one plane of an exported file."""

from __future__ import annotations

import h5py
import numpy as np


def plane(path, variable, normal="z", index=0, component=None):
    """(horizontal name, values, vertical name, values, 2-D field). A vector gives its magnitude."""
    with h5py.File(path, "r") as f:
        g = f[variable]
        k = "zyx".index(normal)
        a = np.take(g["data"], index, axis=k) if g["data"].size < 5e7 else g["data"][(slice(None),) * k + (index,)]
        axes = {}
        for name, c in g.items():
            # a staggered grid has two z axes: zcoor_w for the vertical velocity, zcoor_uv for the rest
            if "axis" in c.attrs and (c.attrs["axis"] not in axes or name.endswith("_w") and component == 2):
                axes[c.attrs["axis"]] = c[:]
    if component is None and a.shape[-1] == 1:
        component = 0
    field = np.linalg.norm(a, axis=-1) if component is None else a[..., component]
    v, h = [n for n in "zyx" if n != normal]
    return h, axes[h], v, axes[v], field


def draw(ax, path, variable, normal="z", index=0, component=None, **style):
    h, x, v, y, field = plane(path, variable, normal, index, component)
    if len(x) < 2 or len(y) < 2:
        raise ValueError(f"the export is one point thick; choose the normal direction with --normal (now {normal})")
    image = ax.pcolormesh(x, y, field, shading="nearest", rasterized=True, **style)
    ax.set(xlabel=f"${h}$", ylabel=f"${v}$", aspect="equal")
    return image


def save(path, variable, normal, index, component, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 5), layout="constrained")
    name = variable if component is None else f"{variable} {'xyz'[component]}"
    fig.colorbar(draw(ax, path, variable, normal, index, component), ax=ax, label=name)
    fig.savefig(output, dpi=200)
