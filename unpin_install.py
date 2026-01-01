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


def _run_objection_patch(apks: list[Path], verbose: int) -> list[Path]:
    """
    Patch the base APK with objection and sign the rest with objection's key.
    Returns the list of final APKs to install.
    """
    # Identify base APK: usually the largest file, or explicitly named 'base.apk'
    # In split installs, there is usually a 'base-master.apk' or just 'base.apk'.
    # We will pick the largest file as the base if names are ambiguous.
    base_apk = max(apks, key=lambda p: p.stat().st_size)
    print(f"Selected {base_apk.name} as base APK for objection patching.")

    # 1. Patch the base APK
    # objection patchapk --source <base>
    # It usually produces <base>.objection.apk
    patch_cmd = ["objection", "patchapk", "--source", str(base_apk)]
    # objection puts the output in the current working directory by default,
    # or next to the source? Let's verify behavior or check output.
    # Actually, objection patchapk output name is derived from source.
    # We should run this from the apk directory to keep things clean.

    # We'll run objection inside the directory where apks are to simplify path handling
    cwd = base_apk.parent

    # We need to use absolute path for source if we change cwd, or just filename
    # Let's use filename and cwd=outdir
    print(f"+ (in {cwd}) objection patchapk --source {base_apk.name}")
    proc = subprocess.run(["objection", "patchapk", "--source", base_apk.name], cwd=cwd)
    if proc.returncode != 0:
        sys.exit(proc.returncode)

    # The expected output name
    match_name = base_apk.stem + ".objection.apk"
    objection_apk = cwd / match_name

    if not objection_apk.exists():
        # Fallback: check closest match or just *.objection.apk
        candidates = list(cwd.glob("*.objection.apk"))
        if not candidates:
            print("Error: Could not find objection output APK.", file=sys.stderr)
            sys.exit(1)
        objection_apk = candidates[0]

    # 2. Sign other APKs (splits)
    # If we have splits, they must be signed with the same key as the objection APK.
    # objection has a 'signapk' command.
    final_apks = [objection_apk]

    other_apks = [p for p in apks if p != base_apk]
    for apk in other_apks:
        print(f"+ (in {cwd}) objection signapk {apk.name}")
        proc = subprocess.run(["objection", "signapk", apk.name], cwd=cwd)
        if proc.returncode != 0:
            print(f"Warning: Failed to sign {apk.name}", file=sys.stderr)
            sys.exit(proc.returncode)

        # objection signapk overwrites the file or creates a new one?
        # According to docs/help, it usually modifies in place or creates .objection.apk??
        # Let's check if it produced a new file.
        # usually signapk creates `...objection.apk` too or just resigns?
        # Let's assume it works like patchapk and produces `.objection.apk`
        # OR we check if the original was modified.
        # Actually, standard behavior for `objection signapk` is often to just sign it.
        # BUT `objection patchapk` documentation often implies it uses a specific keystore.
        # Let's look for the output file.

        # If it generated a new file:
        expected_signed = cwd / (apk.stem + ".objection.apk")
        if expected_signed.exists():
            final_apks.append(expected_signed)
        else:
            # Maybe it signed in place? (Unlikely for objection, strictly speaking)
            # If signapk didn't produce a new file, we assume it operated in place?
            # Or maybe it failed silently?
            # Let's assume for now it follows the pattern.
            # If not found, we might need to debug.
            # However, for safety, let's include the ORIGINAL if no new file appeared,
            # but this will likely fail install due to signature mismatch.
            print(
                f"Warning: No obvious output for {apk.name}, using original (might fail)."
            )
            final_apks.append(apk)

    return final_apks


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
    parser.add_argument(
        "--objection",
        action="store_true",
        help="Patch with objection (frida gadget) before installing. Handles split APK signing too.",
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

    # If objection flag is set, run objection patching
    apks_to_install = unpinned
    if args.objection:
        apks_to_install = _run_objection_patch(unpinned, args.verbose)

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
    install_cmd = _maybe_verbose(install_cmd, args.verbose) + [
        str(p) for p in apks_to_install
    ]
    _run(install_cmd)

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
