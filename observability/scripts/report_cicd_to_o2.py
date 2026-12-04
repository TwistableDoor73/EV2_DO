#!/usr/bin/env python3
"""Send CI/CD test and deployment telemetry events to OpenObserve via HTTP/JSON API (RF-03)."""

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone


def build_auth_header(user: str, password: str, basic_token: str) -> str:
    if basic_token:
        return f"Basic {basic_token}"
    raw = f"{user}:{password}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def send_event(url: str, org: str, stream: str, auth_header: str, record: dict) -> dict:
    endpoint = f"{url.rstrip('/')}/api/{org}/{stream}/_json"
    body = json.dumps([record]).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": auth_header,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp_text = resp.read().decode("utf-8")
        return {"status": resp.status, "body": resp_text, "endpoint": endpoint}


def main() -> int:
    parser = argparse.ArgumentParser(description="Report CI/CD pipeline execution to OpenObserve")
    parser.add_argument("--event-type", required=True, choices=["test_run", "deployment"])
    parser.add_argument("--status", required=True, choices=["success", "failed"])
    parser.add_argument("--commit", default=os.getenv("GITHUB_SHA", "local-dev"))
    parser.add_argument("--branch", default=os.getenv("GITHUB_REF_NAME", "local"))
    parser.add_argument("--actor", default=os.getenv("GITHUB_ACTOR", "local-user"))
    parser.add_argument("--repository", default=os.getenv("GITHUB_REPOSITORY", "taskflow/ev2-do"))
    parser.add_argument("--run-id", default=os.getenv("GITHUB_RUN_ID", "0"))
    parser.add_argument("--run-url", default="")
    parser.add_argument("--pytest-status", default="skipped")
    parser.add_argument("--jest-status", default="skipped")
    parser.add_argument("--playwright-status", default="skipped")
    parser.add_argument("--ec2-host", default="")
    parser.add_argument("--ssh-deploy-allowed", default="false")
    parser.add_argument("--message", default="")
    parser.add_argument("--stream", default="cicd_events")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if OpenObserve ingestion fails")
    args = parser.parse_args()

    o2_url = os.getenv("OPENOBSERVE_URL", "http://localhost:5080")
    o2_org = os.getenv("ZO_ORG", "default")
    o2_user = os.getenv("ZO_ROOT_USER_EMAIL", "")
    o2_pass = os.getenv("ZO_ROOT_USER_PASS", "")
    o2_basic = os.getenv("O2_BASIC_AUTH", "")

    if not o2_basic and not (o2_user and o2_pass):
        print("Error: Provide O2_BASIC_AUTH or ZO_ROOT_USER_EMAIL + ZO_ROOT_USER_PASS.", file=sys.stderr)
        return 1 if args.strict else 0

    auth_header = build_auth_header(o2_user, o2_pass, o2_basic)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": args.event_type,
        "status": args.status,
        "commit_sha": args.commit,
        "commit_short": args.commit[:7],
        "branch": args.branch,
        "actor": args.actor,
        "repository": args.repository,
        "workflow_run_id": args.run_id,
        "workflow_url": args.run_url,
        "pytest_status": args.pytest_status,
        "jest_status": args.jest_status,
        "playwright_status": args.playwright_status,
        "ec2_host": args.ec2_host,
        "ssh_deploy_allowed": args.ssh_deploy_allowed.lower() == "true",
        "message": args.message,
    }

    try:
        result = send_event(o2_url, o2_org, args.stream, auth_header, record)
        print(f"OpenObserve CI/CD event recorded ({result['status']}) -> {result['endpoint']}: {result['body']}")
        return 0
    except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
        print(f"Failed to send CI/CD event to OpenObserve: {exc}", file=sys.stderr)
        return 1 if args.strict else 0


if __name__ == "__main__":
    sys.exit(main())
