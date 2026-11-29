#!/usr/bin/env python3
import os
import sys
import re
import gc
import ast
import html
import hmac
import json
import time
import math
import sqlite3
import hashlib
import threading
import ctypes
import urllib.parse
from pathlib import Path
from collections import Counter
from secrets import token_bytes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    HAS_AESGCM = True
except ImportError:
    HAS_AESGCM = False

if sys.platform == "win32":
    libc = ctypes.cdll.msvcrt
else:
    libc = ctypes.CDLL(None)

EXPECTED_API_TOKEN = os.environ.get("NKRYPTD_API_TOKEN", "")

MALICIOUS_SIGNATURES = [
    re.compile(r'(?i)(union\s+select|select\s+.*\s+from|insert\s+into|drop\s+table|delete\s+from)'),
    re.compile(r'(?i)(<script|javascript:|onerror\s*=|onload\s*=)'),
    re.compile(r'(\.\./|\.\.\\)'),
    re.compile(r'(?i)(\|\||&&|\$\(|`|(?:eval|exec|compile|system|passthru|getattr|setattr|delattr|globals|locals|vars|open|subprocess|__import__|__builtins__|__subclasses__)\s*\(|__import__|__builtins__|__subclasses__)')
]

SAFE_AST_NODES = (
    ast.Module, ast.Expression, ast.Expr, ast.Constant, ast.Dict, ast.List, ast.Tuple, ast.Set,
    ast.Name, ast.Load, ast.UnaryOp, ast.UAdd, ast.USub
)


class PayloadRejected(ValueError):
    """Raised when strict validation rejects a malicious or malformed payload."""


class ProductionTelemetryCore:
    def __init__(self, export_path="/app/data/metrics.json"):
        self._lock = threading.Lock()
        self.export_path = export_path
        self.metrics = Counter({
            "clean_events_processed": 0,
            "allergy_signatures_neutralized": 0,
            "shaker_protocol_invocations": 0,
            "cpython_memset_clears": 0
        })
        self.start_time = time.time()

    def increment_metric(self, metric_key: str):
        with self._lock:
            if metric_key in self.metrics:
                self.metrics[metric_key] += 1

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "engine_status": "RESILIENT",
                "uptime_seconds": int(time.time() - self.start_time),
                "timestamp_epoch": time.time(),
                "counters": dict(self.metrics),
            }

    def prometheus_exposition(self) -> str:
        snap = self.snapshot()
        c = snap["counters"]
        lines = [
            "# HELP nkryptd_up Whether the nkryptd defense engine is healthy (1 = resilient).",
            "# TYPE nkryptd_up gauge",
            "nkryptd_up 1",
            "# HELP nkryptd_uptime_seconds Total uptime of the nkryptd engine in seconds.",
            "# TYPE nkryptd_uptime_seconds gauge",
            f"nkryptd_uptime_seconds {snap['uptime_seconds']}",
            "# HELP nkryptd_clean_events_total Total clean payloads validated and sealed in AES-256-GCM ledger.",
            "# TYPE nkryptd_clean_events_total counter",
            f"nkryptd_clean_events_total {c.get('clean_events_processed', 0)}",
            "# HELP nkryptd_threats_neutralized_total Total malicious payloads blocked by canonicalization, AST moat, or auth.",
            "# TYPE nkryptd_threats_neutralized_total counter",
            f"nkryptd_threats_neutralized_total {c.get('allergy_signatures_neutralized', 0)}",
            "# HELP nkryptd_shield_intercepts_total Total defensive shield and key-rotation protocol invocations.",
            "# TYPE nkryptd_shield_intercepts_total counter",
            f"nkryptd_shield_intercepts_total {c.get('shaker_protocol_invocations', 0)}",
            "# HELP nkryptd_heap_memset_clears_total Total CPython mutable buffer zeroing operations via libc.memset.",
            "# TYPE nkryptd_heap_memset_clears_total counter",
            f"nkryptd_heap_memset_clears_total {c.get('cpython_memset_clears', 0)}",
        ]
        return "\n".join(lines) + "\n"

    def export_metrics_json(self):
        with self._lock:
            payload = {
                "engine_status": "RESILIENT",
                "uptime_seconds": int(time.time() - self.start_time),
                "timestamp_epoch": time.time(),
                "counters": dict(self.metrics)
            }
        try:
            parent_dir = os.path.dirname(self.export_path)
            if parent_dir and not os.path.exists(parent_dir):
                return
            tmp_path = f"{self.export_path}.tmp"
            with open(tmp_path, "w") as f:
                json.dump(payload, f, indent=4)
            os.replace(tmp_path, self.export_path)
        except Exception:
            pass


class CPythonSecureWiper:
    @staticmethod
    def deep_zero_buffer(target: bytearray):
        if not isinstance(target, bytearray) or len(target) == 0:
            return
        buffer_address = (ctypes.c_char * len(target)).from_buffer(target)
        libc.memset(buffer_address, 0, len(target))
        global_telemetry.increment_metric("cpython_memset_clears")


class HeadlessEntropyPool:
    @staticmethod
    def harvest_jitter_entropy(bytes_needed: int = 32) -> bytes:
        entropy_accumulator = bytearray()
        while len(entropy_accumulator) < bytes_needed:
            t0 = time.perf_counter_ns()
            _ = sum(math.sin(x) for x in range(50))
            t1 = time.perf_counter_ns()
            jitter_delta = (t1 - t0) & 0xFF
            entropy_accumulator.append(jitter_delta ^ token_bytes(1)[0])
        return bytes(entropy_accumulator)


class PolymorphicMemoryScrambler:
    def __init__(self):
        self.scramble_salt = token_bytes(16)

    def dynamic_xor_mask(self, raw_bytes: bytearray) -> bytearray:
        mask = token_bytes(len(raw_bytes))
        return bytearray(b ^ m for b, m in zip(raw_bytes, mask))

    def shuffle_text_matrix(self, clean_data) -> tuple:
        if isinstance(clean_data, str):
            clean_bytes = bytearray(clean_data.encode('utf-8'))
        else:
            clean_bytes = bytearray(clean_data)
        scrambled = self.dynamic_xor_mask(clean_bytes)
        matrix_hash = hashlib.sha256(scrambled + self.scramble_salt + token_bytes(8)).hexdigest()
        return bytes(scrambled), matrix_hash


def normalize_for_screening(raw_text: str) -> str:
    normalized = raw_text
    for _ in range(3):
        decoded = html.unescape(urllib.parse.unquote(normalized))
        if decoded == normalized:
            break
        normalized = decoded
    return normalized


class HardenedASTPayloadMoat:
    def __init__(self, strict: bool = False):
        self.max_tree_depth = 30
        self.max_input_length = 8192
        self.strict = strict

    def _check_depth_and_nodes(self, node, current_depth=0) -> bool:
        if current_depth > self.max_tree_depth or not isinstance(node, SAFE_AST_NODES):
            return False
        for child in ast.iter_child_nodes(node):
            if not self._check_depth_and_nodes(child, current_depth + 1):
                return False
        return True

    def secure_parse_payload(self, text_input: str, strict: bool | None = None) -> str:
        enforce = self.strict if strict is None else strict
        if not isinstance(text_input, str) or len(text_input) > self.max_input_length:
            if enforce:
                raise PayloadRejected("Invalid payload type or length")
            return "[PAYLOAD_LENGTH_ABORT]"

        normalized = normalize_for_screening(text_input)
        for signature in MALICIOUS_SIGNATURES:
            if signature.search(normalized):
                if enforce:
                    raise PayloadRejected("Malicious signature neutralized")
                return "[CRITICAL_AST_INJECTION_NEUTRALIZED]"

        try:
            parsed_tree = ast.parse(text_input, mode="eval")
            if not self._check_depth_and_nodes(parsed_tree):
                if enforce:
                    raise PayloadRejected("Unsafe AST node detected")
                return "[CRITICAL_AST_INJECTION_NEUTRALIZED]"
        except SyntaxError:
            pass
        except (ValueError, RecursionError, MemoryError):
            if enforce:
                raise PayloadRejected("AST complexity limit exceeded")
            return "[CRITICAL_AST_INJECTION_NEUTRALIZED]"

        cleaned = text_input
        for token in ["DROP TABLE", "INSERT INTO", "SELECT ", "DELETE FROM", "UNION SELECT"]:
            if re.search(re.escape(token), cleaned, flags=re.IGNORECASE):
                if enforce:
                    raise PayloadRejected("SQL keyword blocked")
                cleaned = re.sub(re.escape(token), "[PROTECTED_BLOCK]", cleaned, flags=re.IGNORECASE)
        return cleaned


class AESEncryptedNarrativeLedger:
    def __init__(self, db_target, key_path: str | Path | None = None, master_key: bytes | None = None):
        if not HAS_AESGCM:
            raise RuntimeError("cryptography library required for AES-256-GCM encryption")
        self.scrambler = PolymorphicMemoryScrambler()
        self._owns_conn = False
        if isinstance(db_target, sqlite3.Connection):
            self.conn = db_target
        else:
            self.conn = sqlite3.connect(str(db_target), check_same_thread=False)
            self._owns_conn = True

        if key_path is not None:
            kp = Path(key_path)
            if kp.exists():
                self.rotated_key = kp.read_bytes()
            else:
                self.rotated_key = token_bytes(32)
                kp.write_bytes(self.rotated_key)
                os.chmod(kp, 0o600)
        elif master_key is not None:
            self.rotated_key = master_key
        else:
            self.rotated_key = HeadlessEntropyPool.harvest_jitter_entropy(32)

        self._init_secure_schema()

    def _init_secure_schema(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS secured_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, encrypted_blob BLOB, nonce BLOB
            )
        """)
        self.conn.commit()

    def polymorphically_commit(self, timestamp: str, raw_text: str) -> int:
        moat = HardenedASTPayloadMoat(strict=False)
        sanitized_str = moat.secure_parse_payload(raw_text)
        clean_buffer = bytearray(sanitized_str.encode('utf-8'))
        try:
            aesgcm = AESGCM(self.rotated_key)
            nonce = token_bytes(12)
            encrypted_payload = aesgcm.encrypt(nonce, bytes(clean_buffer), timestamp.encode('utf-8'))
        finally:
            CPythonSecureWiper.deep_zero_buffer(clean_buffer)

        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO secured_ledger (timestamp, encrypted_blob, nonce) VALUES (?, ?, ?)",
            (timestamp, encrypted_payload, nonce)
        )
        self.conn.commit()
        return cursor.lastrowid

    def read_entry(self, entry_id: int) -> str:
        cursor = self.conn.cursor()
        cursor.execute("SELECT timestamp, encrypted_blob, nonce FROM secured_ledger WHERE id = ?", (entry_id,))
        row = cursor.fetchone()
        if not row:
            raise KeyError(f"Entry {entry_id} not found")
        timestamp, encrypted_blob, nonce = row
        plaintext = AESGCM(self.rotated_key).decrypt(nonce, encrypted_blob, timestamp.encode('utf-8'))
        return plaintext.decode('utf-8')


class AutonomousShieldSentinel:
    """Self-healing integrity & ingestion sentinel coordinating AST moat and AES-GCM ledger."""
    def __init__(self, manifest: dict | None = None, db_conn=None, data_dir: str | Path | None = None):
        self.manifest = manifest or {}
        self.moat = HardenedASTPayloadMoat(strict=True)
        if db_conn is not None:
            self.ledger = AESEncryptedNarrativeLedger(db_conn)
        else:
            base = Path(data_dir or os.environ.get("NKRYPTD_DATA_DIR", "."))
            base.mkdir(parents=True, exist_ok=True)
            self.ledger = AESEncryptedNarrativeLedger(base / "sentience_core_ledger.db", base / "ledger.key")

    def verify_integrity(self, active_source: str) -> bool:
        expected = self.manifest.get("core_blueprint")
        if not expected:
            return True
        actual = hashlib.sha256(active_source.encode('utf-8')).hexdigest()
        return hmac.compare_digest(actual, expected)

    def rotate_keys(self):
        self.ledger.rotated_key = HeadlessEntropyPool.harvest_jitter_entropy(32)
        global_telemetry.increment_metric("shaker_protocol_invocations")

    def inspect_and_commit(self, message: str, active_source: str | None = None) -> tuple[int, str]:
        if active_source is not None and not self.verify_integrity(active_source):
            self.rotate_keys()
        sanitized = self.moat.secure_parse_payload(message, strict=True)
        entry_id = self.ledger.polymorphically_commit(str(time.time()), sanitized)
        global_telemetry.increment_metric("clean_events_processed")
        return entry_id, sanitized

    def process_defensive_cycle(self, payload: dict, active_source: str | None = None) -> int:
        msg = payload.get("message", "")
        entry_id, _ = self.inspect_and_commit(msg, active_source=active_source)
        return entry_id


class CoreHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def make_handler(sentinel: AutonomousShieldSentinel):
    class HardenedHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _reject(self, status_code: int, reason: str):
            global_telemetry.increment_metric("shaker_protocol_invocations")
            global_telemetry.export_metrics_json()
            gc.collect()
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(json.dumps({"error": reason}).encode('utf-8'))
            self.close_connection = True

        def do_GET(self):
            if self.path == "/healthz":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
                return
            if self.path == "/v1/metrics":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(json.dumps(global_telemetry.snapshot()).encode("utf-8"))
                return
            if self.path == "/metrics":
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(global_telemetry.prometheus_exposition().encode("utf-8"))
                return
            if self.path in ("/", "/dashboard"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'")
                self.end_headers()
                self.wfile.write(DASHBOARD_HTML.encode("utf-8"))
                return
            self.send_error(404, "Not Found")

        def do_POST(self):
            if self.path != "/v1/events":
                self.send_error(404, "Not Found")
                return
            try:
                content_length = int(self.headers.get('Content-Length', 0))
            except ValueError:
                self._reject(400, "invalid_content_length")
                return
            if content_length <= 0 or content_length > 524288:
                self._reject(413, "payload_limit_exceeded")
                return

            raw_buffer = bytearray(self.rfile.read(content_length))
            try:
                decoded_str = raw_buffer.decode('utf-8')
                payload = json.loads(decoded_str)
                if not isinstance(payload, dict):
                    self._reject(400, "invalid_json_object")
                    return

                auth_header = self.headers.get("Authorization", "")
                bearer = auth_header[7:] if auth_header.startswith("Bearer ") else ""
                provided_token = str(payload.get("token", bearer))
                if EXPECTED_API_TOKEN and not hmac.compare_digest(provided_token, EXPECTED_API_TOKEN):
                    global_telemetry.increment_metric("allergy_signatures_neutralized")
                    self._reject(401, "unauthorized")
                    return

                event_msg = payload.get("message", "")
                if not isinstance(event_msg, str):
                    self._reject(400, "invalid_message_type")
                    return

                _, sanitized = sentinel.inspect_and_commit(event_msg)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                resp = json.dumps({"status": "event_processed", "sanitized_message": sanitized})
                self.wfile.write(resp.encode('utf-8'))
            except PayloadRejected as exc:
                global_telemetry.increment_metric("allergy_signatures_neutralized")
                self._reject(403, str(exc))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._reject(400, "malformed_json")
            except Exception:
                self._reject(500, "internal_error")
            finally:
                CPythonSecureWiper.deep_zero_buffer(raw_buffer)

    return HardenedHandler



DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>nkryptd | Zero-Trust Cyber-Resilience Telemetry</title>
<style>
  :root { --bg:#0b0f17; --card:#131a26; --border:#1f2a3d; --text:#e6edf3; --muted:#8b949e; --green:#2ea043; --red:#f85149; --cyan:#58a6ff; }
  * { box-sizing:border-box; font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; }
  body { margin:0; padding:24px; background:var(--bg); color:var(--text); }
  .wrap { max-width:960px; margin:0 auto; }
  .hdr { display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:16px; margin-bottom:24px; }
  .badge { background:rgba(46,160,67,.15); color:#3fb950; border:1px solid rgba(46,160,67,.4); padding:4px 12px; border-radius:999px; font-size:13px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:16px; margin-bottom:24px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:18px; }
  .lbl { color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.06em; }
  .val { font-size:28px; font-weight:700; margin-top:8px; color:var(--cyan); }
  .val.danger { color:var(--red); }
  .val.ok { color:#3fb950; }
  .probe { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:18px; }
  .row { display:flex; gap:10px; flex-wrap:wrap; margin-top:12px; }
  input { flex:1; min-width:220px; background:#0b0f17; color:var(--text); border:1px solid var(--border); border-radius:6px; padding:10px; }
  button { background:#1f6feb; color:#fff; border:0; border-radius:6px; padding:10px 16px; cursor:pointer; font-weight:600; }
  button.atk { background:#da3633; }
  pre { background:#0b0f17; border:1px solid var(--border); border-radius:6px; padding:12px; overflow:auto; font-size:12px; margin-top:12px; }
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div><h2 style="margin:0">nkryptd // Zero-Trust Defense Console</h2><div style="color:var(--muted);font-size:13px;margin-top:4px">ThreadingHTTPServer &bull; AST Structural Moat &bull; AES-256-GCM + libc.memset</div></div>
    <span class="badge" id="status">RESILIENT</span>
  </div>
  <div class="grid">
    <div class="card"><div class="lbl">Clean Events Sealed</div><div class="val ok" id="clean">0</div></div>
    <div class="card"><div class="lbl">Threats Neutralized</div><div class="val danger" id="blocked">0</div></div>
    <div class="card"><div class="lbl">Shield Intercepts</div><div class="val" id="shaker">0</div></div>
    <div class="card"><div class="lbl">Heap Wipes (memset)</div><div class="val" id="wipes">0</div></div>
  </div>
  <div class="probe">
    <div class="lbl">Live Moat Probe Simulator (/v1/events)</div>
    <div class="row">
      <input id="msg" value="telemetry heartbeat nominal" placeholder="Enter test payload...">
      <button onclick="sendProbe(document.getElementById('msg').value)">Send Clean</button>
      <button class="atk" onclick="sendProbe(&quot;__import__('os').system('id'); DROP TABLE secured_ledger;&quot;)">Fire RCE + SQLi</button>
    </div>
    <pre id="out">Ready. Polling /v1/metrics every 1.5s...</pre>
  </div>
</div>
<script>
async function refresh() {
  try {
    const r = await fetch('/v1/metrics');
    const d = await r.json();
    document.getElementById('status').textContent = d.engine_status + ' (' + d.uptime_seconds + 's)';
    document.getElementById('clean').textContent = d.counters.clean_events_processed;
    document.getElementById('blocked').textContent = d.counters.allergy_signatures_neutralized;
    document.getElementById('shaker').textContent = d.counters.shaker_protocol_invocations;
    document.getElementById('wipes').textContent = d.counters.cpython_memset_clears;
  } catch (e) {}
}
async function sendProbe(message) {
  const r = await fetch('/v1/events', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({message})
  });
  const text = await r.text();
  document.getElementById('out').textContent = 'HTTP ' + r.status + ' -> ' + text;
  refresh();
}
setInterval(refresh, 1500);
refresh();
</script>
</body>
</html>
"""

HeadlessDefenseMonolith = None


def run_metrics_exporter_loop():
    while True:
        global_telemetry.export_metrics_json()
        time.sleep(2)


global_telemetry = ProductionTelemetryCore()
default_sentinel = AutonomousShieldSentinel()
HeadlessDefenseMonolith = make_handler(default_sentinel)


def run_hardened_monolith(port=8080):
    exporter_worker = threading.Thread(target=run_metrics_exporter_loop, daemon=True)
    exporter_worker.start()
    bind_host = os.environ.get("BIND_HOST", "127.0.0.1")
    server = CoreHTTPServer((bind_host, port), HeadlessDefenseMonolith)
    print(f"[+] Hardened CPython Telemetry Monolith online on {bind_host}:{port}...")
    server.serve_forever()


if __name__ == "__main__":
    run_hardened_monolith()
