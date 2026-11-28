#!/usr/bin/env python3
"""Download the static uv binary and stage it for Tauri's ``externalBin``.

The desktop app ships uv instead of a frozen Python tree: on first launch the
Rust shell asks uv to provide CPython 3.12 and install crewsaidarr into a writable
runtime directory, which keeps the installer small.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

# Pinned uv release (D-H5/D-M5). Bump together with the installers in
# crewsaidarr/website/install.sh and install.ps1. The archive is verified against
# the release's <archive>.sha256 sidecar before extraction, so a bumped
# version is still hash-checked without embedding hashes here.
UV_VERSION = "0.13.10"

desktop = Path(__file__).resolve().parents[1]
binaries = desktop / "src-tauri" / "binaries"

release_url = "https://github.com/astral-sh/uv/releases/download"

uv_targets = {
    "x86_64-unknown-linux-gnu": "x86_64-unknown-linux-gnu",
    "aarch64-unknown-linux-gnu": "aarch64-unknown-linux-gnu",
    "x86_64-unknown-linux-musl": "x86_64-unknown-linux-musl",
    "aarch64-unknown-linux-musl": "aarch64-unknown-linux-musl",
    "x86_64-apple-darwin": "x86_64-apple-darwin",
    "aarch64-apple-darwin": "aarch64-apple-darwin",
    "x86_64-pc-windows-msvc": "x86_64-pc-windows-msvc",
    "aarch64-pc-windows-msvc": "aarch64-pc-windows-msvc",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Stage the uv sidecar")
    parser.add_argument("--triple", default=None, help="target triple (defaults to the Rust host)")
    parser.add_argument(
        "--version",
        default=UV_VERSION,
        help=f"uv release tag, for example {UV_VERSION} (default: {UV_VERSION}; "
        "'latest' is rejected so release builds stay reproducible)",
    )
    args = parser.parse_args(argv)

    if args.version == "latest":
        parser.error(
            "'latest' is not accepted: pass an explicit --version so the "
            f"bundled uv is reproducible (current pin: {UV_VERSION})"
        )

    triple = args.triple or host_triple()
    asset = uv_targets.get(triple)

    if asset is None:
        print(f"no uv build for {triple}", file=sys.stderr)
        return 2

    windows = triple.endswith("windows-msvc")
    archive = f"uv-{asset}.zip" if windows else f"uv-{asset}.tar.gz"
    base = f"{release_url}/{args.version}"
    url = f"{base}/{archive}"

    binaries.mkdir(parents=True, exist_ok=True)
    suffix = ".exe" if windows else ""
    target = binaries / f"uv-{triple}{suffix}"

    print(f"downloading {url}", flush=True)

    with tempfile.TemporaryDirectory() as temp_dir:
        download = Path(temp_dir) / archive
        fetch(url, download)
        binary = extract(download, f"uv{suffix}", temp_dir)
        shutil.copy2(binary, target)

    if suffix == "":
        target.chmod(target.stat().st_mode | 0o111)

    size = target.stat().st_size / (1024 * 1024)
    print(f"{target.name}: {size:.1f} MiB")
    return 0


def fetch(url: str, destination: Path) -> None:
    """Download ``url`` and verify it against the release's ``.sha256`` sidecar.

    Fails closed: a missing/unparsable sidecar or a hash mismatch aborts the
    build instead of staging an unverified binary.
    """
    request = urllib.request.Request(url, headers={"User-Agent": "ce-underscore-build"})

    try:
        with (
            urllib.request.urlopen(request, timeout=60) as response,
            destination.open("wb") as handle,
        ):
            shutil.copyfileobj(response, handle)
    except urllib.error.URLError as exc:
        raise SystemExit(f"could not download {url}: {exc}") from exc

    checksum_request = urllib.request.Request(
        f"{url}.sha256", headers={"User-Agent": "ce-underscore-build"}
    )
    try:
        with urllib.request.urlopen(checksum_request, timeout=60) as response:
            expected = response.read().decode("ascii").split()[0].strip().lower()
    except (urllib.error.URLError, ValueError, IndexError) as exc:
        raise SystemExit(f"could not fetch the sha256 sidecar for {url}: {exc}") from exc

    actual = hashlib.sha256(destination.read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"sha256 mismatch for {url} (want {expected}, got {actual})")


def extract(archive: Path, name: str, temp_dir: str) -> Path:
    """Extract the ``name`` entry from a uv release archive.

    Windows releases are zips with flat entries such as ``uv.exe`` while unix
    releases are tarballs nested under ``uv-<triple>/``, so members are matched
    on their basename instead of requiring a directory prefix.
    """
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            member = find_member(bundle.namelist(), name)
            # ZipFile.extract() would honour a malicious member path (zip-slip),
            # so write the single matched member ourselves after validating it
            # stays inside temp_dir.
            target = (Path(temp_dir) / Path(member).name).resolve()
            if target.parent != Path(temp_dir).resolve():
                raise SystemExit(f"refusing to extract unsafe zip member: {member}")
            target.write_bytes(bundle.read(member))
            return target

    with tarfile.open(archive) as bundle:
        member = find_member(bundle.getnames(), name)
        bundle.extract(bundle.getmember(member), temp_dir, filter="data")
        return Path(temp_dir) / member


def host_triple() -> str:
    # Older rustc releases predate --print host-tuple.
    probe = subprocess.run(["rustc", "--print", "host-tuple"], capture_output=True, text=True)

    if probe.returncode == 0 and probe.stdout.strip():
        return probe.stdout.strip()

    verbose = subprocess.run(["rustc", "-Vv"], capture_output=True, text=True, check=True)

    for line in verbose.stdout.splitlines():
        if line.startswith("host:"):
            return line.split(":", 1)[1].strip()

    raise SystemExit("could not determine the Rust host triple; pass --triple")


def find_member(members: list[str], name: str) -> str:
    """Return the archive member whose basename matches ``name``.

    Raises FileNotFoundError listing the available members when nothing
    matches, so a bad release layout fails with a readable message instead of
    a bare StopIteration.
    """
    for member in members:
        if Path(member).name == name:
            return member

    listing = "\n".join(f"  {member}" for member in members)
    raise FileNotFoundError(f"{name} not found in uv archive; members:\n{listing}")


if __name__ == "__main__":
    raise SystemExit(main())
