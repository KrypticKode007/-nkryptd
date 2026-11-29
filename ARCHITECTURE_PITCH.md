# nkryptd — Technical Architecture & Executive One-Pager

**Zero-Trust Cyber-Resilience, Canonicalization, & Cryptographic Telemetry Engine**  
**Repository:** `://github.com` | **Release:** `v2.1.0` | **Maintainer:** Krypticsoundz LLC

---

## 1. The Problem: Why Traditional Input Filters Fail
Modern ingestion APIs and telemetry pipelines face three persistent failure modes:
1. **Parser & Encoding Differentials:** Attackers wrap SQLi, XSS, and RCE payloads in nested URL (`%25xx`) or HTML-entity (`&#x3C;`) encodings that slip past single-pass regex filters.
2. **Post-Ingestion Memory Exposure:** Even when payloads are encrypted on disk, plaintext secrets and sensitive telemetry linger in process heap memory.
3. **Silent Runtime Drift:** Unauthorized modifications to application files on disk often go undetected until an incident occurs.

---

## 2. How `nkryptd` Solves It (5-Layer Defense-in-Depth)

| Layer | Mechanism | Threat Neutralized |
| :--- | :--- | :--- |
| **1. Edge & Timing-Safe Auth** | Nginx TLS 1.3 proxy + `hmac.compare_digest` bearer/token validation (`NKRYPTD_API_TOKEN` / `NKRYPTD_GATEWAY_TOKEN`) | Unauthenticated ingestion, Slowloris, and timing side-channel token guessing |
| **2. Multi-Pass Canonicalization** | Iterative URL and HTML-entity unescaping up to fixed-point convergence before screening | Double/triple-encoded SQLi, XSS, and path-traversal evasion |
| **3. Strict AST Structural Moat** | `ast.parse(..., mode="eval")` restricted to a safe literal node allowlist (`depth <= 30`) + callable/signature screening | Python code injection (`eval`, `exec`, `__import__`), command subshells, and malformed syntax bypasses |
| **4. Sealed Ledger & Heap Zeroing** | `AES-256-GCM` authenticated encryption (`0o600` key files) + `ctypes` / `libc.memset` buffer overwrite | Unauthorized database reads and plaintext scraping from mutable RAM buffers |
| **5. Self-Healing Guard & Isolation** | Continuous SHA-256 manifest verification (`AutonomousShieldSentinel`) + rootless `uid=999` read-only Docker + AppArmor | Disk-level tampering and container privilege escalation |

---

## 3. Verified Engineering & Security Metrics (`v2.1.0`)

- **708 / 708 Automated Checks Passing (`100.00%` Baseline Pass Rate):** Executed concurrently via `make verify-parallel`.
- **Property-Based Fuzzing (`Hypothesis`):** 700 randomized, case-shifted, prefix/suffix-mutated, and multi-encoded attack vectors tested continuously in CI.
- **Zero High-Severity Static Findings:** Verified on every commit via **GitHub CodeQL** (`0` alerts) and **Bandit SAST** (`1,295` LOC scanned, `0` High findings, `0` `#nosec` suppressions).

---

## 4. Deployment & Commercial Positioning

- **Current Architecture Role:** High-assurance single-node edge ingestion daemon, security microservice, or air-gapped telemetry vault.
- **Enterprise Core Monolith (`$250,000` ARR target):** Private-enclave deployment with AES-256-GCM storage, constant-time HTTP/WSS auth, and AppArmor confinement.
- **Defense Secure Enclave Matrix (`$750,000` ARR target):** Air-gapped multi-node deployment with runtime SHA-256 tamper rotation and customer-managed key custody.
