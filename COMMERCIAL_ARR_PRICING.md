# KRYPTICSOUNDZ LLC — nkryptd Commercial Specification

The following figures and service levels are commercial targets and contractual terms, not technical performance guarantees. Security capabilities must be independently validated in the target deployment.

## Enterprise Core Monolith
- **ARR:** **$250,000 per isolated node**
- **Intended Market:** Enterprise and private-enclave deployments.
- **Verified Technical Baseline:**
  - **Authenticated Ingestion:** Constant-time token validation (`hmac.compare_digest`) across HTTP (`NKRYPTD_API_TOKEN`) and WebSocket (`NKRYPTD_GATEWAY_TOKEN`) endpoints behind a TLS 1.3 Nginx edge proxy.
  - **Input Canonicalization & AST Structural Moat:** Multi-pass URL/HTML canonicalization, `8 KB` payload ceiling, regex pre-screening, and strict `ast.parse(..., mode="eval")` node allowlisting (`depth <= 30`).
  - **Authenticated Storage & Memory Hygiene:** AES-256-GCM encrypted SQLite ledger (`0o600` key custody) with `ctypes` / `libc.memset` zeroing of mutable plaintext buffers.
  - **Container Hardening:** Unprivileged `uid=999` execution, `read_only: true` root filesystem, `cap_drop: [ALL]`, PID/memory quotas, and custom AppArmor confinement (`docker-nkryptd-policy`).
- **Verification Gate:** Verified at **100.00% pass rate** across Bandit SAST (`0` high-severity findings) and automated unit/E2E test suites (`VERIFIED_PROOF_OF_EXECUTION.md`).
- **Platform Note:** TPM key sealing is not enabled by default; it requires platform-specific provisioning and validation.

## Defense Secure Enclave Matrix
- **ARR:** **$750,000 per node/system block**
- **Intended Market:** Isolated, sovereign, and air-gapped deployments.
- **Verified Technical Baseline:**
  - Includes the full audited Enterprise Core Monolith baseline plus multi-threaded SHA-256 manifest verification (`KrypticHighSpeedActuator` & `AutonomousShieldSentinel`) with automatic key rotation upon source-hash variance.
  - Deployed with customer-managed network isolation, external key custody, encrypted backup pipelines, and custom operational controls.
- **Platform Note:** Hardware-backed key custody and dedicated TPM channels are deployment integrations, not implied by device passthrough alone.

## Operational & Contractual Notes
- Capacity, availability, support response times, and SLA commitments require a signed contract and measured acceptance criteria.
- The application does not claim protection from a compromised host administrator, memory inspection by a privileged host, or a malicious hypervisor.
