"""Backfill checksums for existing product-04 comparison evidence.

This changes provenance only. Paired observations, metrics and KPI outcomes are
left untouched.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from s5validation.downloads import digest, save_json  # noqa: E402


def backfill(workdir: Path) -> int:
    root = workdir / "results" / "S5-02-04"
    updated = 0
    for outcome_path in sorted(root.rglob("outcome.json")):
        matched_path = outcome_path.with_name("matched_all_conditions.json")
        if not matched_path.is_file():
            continue
        outcome = json.loads(outcome_path.read_text(encoding="utf-8"))
        provenance = outcome.setdefault("provenance", {})
        hashes = provenance.setdefault("artifact_sha256", {})
        # The operative uncertainty calculation consumes this matched-pair
        # artifact; avoid re-reading the larger auxiliary artifacts.
        artifacts = [matched_path]
        changed = False
        for artifact in artifacts:
            if not artifact.is_file():
                continue
            key = str(artifact.resolve())
            actual = digest(artifact)
            previous = hashes.get(key)
            if previous is not None and previous != actual:
                raise ValueError(f"Existing evidence checksum differs: {artifact}")
            if previous is None:
                hashes[key] = actual
                changed = True
        if changed:
            provenance["artifact_hash_migration"] = {
                "method": "sha256-current-file-backfill-v1",
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "metrics_changed": False,
            }
            save_json(outcome_path, outcome)
            updated += 1
    return updated


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    args = parser.parse_args(argv)
    print(f"Backfilled product-04 artifact checksums in {backfill(args.workdir)} outcomes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
