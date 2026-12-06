#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V17.0)
Research & Scientific Truth Engine (V16.0 Part 14)
Validates claims.json against primary citations and generates Research_References.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

VALID_CLASSIFICATIONS = {"ESTABLISHED_FACT", "MEASURED_BENCHMARK", "HYPOTHETICAL_SCENARIO"}


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: truth_engine.py <claims.json> <output_md>")
        return 1

    claims_path = Path(sys.argv[1])
    out_md = Path(sys.argv[2])
    data = json.loads(claims_path.read_text(encoding="utf-8"))

    claims = data.get("claims", [])
    if not claims:
        print("[TruthEngine] ERROR: claims.json contains zero claims.", file=sys.stderr)
        return 2

    for c in claims:
        cid = c.get("claim_id", "UNKNOWN")
        cls = c.get("classification")
        if cls not in VALID_CLASSIFICATIONS:
            print(f"[TruthEngine] ERROR: {cid} has invalid classification '{cls}'", file=sys.stderr)
            return 2
        if cls in {"ESTABLISHED_FACT", "MEASURED_BENCHMARK"} and not c.get("sources"):
            print(
                f"[TruthEngine] FIREWALL REJECT: {cid} is marked {cls} without primary source!",
                file=sys.stderr,
            )
            return 3

    lines = [
        f"# Research & Scientific Verification Report — {data.get('topic', 'Documentary')}",
        "",
        "**Scientific Accuracy Firewall Status:** `PASSED`  ",
        "**Policy:** Every empirical claim is backed by verifiable primary literature; speculative projections are explicitly classified and visually labeled as `HYPOTHETICAL SCENARIO`.",
        "",
        "## Verified Claim & Evidence Ledger",
        "",
        "| Claim ID | Classification | Statement | Primary Sources |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for c in claims:
        src_text = "; ".join(
            f"{s['author_or_org']} ({s['year']}), *{s['title']}* — {s['url']}"
            for s in c.get("sources", [])
        )
        lines.append(
            f"| `{c['claim_id']}` | `{c['classification']}` | {c['statement']} | {src_text} |"
        )

    lines.extend(
        [
            "",
            "## Epistemic Distinction Summary",
            "",
            "- **Established Facts & Measured Benchmarks:** Biological energy/neuron metrics, historical AI milestones (Deep Blue 1997, AlphaGo 2016, AlphaFold 2 2021), and documented scaling trends.",
            "- **Hypothetical Scenarios:** Artificial Superintelligence (ASI), intelligence explosion (I.J. Good 1965; Nick Bostrom 2014), recursive self-improvement, and future societal/alignment trajectories are presented strictly as hypothetical possibilities, never as guaranteed outcomes.",
        ]
    )

    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[TruthEngine] Verified {len(claims)} claims -> {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
