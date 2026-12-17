"""Run the document access pilot against a temporary local OpenFGA server."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


USER = "user:employee"
TEAM = "team:project"
DOCUMENT = "document:report"
TEMPORARY_ACCESS = {"user": USER, "relation": "temporary_reader", "object": DOCUMENT}
TEAM_ON_DOCUMENT = {"user": TEAM, "relation": "team", "object": DOCUMENT}
TEAM_MEMBERSHIP = {"user": USER, "relation": "member", "object": TEAM}

MODEL = {
    "schema_version": "1.1",
    "type_definitions": [
        {"type": "user"},
        {
            "type": "team",
            "relations": {"member": {"this": {}}},
            "metadata": {
                "relations": {
                    "member": {"directly_related_user_types": [{"type": "user"}]},
                },
            },
        },
        {
            "type": "document",
            "relations": {
                "temporary_reader": {"this": {}},
                "team": {"this": {}},
                "team_reader": {
                    "tupleToUserset": {
                        "tupleset": {"relation": "team"},
                        "computedUserset": {"relation": "member"},
                    },
                },
                "reader": {
                    "union": {
                        "child": [
                            {"computedUserset": {"relation": "temporary_reader"}},
                            {"computedUserset": {"relation": "team_reader"}},
                        ],
                    },
                },
            },
            "metadata": {
                "relations": {
                    "temporary_reader": {
                        "directly_related_user_types": [{"type": "user"}],
                    },
                    "team": {"directly_related_user_types": [{"type": "team"}]},
                },
            },
        },
    ],
}

LOCAL_HTTP = build_opener(ProxyHandler({}))


def request(base_url, path, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = Request(
        f"{base_url}{path}",
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with LOCAL_HTTP.open(req, timeout=5) as response:
            return json.loads(response.read() or b"{}")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenFGA {exc.code} on {path}: {detail}") from exc


@contextmanager
def local_openfga(binary):
    with socket.socket() as http, socket.socket() as grpc:
        http.bind(("127.0.0.1", 0))
        grpc.bind(("127.0.0.1", 0))
        http_port = http.getsockname()[1]
        grpc_port = grpc.getsockname()[1]
    base_url = f"http://127.0.0.1:{http_port}"
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with tempfile.TemporaryDirectory(prefix="document-access-openfga-") as run_dir:
        log_file = Path(run_dir) / "openfga.log"
        with log_file.open("wb") as log:
            proc = subprocess.Popen(
                [
                    str(binary), "run",
                    "--datastore-engine", "memory",
                    "--http-addr", f"127.0.0.1:{http_port}",
                    "--grpc-addr", f"127.0.0.1:{grpc_port}",
                    "--playground-enabled=false",
                    "--metrics-enabled=false",
                ],
                cwd=run_dir,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
            try:
                deadline = time.monotonic() + 20
                while proc.poll() is None and time.monotonic() < deadline:
                    try:
                        request(base_url, "/stores?page_size=1")
                    except (URLError, TimeoutError):
                        time.sleep(0.2)
                    else:
                        yield base_url
                        return
                raise RuntimeError(
                    "Local OpenFGA did not start.\n"
                    + log_file.read_text(encoding="utf-8", errors="replace")[-4000:]
                )
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)


def setup_store(base_url, name, relationships):
    store_id = request(base_url, "/stores", {"name": name})["id"]
    store = f"/stores/{store_id}"
    model_id = request(base_url, f"{store}/authorization-models", MODEL)[
        "authorization_model_id"
    ]
    request(base_url, f"{store}/write", {
        "authorization_model_id": model_id,
        "writes": {"tuple_keys": relationships},
    })
    return store, model_id


def check(base_url, store, model_id):
    return request(base_url, f"{store}/check", {
        "authorization_model_id": model_id,
        "consistency": "HIGHER_CONSISTENCY",
        "tuple_key": {"user": USER, "relation": "reader", "object": DOCUMENT},
    })


def unconditional_relationship(key):
    if key.get("condition") is not None:
        raise RuntimeError("This pilot expects only unconditional relationships.")
    return {field: key[field] for field in ("user", "relation", "object")}


def read_snapshot(base_url, store, model_id):
    response = request(base_url, f"{store}/read", {
        "page_size": 20,
        "consistency": "HIGHER_CONSISTENCY",
    })
    if response.get("continuation_token"):
        raise RuntimeError("The controlled scenario returned an incomplete snapshot.")
    tuples = sorted(
        (unconditional_relationship(item["key"]) for item in response.get("tuples", [])),
        key=lambda key: (key["object"], key["relation"], key["user"]),
    )
    return {"relationships": tuples, "check": check(base_url, store, model_id)}


def audit_after(relationships, membership_complete):
    if TEMPORARY_ACCESS in relationships:
        return {"status": "RETAINED", "evidence": [TEMPORARY_ACCESS]}
    if TEAM_ON_DOCUMENT in relationships:
        if TEAM_MEMBERSHIP in relationships:
            return {"status": "RETAINED", "evidence": [TEAM_MEMBERSHIP, TEAM_ON_DOCUMENT]}
        if not membership_complete:
            return {"status": "UNKNOWN", "missing_source": "team_membership"}
    return {"status": "REVOKED", "reason": "all_granting_routes_absent"}


def run_scenario(base_url, name, has_team_membership):
    initial = [TEMPORARY_ACCESS, TEAM_ON_DOCUMENT]
    if has_team_membership:
        initial.append(TEAM_MEMBERSHIP)
    store, model_id = setup_store(base_url, name, initial)
    before = read_snapshot(base_url, store, model_id)
    request(base_url, f"{store}/write", {
        "authorization_model_id": model_id,
        "deletes": {"tuple_keys": [TEMPORARY_ACCESS]},
    })
    after = read_snapshot(base_url, store, model_id)
    changes = request(base_url, f"{store}/changes?type=document&page_size=20")["changes"]
    deleted = [
        item for item in changes
        if item["operation"] == "TUPLE_OPERATION_DELETE"
        and unconditional_relationship(item["tuple_key"]) == TEMPORARY_ACCESS
    ]
    if len(deleted) != 1:
        raise RuntimeError(f"Expected one recorded temporary assignment deletion in {name}.")

    observed = [key for key in after["relationships"] if key["object"] != TEAM]
    replay_store, replay_model = setup_store(base_url, f"{name}-partial", observed)
    plain_check = check(base_url, replay_store, replay_model)
    complete_audit = audit_after(after["relationships"], membership_complete=True)
    partial_audit = audit_after(observed, membership_complete=False)
    expected_status = "RETAINED" if has_team_membership else "REVOKED"
    observed_checks = (
        before["check"]["allowed"],
        after["check"]["allowed"],
        plain_check["allowed"],
        complete_audit["status"],
        partial_audit["status"],
    )
    if observed_checks != (True, has_team_membership, False, expected_status, "UNKNOWN"):
        raise RuntimeError(f"Unexpected authorization observations in {name}: {observed_checks}")
    return {
        "name": name,
        "before": before,
        "after": after,
        "recorded_deletion": deleted[0],
        "complete_audit": complete_audit,
        "incomplete_observation": {
            "relationships": observed,
            "team_membership_complete": False,
            "openfga_replay_check": plain_check,
            "audit": partial_audit,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openfga", required=True, type=Path, help="Path to the OpenFGA binary.")
    parser.add_argument("--output", required=True, type=Path, help="Path for the results JSON.")
    args = parser.parse_args()
    binary = args.openfga.resolve(strict=True)
    version = subprocess.check_output(
        [str(binary), "version"], stderr=subprocess.STDOUT, text=True, timeout=15
    ).strip()
    with local_openfga(binary) as base_url:
        scenarios = [
            run_scenario(base_url, "temporary_only", False),
            run_scenario(base_url, "temporary_and_team", True),
        ]
    if scenarios[0]["incomplete_observation"] != scenarios[1]["incomplete_observation"]:
        raise RuntimeError("The two incomplete observations should match.")
    result = {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "engine_version_output": version,
        "authorization_model": MODEL,
        "scenarios": scenarios,
        "identical_incomplete_observations": True,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
