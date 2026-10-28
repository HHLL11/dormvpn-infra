"""Manually refresh the protected AWS card using only official read-only APIs.

This intentionally makes no Cost Explorer request and is never run per minute.
"""
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "private" / "dashboard-aws-cache.json"
EXPECTED_ACCOUNT = os.environ.get("DORMVPN_AWS_ACCOUNT_ID", "")


def aws(*args):
    cmd = ["aws", *args, "--profile", "dormvpn", "--region", "us-east-1", "--output", "json"]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError("Official AWS CLI read-only request failed: " + " ".join(args[:2]))
    return json.loads(result.stdout)


def main():
    if not EXPECTED_ACCOUNT:
        raise SystemExit("Set DORMVPN_AWS_ACCOUNT_ID before refreshing Credits")
    identity = aws("sts", "get-caller-identity")
    if identity.get("Account") != EXPECTED_ACCOUNT:
        raise SystemExit("AWS account mismatch; cache unchanged")
    plan = aws("freetier", "get-account-plan-state")
    activities = aws("freetier", "list-account-activities")["activities"]
    credits = aws("billing", "get-credits", "--account-id", EXPECTED_ACCOUNT,
                  "--start-date", "2026-10-01", "--end-date", "2027-11-01")["credits"]
    budget = aws("budgets", "describe-budget", "--account-id", EXPECTED_ACCOUNT,
                 "--budget-name", "DormVPN-GrossUsage-Monthly")["Budget"]
    rewards = {a["title"]: a["status"] for a in activities}
    enabled = [c for c in credits if c.get("creditStatus") == "ENABLED"]
    issued = sum(float(c["initialAmount"]["currencyAmount"]) for c in enabled)
    remaining = sum(float(c["remainingAmount"]["currencyAmount"]) for c in enabled)
    estimated_remaining = sum(float(c["estimatedAmount"]["currencyAmount"]) for c in enabled)
    verified_at = datetime.now(timezone.utc).isoformat()
    prior = {}
    try:
        prior = json.loads(DEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if isinstance(prior, dict) and isinstance(prior.get("issued_usd"), (int, float)):
        if issued < prior["issued_usd"]:
            raise RuntimeError("AWS issued credits regressed; cache left unchanged")
    plan_remaining = plan.get("accountPlanRemainingCredits") or {}
    cache = {
        "status": "official-api-snapshot", "source_at": verified_at,
        "source": "AWS CLI temporary login: STS, FreeTier, Billing Credits, Budgets",
        "auth_state": "authorized-at-snapshot",
        "plan": plan.get("accountPlanType"),
        "issued_usd": issued, "remaining_usd": remaining,
        "plan_remaining_usd": float(plan_remaining["amount"]) if plan_remaining.get("amount") is not None else None,
        "estimated_remaining_usd": estimated_remaining,
        "estimated_credit_use_usd": max(0.0, issued - estimated_remaining),
        "credits_applied_usd": None,
        "expires_at": min(c["endDate"] for c in enabled),
        "ec2_reward": rewards.get("Launch an instance using EC2", "unverified"),
        "bedrock_reward": rewards.get("Use a foundation model in the Amazon Bedrock playground", "unverified"),
        "gross_actual_usd": float(budget["CalculatedSpend"]["ActualSpend"]["Amount"]),
        "budget_source_at": verified_at,
        "gross_excludes_credits": not budget["CostTypes"]["IncludeCredit"],
        "tax_usd": prior.get("tax_usd"),
        "billed_dto_gb": prior.get("billed_dto_gb"),
        "cash_due_usd": prior.get("cash_due_usd"),
        "bills_source_at": prior.get("bills_source_at"),
        "payments_source_at": prior.get("payments_source_at"),
        "estimated_bill_net_usd": prior.get("estimated_bill_net_usd"),
        "billed_dto_source_at": prior.get("billed_dto_source_at"),
        "unbilled_note": "AWS 当月账单仍待结算，后续用量与税费可能延迟入账",
        "budget_delivery": "联系人状态曾为 active，实际邮件送达未验证",
    }
    temp = DEST.with_suffix(".json.tmp")
    temp.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(DEST)
    print("AWS protected cache refreshed from official read-only APIs; separately dated Bills/Payments evidence preserved.")


if __name__ == "__main__":
    main()
