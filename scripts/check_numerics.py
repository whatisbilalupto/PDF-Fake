"""Deterministic numeric screening checks for extracted PDF text.

IMPORTANT: Statistical signals (repeated numeric tuples, Benford's Law chi-square)
are screening heuristics only—they NEVER prove data fabrication by themselves.
Simulated, synthetic, or rounded datasets commonly trigger these checks.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List

import numpy as np
from scipy.stats import chisquare

NUMBER_RE = re.compile(r"\b\d+\.\d{2,}\b")


def check_repeated_numeric_sequences(
    decimals: List[str], window: int = 6, min_repeats: int = 2
) -> List[Dict[str, Any]]:
    if len(decimals) < window * 2:
        return []
    counts: Counter[tuple[str, ...]] = Counter()
    for i in range(len(decimals) - window + 1):
        seq = tuple(decimals[i : i + window])
        # Skip trivial constant/zero runs
        if len(set(seq)) <= 2:
            continue
        counts[seq] += 1

    duplicates = [
        {"sequence": list(seq), "occurrences": count}
        for seq, count in counts.items()
        if count >= min_repeats
    ]
    duplicates.sort(key=lambda item: item["occurrences"], reverse=True)
    return duplicates[:10]


def check_benford_first_digit(decimals: List[str], min_samples: int = 150) -> Dict[str, Any]:
    digits = []
    for raw in decimals:
        stripped = raw.lstrip("0.")
        if stripped and stripped[0].isdigit() and stripped[0] != "0":
            digits.append(int(stripped[0]))

    if len(digits) < min_samples:
        return {"status": "skipped", "sample_size": len(digits)}

    observed = np.array([digits.count(d) for d in range(1, 10)], dtype=float)
    expected_probs = np.array([math.log10(1 + 1 / d) for d in range(1, 10)])
    expected = expected_probs * observed.sum()
    chi_stat, p_val = chisquare(observed, f_exp=expected)

    return {
        "status": "checked",
        "sample_size": len(digits),
        "chi_square": round(float(chi_stat), 3),
        "p_value": round(float(p_val), 6),
        "observed_counts": [int(x) for x in observed.tolist()],
    }


def analyze_numerics(text: str) -> Dict[str, Any]:
    decimals = NUMBER_RE.findall(text)
    repeated = check_repeated_numeric_sequences(decimals)
    benford = check_benford_first_digit(decimals)

    flags: List[Dict[str, str]] = []
    if repeated:
        flags.append(
            {
                "code": "REPEATED_NUMERIC_SEQUENCE",
                "severity": "review",
                "detail": f"Found {len(repeated)} repeated 6+ decimal sequence(s); check whether values are summary repeats, boilerplate, or duplicated tables.",
            }
        )
    if benford.get("status") == "checked" and benford.get("p_value", 1.0) < 0.001:
        flags.append(
            {
                "code": "BENFORD_DEVIATION",
                "severity": "info",
                "detail": f"Leading-digit distribution deviated from Benford's Law (n={benford['sample_size']}, p={benford['p_value']}). Not valid alone—many bounded/experimental datasets violate Benford naturally.",
            }
        )

    return {
        "decimal_values_extracted": len(decimals),
        "repeated_sequences": repeated,
        "benford_first_digit": benford,
        "flags": flags,
    }
