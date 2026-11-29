#!/usr/bin/env python3
"""Pre-flight production readiness and secret-hygiene verifier."""
import os
import sys


def check_production_readiness():
    print("=== NKRYPTD PRODUCTION READINESS FINAL AUDIT ===")
    readiness_passed = True

    critical_files = [
        "headless_defense_monolith.py",
        "scrambler.py",
        "kryptic_9999_actuator.py",
        "kryptic_websocket_gateway.py",
        "docker-compose.yml",
        "docker-compose.security.yml",
        "Dockerfile.nkryptd",
        "nginx.conf",
        "Makefile",
        ".env",
    ]

    print("[*] Auditing Local Repository Asset Architecture...")
    for filename in critical_files:
        if os.path.exists(filename):
            print(f"    [+] Manifest Target: FOUND ({filename})")
        else:
            print(f"    [-] Missing Manifest Target: {filename}")
            if filename == ".env":
                print("        (Resolution: Run 'cp .env.example .env' and set strong hex secrets)")
            readiness_passed = False

    print("\n[*] Evaluating Sensitive Environment Configurations...")
    if os.path.exists(".env"):
        try:
            with open(".env", "r", encoding="utf-8") as f:
                env_content = f.read()
            placeholder_markers = (
                "DEFAULT_SECURE_TOKEN",
                "4f7a2b91c83d5e6f",
                "replace_with_32_byte_hex",
                "CHANGE_ME_STRONG",
            )
            if any(marker in env_content for marker in placeholder_markers):
                print("    [!] WARNING: Placeholder secret values detected inside .env.")
                readiness_passed = False
            else:
                print("    [+] Environment Parameters: SECURE (Custom configuration values detected)")
        except OSError as exc:
            print(f"    [-] Unable to inspect .env safely: {exc}")
            readiness_passed = False

    print("\n[*] Auditing Host Security Profile Blueprints...")
    policy_path = "/etc/apparmor.d/containers/docker-nkryptd-policy"
    if not os.path.exists(policy_path):
        policy_path = "docker-nkryptd-policy"

    if os.path.exists(policy_path):
        print(f"    [+] Security Profile Blueprint: FOUND ({policy_path})")
    else:
        print("    [-] Missing AppArmor policy blueprint.")
        readiness_passed = False

    print("\n" + "=" * 50)
    if readiness_passed:
        print("[+] STATUS: 100% PRODUCTION READY.")
        print("    Execute 'make' to fire up the hardened container mesh structure.")
        sys.exit(0)
    else:
        print("[!] STATUS: ARTIFACTS OR CONFIGURATIONS PENDING ATTENTION.")
        print("    Review the checklist alerts detailed above to secure the deployment.")
        sys.exit(1)


if __name__ == "__main__":
    check_production_readiness()
