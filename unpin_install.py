#!/usr/bin/env python3
"""
Fetch, patch, and reinstall an app from a connected device using android-unpinner.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def _run(cmd: list[str]) -> None:
    print("+ " + " ".join(cmd), flush=True)
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        sys.exit(proc.returncode)


def _maybe_verbose(cmd: list[str], verbose: int) -> list[str]:
    if verbose <= 0:
        return cmd
    return cmd + (["-v"] * verbose)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch, patch, and reinstall an app using android-unpinner."
    )
    parser.add_argument("package", help="Android package name (e.g., com.example.app)")
    parser.add_argument(
        "--outdir",
        default=None,
        help="Directory to store APKs (default: ./apks/<package>)",
    )
    parser.add_argument(
        "--device",
        "-d",
        default=None,
        help="ADB device serial to use if multiple devices are connected",
    )
    parser.add_argument(
        "--force",
        "-f",
        action="store_true",
        help="Pass --force to android-unpinner commands",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="count",
        default=0,
        help="Increase verbosity (repeatable)",
    )
    parser.add_argument(
        "--uninstall-first",
        action="store_true",
        help="Uninstall the app before reinstalling (uses adb uninstall)",
    )
    args = parser.parse_args()

    outdir = Path(args.outdir) if args.outdir else Path("apks") / args.package
    outdir.mkdir(parents=True, exist_ok=True)

    get_cmd = ["android-unpinner", "get-apks"]
    if args.force:
        get_cmd.append("--force")
    if args.device:
        get_cmd += ["--device", args.device]
    get_cmd = _maybe_verbose(get_cmd, args.verbose) + [args.package, str(outdir)]
    _run(get_cmd)

    apks = sorted(
        p for p in outdir.glob("*.apk") if not p.name.endswith(".unpinned.apk")
    )
    if not apks:
        print(f"No APKs found in {outdir}", file=sys.stderr)
        return 1

    patch_cmd = ["android-unpinner", "patch-apks"]
    if args.force:
        patch_cmd.append("--force")
    patch_cmd = _maybe_verbose(patch_cmd, args.verbose) + [str(p) for p in apks]
    _run(patch_cmd)

    unpinned = sorted(outdir.glob("*.unpinned.apk"))
    if not unpinned:
        print(f"No patched APKs found in {outdir}", file=sys.stderr)
        return 1

    if args.uninstall_first:
        adb_cmd = ["adb"]
        if args.device:
            adb_cmd += ["-s", args.device]
        adb_cmd += ["uninstall", args.package]
        # Ignore failure if the app is not installed.
        subprocess.run(adb_cmd)

    install_cmd = ["android-unpinner", "install"]
    if args.force:
        install_cmd.append("--force")
    if args.device:
        install_cmd += ["--device", args.device]
    install_cmd = _maybe_verbose(install_cmd, args.verbose) + [str(p) for p in unpinned]
    _run(install_cmd)

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
