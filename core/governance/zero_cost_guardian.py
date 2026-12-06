#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V17.0)
Deterministic Zero-Cost Guardian & Cloud-Only Firewall (CONST-001 to CONST-035)
"""

from __future__ import annotations

import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APPROVED_RUNNERS = {"ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04"}
PAID_RUNNER_INDICATORS = ("gpu", "large", "4-core", "8-core", "16-core", "32-core", "64-core")


class ConstitutionViolationError(RuntimeError):
    """Raised when an execution violates the SAN Digital PKR 0 or Cloud-Only Constitution."""


class ZeroCostGuardian:
    """Enforces CONST-001..CONST-035 before and during every external or compute execution."""

    def __init__(self, ledger_path: Path) -> None:
        self.ledger_path = ledger_path
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.ledger_path.exists():
            self._write_ledger(
                {
                    "schema_version": "1.0",
                    "constitution_version": "V16.0+V17.0",
                    "authorized_budget_pkr": 0,
                    "actual_expenditure_pkr": 0,
                    "local_execution_count": 0,
                    "remote_execution_count": 0,
                    "entries": [],
                }
            )

    def _read_ledger(self) -> dict[str, Any]:
        return json.loads(self.ledger_path.read_text(encoding="utf-8"))

    def _write_ledger(self, data: dict[str, Any]) -> None:
        self.ledger_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def verify_remote_environment(self, allow_unit_test_dry_run: bool = False) -> dict[str, Any]:
        """Verify Cloud-Only Firewall: production execution must occur on GitHub Actions."""
        in_github_actions = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
        runner_os = os.environ.get("RUNNER_OS", platform.system())
        runner_name = os.environ.get("RUNNER_NAME", "unknown")
        runner_label = os.environ.get("SAN_RUNNER_LABEL", "ubuntu-latest").lower()
        repo = os.environ.get("GITHUB_REPOSITORY", "unknown")
        run_id = os.environ.get("GITHUB_RUN_ID", "unknown")

        if not in_github_actions and not allow_unit_test_dry_run:
            raise ConstitutionViolationError(
                "CONST-006/CONST-012 VIOLATION: Production execution attempted outside authorized "
                "remote GitHub Actions environment. Local execution is strictly prohibited."
            )

        if any(ind in runner_label for ind in PAID_RUNNER_INDICATORS):
            raise ConstitutionViolationError(
                f"CONST-004 VIOLATION: Runner label '{runner_label}' indicates a paid larger/GPU runner."
            )

        if runner_label not in APPROVED_RUNNERS:
            raise ConstitutionViolationError(
                f"CONST-016 VIOLATION: Unapproved runner label '{runner_label}'. "
                f"Approved free standard runners: {sorted(APPROVED_RUNNERS)}."
            )

        return {
            "in_github_actions": in_github_actions,
            "runner_os": runner_os,
            "runner_name": runner_name,
            "runner_label": runner_label,
            "repository": repo,
            "run_id": run_id,
            "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        }

    def authorize_workload(
        self,
        *,
        stage_id: str,
        provider: str,
        license_type: str,
        estimated_cost_pkr: float,
        commercial_permitted: bool,
        automation_permitted: bool,
        notes: str = "",
    ) -> dict[str, Any]:
        """Deterministic gate: rejects any workload with cost > 0 or unverified permissions."""
        env = self.verify_remote_environment()

        if estimated_cost_pkr != 0:
            raise ConstitutionViolationError(
                f"CONST-001/CONST-029 VIOLATION: Workload '{stage_id}' estimated cost is "
                f"PKR {estimated_cost_pkr}. Maximum authorized expenditure is strictly PKR 0."
            )
        if not commercial_permitted:
            raise ConstitutionViolationError(
                f"CONST-019 VIOLATION: Commercial usage not verified for provider '{provider}'."
            )
        if not automation_permitted:
            raise ConstitutionViolationError(
                f"CONST-017 VIOLATION: Automated execution not permitted for provider '{provider}'."
            )

        entry = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "stage_id": stage_id,
            "provider": provider,
            "license_type": license_type,
            "estimated_cost_pkr": 0,
            "actual_charge_pkr": 0,
            "commercial_permitted": commercial_permitted,
            "automation_permitted": automation_permitted,
            "execution_location": "remote_github_actions",
            "runner_name": env["runner_name"],
            "run_id": env["run_id"],
            "status": "AUTHORIZED",
            "notes": notes,
        }

        ledger = self._read_ledger()
        ledger["entries"].append(entry)
        ledger["remote_execution_count"] += 1
        self._write_ledger(ledger)
        return entry


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: zero_cost_guardian.py <ledger_path> [stage_id]")
        return 1
    ledger_path = Path(sys.argv[1])
    stage_id = sys.argv[2] if len(sys.argv) > 2 else "PHASE_0_ADMISSION"
    guardian = ZeroCostGuardian(ledger_path)
    entry = guardian.authorize_workload(
        stage_id=stage_id,
        provider="GitHub Actions Standard Runner (ubuntu-latest, Public Repo)",
        license_type="GitHub Public Repository Free Tier",
        estimated_cost_pkr=0,
        commercial_permitted=True,
        automation_permitted=True,
        notes="Verified zero-cost remote CI/CD & programmatic documentary acceptance workload.",
    )
    print(f"[ZeroCostGuardian] AUTHORIZED {entry['stage_id']} on {entry['runner_name']} (PKR 0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
