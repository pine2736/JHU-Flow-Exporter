<h1 align="center">JHU Flow Exporter</h1>

<p align="center">Download blocks of the Johns Hopkins Turbulence Databases to HDF5, of any size, from one command</p>

<p align="center">
  <a href="#quick-start">Quick start</a> · <a href="#what-it-takes-care-of">What it takes care of</a> · <a href="#file-layout">File layout</a> · <a href="README_zh.md">中文</a>
</p>

<p align="center"><img src="docs/demo.gif" width="800" alt="A plane of isotropic turbulence arriving piece by piece: speed on the left, vorticity on the right"></p>

<p align="center"><sub>A 512 × 512 plane of isotropic turbulence, exported in 64 requests with the public testing token. The export took under three minutes and is replayed here; the vorticity is computed from the downloaded velocity.</sub></p>

The [Johns Hopkins Turbulence Databases](https://turbulence.pha.jhu.edu/) (JHTDB) hold direct and large-eddy simulations far too large to download whole. The official Python client returns one cutout at a time, with a limit on its size. This tool turns that into an export: give the range you need, and get one checked file per time step, ready for training a model or for post-processing.

## Quick start

```bash
pip install .

python -m jhu_flow info channel                        # variables, grid size, time steps
python -m jhu_flow export isotropic1024coarse \
    --x 1 64 --y 1 64 --z 512 512 --t 1 2 -o data      # one HDF5 file per time step
python -m jhu_flow check data/*.h5                     # gaps, bad values, coordinates
python -m jhu_flow plot data/isotropic1024coarse_t0001.h5
```

This works at once with the public testing token, which allows 4,096 grid points per request. For larger exports, ask JHTDB for a [token of your own](https://turbulence.pha.jhu.edu/authtoken.aspx) and store it once with `python -m jhu_flow login`. It stays in your home folder, readable only by you, and is removed from error messages. The environment variable `JHTDB_TOKEN` works too.

Add `--dry-run` to see the number of requests first, `--var velocity pressure` for several variables, and `--stride 4 4 4` to sample every fourth point.

The same command works for other data sets, with their own grids and units:

<p align="center"><img src="docs/slices.png" width="840" alt="Planes of isotropic turbulence, the stable atmospheric boundary layer and channel flow, exported with this tool"></p>

## What it takes care of

- **Size limits.** A large range is split into requests that the server accepts, and the pieces are written straight into place. Memory holds one piece at a time. A plane fetched in one request and in four pieces is identical, bit for bit.
- **Interruptions.** Each piece is recorded once it is on disk. Run the same command again and only the missing pieces are fetched. Dropped connections and server errors are retried with growing pauses; wrong requests stop at once with a clear message.
- **Grids.** Coordinates come from the database, not from an assumed spacing. This keeps the stretched wall-normal grid of the channel and the staggered grid of the atmospheric boundary layer, where the vertical velocity sits half a cell above the horizontal ones.
- **Checks.** `check` reports missing pieces, values that are not finite and coordinates out of order, and prints the mean and standard deviation of each component.

**On SciServer.** Inside a SciServer container, the tool uses the preinstalled client `giverny`, which reads the files directly, and makes larger requests. The two clients share one interface; this version has so far been run only from a local computer.

## File layout

`isotropic1024coarse_t0001.h5` holds one group per variable:

| Entry | Content |
|---|---|
| `velocity/data` | `float32`, order (*z*, *y*, *x*, component) |
| `velocity/xcoor`, `ycoor`, `zcoor` | coordinates; `zcoor_uv` and `zcoor_w` on the staggered grid |
| `velocity/done` | which pieces have been written |
| file attributes | data set, time step, ranges and strides |

```python
import h5py
with h5py.File("data/isotropic1024coarse_t0001.h5") as f:
    u = f["velocity/data"][..., 0]      # (z, y, x)
    x = f["velocity/xcoor"][:]
```

## Tests

`python -m pytest` runs offline against a stand-in for the database: the split covers every point once, an interrupted export resumes, nothing is overwritten. `python -m pytest -m live` repeats the comparison above on the real server.

## Acknowledgements

Data and access come from the [Johns Hopkins Turbulence Databases](https://turbulence.pha.jhu.edu/) and their client [giverny](https://github.com/sciserver/giverny). If you use the data, please cite them as described [on their site](https://turbulence.pha.jhu.edu/citing.aspx). Released under the [MIT License](LICENSE).
