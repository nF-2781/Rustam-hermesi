"""Compare a model candidate against a frozen, sanitized MARS pilot suite."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from pilot import ROOT, identifier

SUITE = Path(__file__).with_name("evals") / "cmo-demand-v1.json"
STORE = ROOT / "runtime/aios-pilot/improvement"
MODELS = {"baseline": ("gpt-6.2-sol", "medium"), "candidate": ("gpt-6-luna", "low")}
PROVIDER = "openai-codex"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prompt_for(suite):
    cases = {case["id"]: case["input"] for case in suite["cases"]}
    return f"{suite['instructions']}\n\nCases:\n{json.dumps(cases, sort_keys=True)}"


def safe_json(response):
    stripped = response.strip()
    if stripped.startswith("```json\n") and stripped.endswith("```"):
        stripped = stripped[8:-3].strip()
    try:
        return json.loads(stripped)
    except ValueError:
        return None


def grade(suite, response):
    expected = {case["id"]: case["expected"] for case in suite["cases"]}
    if not isinstance(response, dict) or set(response) != set(expected):
        return {key: False for key in expected}
    return {key: json.dumps(response[key], sort_keys=True) == json.dumps(value, sort_keys=True)
            for key, value in expected.items()}


def compare(baseline, candidate):
    if (baseline["suite_sha256"], baseline["prompt_sha256"]) != (
            candidate["suite_sha256"], candidate["prompt_sha256"]):
        raise ValueError("Runs must use the same frozen suite and prompt")
    original, proposed = baseline["checks"], candidate["checks"]
    if not original or set(original) != set(proposed):
        raise ValueError("Runs must cover identical cases")
    failures = [case for case in original if not proposed[case]]
    regressions = [case for case in original if original[case] and not proposed[case]]
    verified = baseline["measurement_valid"] and candidate["measurement_valid"]
    if not verified:
        verdict = "blocked-measurement"
    elif failures:
        verdict = "reject-quality"
    elif candidate["tokens"] >= baseline["tokens"]:
        verdict = "reject-no-token-saving"
    else:
        verdict = "ready-for-human-review"
    return {"verdict": verdict, "failed_cases": failures, "regressions": regressions,
            "baseline_tokens": baseline["tokens"], "candidate_tokens": candidate["tokens"]}


def measure(home, prompt, suite, suite_hash, model, reasoning):
    usage = home / "usage.json"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("HERMES_", "MARS_"))}
    env.update(HERMES_HOME=str(home), PYTHONPATH=str(ROOT / "hermes-agent"),
               PYTHONIOENCODING="utf-8")
    try:
        result = subprocess.run([
            sys.executable, "-m", "hermes_cli.main", "--ignore-rules",
            "--provider", PROVIDER, "-m", model, "--reasoning", reasoning,
            "--toolsets", "todo", "--usage-file", str(usage), "-z", prompt,
        ], cwd=home, env=env, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        result = None
    raw = json.loads(usage.read_text(encoding="utf-8")) if usage.is_file() else {}
    tokens = raw.get("total_tokens")
    metered = type(tokens) is int and tokens > 0
    valid = bool(result and result.returncode == 0 and raw.get("completed") is True and metered
                 and raw.get("model") == model and raw.get("provider") == PROVIDER)
    return {
        "model": model, "reasoning": reasoning, "suite_sha256": suite_hash,
        "prompt_sha256": digest(prompt.encode()), "measurement_valid": valid,
        "tokens": tokens if metered else None,
        "api_calls": raw.get("api_calls"), "reasoning_tokens": raw.get("reasoning_tokens"),
        "checks": grade(suite, safe_json(result.stdout) if valid else None),
    }


def write_json(path, content):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(content, handle, indent=2)


def run(experiment):
    snapshot = SUITE.read_bytes()
    suite = json.loads(snapshot)
    prompt = prompt_for(suite)
    run_path = STORE / experiment
    run_path.mkdir(parents=True, exist_ok=False)
    (run_path / "suite.json").write_bytes(snapshot)
    auth = json.loads((ROOT / "auth.json").read_text(encoding="utf-8"))
    auth_subset = {"version": auth.get("version", 1)}
    for group in ("providers", "credential_pool"):
        if PROVIDER in auth.get(group, {}):
            auth_subset[group] = {PROVIDER: auth[group][PROVIDER]}
    measurements = {}
    for label, (model, reasoning) in MODELS.items():
        with tempfile.TemporaryDirectory(prefix="mars-eval-hermes-") as temp:
            home = Path(temp)
            write_json(home / "auth.json", auth_subset)
            # JSON is valid YAML; this home has no production MCP servers or hooks.
            write_json(home / "config.yaml", {"plugins":{"enabled":[]}, "mcp_servers": {},
                                              "agent": {"max_turns": 3}})
            measurements[label] = measure(home, prompt, suite, digest(snapshot), model, reasoning)
        write_json(run_path / f"{label}.json", measurements[label])
        print(f"{label} recorded", flush=True)
    report = compare(measurements["baseline"], measurements["candidate"])
    write_json(run_path / "report.json", report)
    print(json.dumps(report, indent=2))


def propose(experiment):
    directory = STORE / experiment
    stored = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    baseline = json.loads((directory / "baseline.json").read_text(encoding="utf-8"))
    candidate = json.loads((directory / "candidate.json").read_text(encoding="utf-8"))
    suite_hash = digest((directory / "suite.json").read_bytes())
    if baseline["suite_sha256"] != suite_hash or stored != compare(baseline, candidate):
        raise ValueError("Evidence no longer matches the frozen comparison")
    if stored["verdict"] != "ready-for-human-review":
        raise ValueError(f"No improvement proposal: {stored['verdict']}")
    path = directory / "Proposal.md"
    if not path.exists():
        with path.open("x", encoding="utf-8") as handle:
            handle.write(
                "# MARS CMO Model Proposal\n\n## Review\n\nPending human review.\n\n"
                f"## Evidence\n\nExperiment: {experiment}. Baseline: {stored['baseline_tokens']} tokens. "
                f"Candidate: {stored['candidate_tokens']} tokens. All fixture cases passed.\n\n"
                "## Scope\n\nCandidate for the bounded CMO demand task only. "
                "Retain the baseline setting as the rollback option.\n"
            )
    print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "propose"))
    parser.add_argument("experiment", type=identifier)
    args = parser.parse_args()
    (run if args.action == "run" else propose)(args.experiment)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Evaluation unavailable ({type(error).__name__})") from None
