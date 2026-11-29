import os
import hmac
import json
import asyncio
import hashlib
import base64
import logging
import websockets
from headless_defense_monolith import AutonomousShieldSentinel, HardenedASTPayloadMoat, PayloadRejected

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] [STEALTH_WS_GATEWAY] %(message)s')


class IncognitoWebSocketGateway:
    """Branch incognito-gateway: Authenticated async WebSocket gateway with constant-time token checks."""
    def __init__(self, host: str = "127.0.0.1", port: int = 19999, sentinel: AutonomousShieldSentinel | None = None):
        self.host = os.environ.get("BIND_HOST", host)
        self.port = port
        self.sentinel = sentinel or AutonomousShieldSentinel()
        self.moat = HardenedASTPayloadMoat(strict=True)
        self.expected_token = os.environ.get("NKRYPTD_GATEWAY_TOKEN", "")

    def calculate_stealth_handshake(self, key: str) -> str:
        guid = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        return base64.b64encode(
            hashlib.sha1((key + guid).encode('utf-8'), usedforsecurity=False).digest()
        ).decode('utf-8')

    def verify_token(self, provided_token: str) -> bool:
        if not self.expected_token:
            return True
        return hmac.compare_digest(str(provided_token), self.expected_token)

    async def handle_secure_connection(self, websocket):
        async for raw_message in websocket:
            try:
                if isinstance(raw_message, bytes):
                    raw_message = raw_message.decode('utf-8')
                payload = json.loads(raw_message)
                if not isinstance(payload, dict):
                    await websocket.send(json.dumps({"error": "invalid_payload"}))
                    continue

                if not self.verify_token(payload.get("token", "")):
                    await websocket.send(json.dumps({"error": "unauthorized"}))
                    continue

                msg = payload.get("message", "")
                if not isinstance(msg, str):
                    await websocket.send(json.dumps({"error": "invalid_message_type"}))
                    continue

                entry_id, sanitized = self.sentinel.inspect_and_commit(msg)
                await websocket.send(json.dumps({
                    "status": "secured",
                    "entry_id": entry_id,
                    "sanitized_message": sanitized,
                    "branch_matrix": "INCOGNITO_GATEWAY"
                }))
            except PayloadRejected as exc:
                await websocket.send(json.dumps({"error": "rejected", "reason": str(exc)}))
            except (UnicodeDecodeError, json.JSONDecodeError):
                await websocket.send(json.dumps({"error": "malformed_json"}))

    async def serve_forever(self):
        async with websockets.serve(self.handle_secure_connection, self.host, self.port, max_size=65536):
            logging.info(f"Incognito network gateway listening stealthily on {self.host}:{self.port}...")
            await asyncio.Future()


if __name__ == "__main__":
    gateway = IncognitoWebSocketGateway()
    asyncio.run(gateway.serve_forever())
