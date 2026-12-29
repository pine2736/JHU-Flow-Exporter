import argparse
import getpass
from math import prod
from pathlib import Path

from .blocks import plan


def pair(p, *names, **kw):
    p.add_argument(*names, nargs=2, type=int, metavar=("FIRST", "LAST"), **kw)


def main(argv=None):
    p = argparse.ArgumentParser(prog="jhu_flow", description="Export blocks of the Johns Hopkins Turbulence Databases.")
    sub = p.add_subparsers(dest="tool", required=True)
    sub.add_parser("login", help="store your own token on this computer")
    s = sub.add_parser("info", help="variables, grid and time steps of a data set")
    s.add_argument("dataset")
    s = sub.add_parser("export", help="download a block to HDF5, one file per time step")
    s.add_argument("dataset")
    s.add_argument("--var", nargs="+", default=["velocity"])
    for axis in "xyz":
        pair(s, f"--{axis}", required=True, help=f"{axis} indices, from 1, both included")
    pair(s, "--t", default=(1, 1), help="time steps (default 1 1)")
    s.add_argument("--stride", nargs=3, type=int, default=(1, 1, 1), metavar=("SX", "SY", "SZ"))
    s.add_argument("--limit", type=int, help="grid points per request (default: chosen from the token)")
    s.add_argument("-o", "--output", type=Path, default=Path("data"))
    s.add_argument("--dry-run", action="store_true", help="only print the plan")
    s = sub.add_parser("check", help="look for gaps and bad values")
    s.add_argument("files", type=Path, nargs="+")
    s = sub.add_parser("plot", help="picture of one plane")
    s.add_argument("file", type=Path)
    s.add_argument("--var", default="velocity")
    s.add_argument("--normal", choices="xyz", default="z")
    s.add_argument("--index", type=int, default=0, help="plane number within the file, from 0")
    s.add_argument("--component", type=int, choices=(0, 1, 2), help="default: magnitude")
    s.add_argument("-o", "--output", type=Path, default=Path("plane.png"))
    a = p.parse_args(argv)

    if a.tool == "login":
        from .database import TOKEN_FILE, save_token
        save_token(getpass.getpass("Token (not shown): "))
        print(f"saved to {TOKEN_FILE}, readable by you only")
    elif a.tool == "check":
        from .export import check
        failed = False
        for path in a.files:
            lines, problems = check(path)
            print(path, *lines, *(f"PROBLEM  {x}" for x in problems), sep="\n")
            failed |= bool(problems)
        raise SystemExit(int(failed))
    elif a.tool == "plot":
        from .plot import save
        save(a.file, a.var, a.normal, a.index, a.component, a.output)
        print("wrote", a.output)
    else:
        from .database import Database, DownloadError
        if a.tool == "info":
            db = Database(a.dataset, Path("."))
            print(db.name, "-", db.meta.get("name", ""))
            for v, i in db.variables().items():
                print(f"  {v:20s} {' x '.join(map(str, i['grid'])):>20s}   {i['times']} time steps")
            return
        from .export import export_step, validate
        ranges, times = (a.x, a.y, a.z), range(a.t[0], a.t[1] + 1)
        db = Database(a.dataset, a.output)
        try:
            validate(db, a.var, ranges, times)
            shape, blocks = plan(ranges, a.stride, a.limit or db.limit)
            print(f"{' x '.join(map(str, shape))} points, {len(times)} time step(s), {', '.join(a.var)}: "
                  f"{len(blocks) * len(times) * len(a.var)} requests of up to "
                  f"{max(prod(hi - lo + 1 for lo, hi in b.ranges) for b in blocks)} grid points")
            if not a.dry_run:
                for t in times:
                    print("wrote", export_step(db, a.output, a.var, ranges, t, a.stride, a.limit))
        except (ValueError, DownloadError) as e:
            raise SystemExit(f"error: {e}")


if __name__ == "__main__":
    main()
