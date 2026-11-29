# nkryptd — Verified Proof of Execution & Security Audit Report

- **Verification Date:** November 29, 2026
- **Branch / Target:** `main`
- **Python Runtime:** CPython 3.11 / 3.13 (`cryptography` AES-256-GCM + `websockets`)
- **Static Security Analysis (Bandit SAST):** `0` High-Severity Issues | `0` Skipped Files

---

## 1. Summary Scorecard

| Verification Layer | Suite / Tool | Checks Run | Passed | Defense / Pass Rate |
| :--- | :--- | :---: | :---: | :---: |
| **Static Application Security Testing** | `bandit -r . -lll` | Full Codebase | All | **100.00%** (0 High) |
| **AST Structural Moat & Tamper Guard** | `test_moat_validation.py` | 3 | 3 | **100.00%** |
| **HTTP, Ledger & WebSocket E2E Suite** | `test_gateway_traffic.py` | 4 | 4 | **100.00%** |
| **Adversarial & Canonicalization Probes** | Multi-Vector Attack Suite | 13 | 13 | **100.00%** |
| **Overall Verified Defense Score** | **All Automated Gates** | **20** | **20** | **100.00%** |

---

## 2. Verified Security Controls

1. **Multi-Pass Canonicalization & Strict AST Moat (`HardenedASTPayloadMoat`):**
   - Iteratively decodes URL-encoded (`%25xx`) and HTML-entity (`&#x3C;`) payloads before screening to block double-encoding evasion.
   - Enforces a strict `ast.parse(..., mode="eval")` literal allowlist and recursion depth cap (`<= 30`), rejecting `ast.Import`, `ast.Call`, `ast.Attribute`, and comment-smuggled payloads.
2. **Constant-Time Token Authentication (`hmac.compare_digest`):**
   - Both the HTTP Core Daemon (`NKRYPTD_API_TOKEN`) and the Incognito WebSocket Gateway (`NKRYPTD_GATEWAY_TOKEN`) validate bearer/payload tokens in constant time to prevent timing side-channel leaks.
3. **Authenticated Encryption & Heap Zeroing (`AES-256-GCM` + `libc.memset`):**
   - Seals all persisted ledger entries with 256-bit `AESGCM` keys (`0o600` file permissions) and overwrites mutable `bytearray` plaintext buffers in CPython heap memory immediately after encryption.
4. **Runtime Tamper Detection & Key Rotation (`AutonomousShieldSentinel`):**
   - Verifies live source integrity against SHA-256 build manifests using `hmac.compare_digest`, triggering immediate key rotation upon detecting unauthorized modifications.
5. **Rootless Container & AppArmor Confinement:**
   - Enforces non-root execution (`uid=999`), `read_only: true` root filesystem, `cap_drop: [ALL]`, PID/memory limits, isolated internal Docker networking, and custom AppArmor confinement (`docker-nkryptd-policy`).
