import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))
from pending import default_branch  # noqa: E402


def pending_log() -> Path:
    """Where hooks/pending.py appends: the git dir every worktree shares."""
    common = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
        check=True,
    )
    return Path(common.stdout.strip()) / "review-pending.jsonl"


def main() -> int:
    record_path = Path(sys.argv[1])
    record = json.loads(record_path.read_text())
    log = pending_log()
    lines = log.read_text().splitlines() if log.is_file() else []
    events = [json.loads(line) for line in lines if line.strip()]
    # A fire on the default branch has no record of its own: the next record written takes it.
    branches = (record["branch"], default_branch("."))
    folded = [event for event in events if event["branch"] in branches]
    # Added to what the record holds, so a second run never wipes the first.
    fires = Counter(
        {
            (fire["hook"], fire["check"], fire["action"]): fire["times"]
            for fire in record.get("hooks", [])
        }
    )
    fires.update(
        (event["hook"], event["check"], event["action"])
        for event in folded
        if event["kind"] == "hook"
    )
    # Written even when empty: no fires is a measurement, a missing key is not.
    record["hooks"] = [
        {"hook": hook, "check": check, "action": action, "times": times}
        for (hook, check, action), times in sorted(fires.items())
    ]
    record["learn"] = record.get("learn", []) + [
        {key: event[key] for key in ("trigger", "change", "home")}
        for event in folded
        if event["kind"] == "learn"
    ]
    record_path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    kept = [json.dumps(event) for event in events if event["branch"] not in branches]
    if log.is_file():
        log.write_text("".join(line + "\n" for line in kept))
    print(f"{record_path}: {fires.total()} hook fires, {len(record['learn'])} learned")
    return 0


if __name__ == "__main__":
    sys.exit(main())
