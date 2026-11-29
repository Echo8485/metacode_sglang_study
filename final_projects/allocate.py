#!/usr/bin/env python3
"""학생을 선호도 없이 세 workload에 무작위 균등 배정합니다."""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter

TRACKS = ("prefix", "mixed", "batch")


def allocate_tracks(student_ids: list[str], seed: int) -> dict[str, str]:
    """Return one reproducible random track per student; group sizes differ by at most one."""
    if len(set(student_ids)) != len(student_ids):
        raise ValueError("학생 ID가 중복됩니다.")
    shuffled = list(student_ids)
    random.Random(seed).shuffle(shuffled)
    return {student: TRACKS[index % len(TRACKS)] for index, student in enumerate(shuffled)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("student_ids", nargs="+", help="중복 없는 GitHub ID 또는 수강생 ID")
    parser.add_argument("--seed", type=int, required=True, help="결과를 재현하기 위해 보관할 난수 seed")
    args = parser.parse_args()
    try:
        allocation = allocate_tracks(args.student_ids, args.seed)
    except ValueError as error:
        parser.error(str(error))
    counts = Counter(allocation.values())
    print(json.dumps({
        "seed": args.seed,
        "allocation": allocation,
        "counts": {track: counts[track] for track in TRACKS},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
