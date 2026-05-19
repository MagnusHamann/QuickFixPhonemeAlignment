"""Setup check helper for local Montreal Forced Aligner presets."""

from __future__ import annotations

import argparse
import sys

from align.mfa_dependencies import mfa_status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check local Montreal Forced Aligner presets.")
    parser.add_argument("--yes", action="store_true", help="Accepted for setup-script compatibility.")
    parser.add_argument("--strict", action="store_true", help="Return non-zero when MFA is not ready.")
    args = parser.parse_args(argv)

    status = mfa_status()
    if status.ready:
        print(f"MFA ready: {status.mfa_path}")
        print(f"MFA acoustic model: {status.acoustic_model_path}")
        return 0

    print("MFA preset not fully available yet.")
    print("Place the MFA executable under .tools/mfa or install it on PATH.")
    print("Place an MFA acoustic model under models/mfa.")
    print("The app will continue with its local draft aligner until MFA is available.")
    return 1 if args.strict else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

