from __future__ import annotations

import argparse
import json
from pathlib import Path

from .executor import ScreenAgentExecutor
from .loop import AgentLoop
from .ollama import OllamaPlanner
from .policy import Policy


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Owner-controlled local browser action agent")
    result.add_argument("--policy", default="config/policy.toml", help="Path to owner policy TOML")
    subcommands = result.add_subparsers(dest="command", required=True)

    check = subcommands.add_parser("check", help="Validate configuration and dependencies")
    check.set_defaults(handler=check_command)

    run = subcommands.add_parser("run", help="Plan and optionally execute a bounded task")
    run.add_argument("task")
    target = run.add_mutually_exclusive_group(required=True)
    target.add_argument("--target-url")
    target.add_argument("--target-title")
    run.add_argument(
        "--execute",
        action="store_true",
        help="Execute owner-policy-approved actions; otherwise stop after proposing one action",
    )
    run.add_argument(
        "--approve-consequential",
        action="store_true",
        help="Authorize a policy-confirmed consequential action such as form submission.",
    )
    run.set_defaults(handler=run_command)
    return result


def check_command(args: argparse.Namespace) -> int:
    policy = Policy.load(args.policy)
    command = Path(policy.screen_agent.command)
    result = {
        "policy": "valid",
        "planner_model": policy.models.planner,
        "screen_agent": policy.screen_agent.command,
        "screen_agent_exists": command.exists() if command.is_absolute() else None,
        "default_mode": policy.runtime.default_mode,
    }
    print(json.dumps(result, indent=2))
    return 0 if result["screen_agent_exists"] is not False else 1


def run_command(args: argparse.Namespace) -> int:
    policy = Policy.load(args.policy)
    planner = OllamaPlanner(
        policy.models.ollama_url,
        policy.models.planner,
        policy.models.timeout_seconds,
    )
    executor = ScreenAgentExecutor(policy.screen_agent)
    loop = AgentLoop(policy, planner, executor)
    result = loop.run(
        args.task,
        args.target_url,
        args.target_title,
        execute=args.execute,
        approve_consequential=args.approve_consequential,
    )
    print(json.dumps(result.__dict__, indent=2))
    return 0 if result.status in {"complete", "dry-run"} else 2


def main() -> int:
    args = parser().parse_args()
    try:
        return args.handler(args)
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
