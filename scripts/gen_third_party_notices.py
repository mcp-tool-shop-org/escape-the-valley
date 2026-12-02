#!/usr/bin/env python3
"""Generate THIRD_PARTY_NOTICES.txt and prune/verify against PyInstaller TOC/bundle (issue #28).

Usage:
    python scripts/gen_third_party_notices.py [--release] [output_path]
    python scripts/gen_third_party_notices.py [--release] --prune-toc <build_dir> [notices_path]
    python scripts/gen_third_party_notices.py --verify-toc <build_dir> [notices_path]
    python scripts/gen_third_party_notices.py --verify-bundle <binary_path>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from escape_the_valley.notices import (  # noqa: E402
    prune_notices_to_toc,
    verify_bundle_no_direct_url,
    verify_pbs_archive_accounting,
    verify_toc_against_notices,
    write_third_party_notices,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate THIRD_PARTY_NOTICES.txt and prune/verify against "
            "PyInstaller TOC/bundle."
        ),
    )
    parser.add_argument(
        "--release",
        action="store_true",
        help="Include release binary third-party dependencies.",
    )
    parser.add_argument(
        "--target",
        default=None,
        help="Target triple override (e.g. x86_64-unknown-linux-gnu or 'all').",
    )
    parser.add_argument(
        "--archive-path",
        default=None,
        help="Path to python-build-standalone archive for --verify-pbs-archive.",
    )
    parser.add_argument(
        "--no-verify-archive-sha256",
        dest="verify_archive_sha256",
        action="store_false",
        default=True,
        help="Skip archive SHA-256 verification during --verify-pbs-archive.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--verify-pbs-archive",
        action="store_true",
        help="Verify vendored _licenses/ and SOURCES.json against PBS archive.",
    )
    mode.add_argument(
        "--prune-toc",
        action="store_true",
        help="Prune notices to bundled PyInstaller TOC distributions.",
    )
    mode.add_argument(
        "--verify-toc",
        action="store_true",
        help="Verify PyInstaller TOC against notices.",
    )
    mode.add_argument(
        "--verify-bundle",
        action="store_true",
        help="Verify bundled binary contains no direct_url.json or home paths.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Mode-specific positional path arguments.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    parsed = parser.parse_args(argv)
    args = parsed.paths

    if parsed.verify_pbs_archive:
        if args:
            parser.error(
                "--verify-pbs-archive does not accept positional arguments"
            )
        try:
            verified = verify_pbs_archive_accounting(
                target=parsed.target,
                archive_path=parsed.archive_path,
                verify_archive_sha256=parsed.verify_archive_sha256,
            )
        except Exception as exc:
            print(f"PBS ARCHIVE VERIFICATION FAILED: {exc}", file=sys.stderr)
            return 1
        print(
            f"[pbs-archive-check] Verified vendored _licenses/ and SOURCES.json "
            f"against python-build-standalone archive for: {', '.join(verified)}"
        )
        return 0

    if parsed.prune_toc:
        if not 1 <= len(args) <= 2:
            print(
                "usage: gen_third_party_notices.py [--release] "
                "--prune-toc <build_dir> [notices_path]",
                file=sys.stderr,
            )
            return 2
        build_dir = args[0]
        notices_path = args[1] if len(args) > 1 else "THIRD_PARTY_NOTICES.txt"
        try:
            prune_kwargs: dict = {"release": parsed.release}
            if parsed.target is not None:
                prune_kwargs["target"] = parsed.target
            bundled = prune_notices_to_toc(
                build_dir, notices_path, **prune_kwargs
            )
        except Exception as exc:
            print(f"TOC PRUNE FAILED: {exc}", file=sys.stderr)
            return 1
        out_file = Path(notices_path)
        print(
            f"[toc-prune] Pruned {out_file} ({out_file.stat().st_size} bytes) "
            f"to {len(bundled)} bundled site-packages distributions: "
            f"{', '.join(bundled)}"
        )
        return 0

    if parsed.verify_toc:
        if not 1 <= len(args) <= 2:
            print(
                "usage: gen_third_party_notices.py --verify-toc <build_dir> [notices_path]",
                file=sys.stderr,
            )
            return 2
        build_dir = args[0]
        notices_path = args[1] if len(args) > 1 else "THIRD_PARTY_NOTICES.txt"
        try:
            bundled = verify_toc_against_notices(build_dir, notices_path)
        except Exception as exc:
            print(f"TOC VERIFICATION FAILED: {exc}", file=sys.stderr)
            return 1
        print(
            f"[toc-check] Verified {len(bundled)} bundled site-packages "
            f"distributions and excluded extensions against {notices_path}: "
            f"{', '.join(bundled)}"
        )
        return 0

    if parsed.verify_bundle:
        if len(args) != 1:
            print(
                "usage: gen_third_party_notices.py --verify-bundle <binary_path>",
                file=sys.stderr,
            )
            return 2
        binary_path = args[0]
        try:
            entries = verify_bundle_no_direct_url(binary_path)
        except Exception as exc:
            print(f"BUNDLE VERIFICATION FAILED: {exc}", file=sys.stderr)
            return 1
        print(
            f"[bundle-check] Verified {len(entries)} archive entries in "
            f"{binary_path}: no direct_url.json or _sysconfigdata home paths present"
        )
        return 0

    if len(args) > 1:
        print(
            "usage: gen_third_party_notices.py [--release] [output_path]",
            file=sys.stderr,
        )
        return 2

    out = args[0] if args else "THIRD_PARTY_NOTICES.txt"
    write_kwargs: dict = {"release": parsed.release}
    if parsed.target is not None:
        write_kwargs["target"] = parsed.target
    try:
        path = write_third_party_notices(out, **write_kwargs)
    except Exception as exc:
        print(f"NOTICES GENERATION FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
