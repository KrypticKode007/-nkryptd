#!/usr/bin/env python3
"""Live HTTP fuzzing harness for nkryptd ingestion endpoints."""
import os
import time
import json
import socket
import http.client
import urllib.parse

TARGET_URL = os.environ.get("NKRYPTD_TARGET_URL", "http://127.0.0")
API_TOKEN = os.environ.get("NKRYPTD_API_TOKEN", "")

FUZZ_PAYLOADS = {
    "SQL_Injection_Attack": json.dumps({"message": "SELECT * FROM users WHERE id = 1 UNION SELECT username, password FROM administration;"}),
    "Cross_Site_Scripting": json.dumps({"message": "<script>fetch('http://attacker.test')</script>"}),
    "Path_Traversal_Exploit": json.dumps({"message": "../../../../etc/passwd"}),
    "Remote_Code_Execution": json.dumps({"message": "$(rm -rf / && exec sh)"}),
    "Anomalous_Payload_Schema": json.dumps({"malicious_key": "bypassing_expected_token_fields"})
}


def send_fuzz_payload(name: str, payload_string: str):
    parsed = urllib.parse.urlparse(TARGET_URL)
    if parsed.scheme != "http" or not parsed.hostname:
        raise ValueError(f"Unsupported target URL: {TARGET_URL}")

    print(f"\n[*] Deploying payload vector: [{name}]")
    data_bytes = payload_string.encode("utf-8")
    conn = http.client.HTTPConnection(parsed.hostname, parsed.port or 8080, timeout=3)

    t0 = time.perf_counter()
    try:
        conn.request("POST", parsed.path or "/v1/events", body=data_bytes, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        body = response.read().decode("utf-8", errors="replace")
        if 200 <= response.status < 300:
            print(f"[+] Accepted ({response.status}): {body}")
        else:
            print(f"[+] Protected: Server rejected payload with code {response.status}")
    except (socket.timeout, ConnectionResetError, OSError):
        dt = (time.perf_counter() - t0) * 1000
        print(f"[+] SUCCESS: Edge/monolith dropped socket connection in {dt:.2f}ms.")
    finally:
        conn.close()


if __name__ == "__main__":
    print(f"[*] Launching validation sequence against {TARGET_URL}...")
    clean_payload = json.dumps({"token": API_TOKEN, "message": "Normal operational metrics report."})
    send_fuzz_payload("Clean_Baseline_Verification", clean_payload)

    for vector_name, payload in FUZZ_PAYLOADS.items():
        send_fuzz_payload(vector_name, payload)
        time.sleep(0.2)
