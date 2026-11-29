#!/usr/bin/env python3
"""Property-based fuzzing suite using Hypothesis for nkryptd defense layers."""
from __future__ import annotations

import html
import sqlite3
import unittest
import urllib.parse
from hypothesis import given, settings, strategies as st

from headless_defense_monolith import (
    AESEncryptedNarrativeLedger,
    HardenedASTPayloadMoat,
    PayloadRejected,
    PolymorphicMemoryScrambler,
)

DANGEROUS_SEEDS = [
    "__import__('os').system('id')",
    "eval('1+1')",
    "exec('import sys')",
    "<script>alert(1)</script>",
    "<img src=x onerror=alert(1)>",
    "javascript:alert(1)",
    "../../etc/passwd",
    "..\\..\\windows\\win.ini",
    "1 UNION SELECT password FROM users",
    "DROP TABLE secured_ledger",
    "INSERT INTO secured_ledger VALUES (1)",
    "DELETE FROM secured_ledger",
    "$(whoami)",
    "cmd1 && cmd2",
    "cmd1 || cmd2",
]


@st.composite
def mutated_exploit_strategy(draw):
    seed = draw(st.sampled_from(DANGEROUS_SEEDS))
    prefix = draw(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20))
    suffix = draw(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=20))

    cased = "".join(
        ch.upper() if draw(st.booleans()) else ch.lower()
        for ch in seed
    )
    payload = f"{prefix}{cased}{suffix}"

    rounds = draw(st.integers(min_value=0, max_value=2))
    for _ in range(rounds):
        if draw(st.booleans()):
            payload = urllib.parse.quote(payload)
        else:
            payload = html.escape(payload)
    return payload


class TestHypothesisDefenseProperties(unittest.TestCase):
    def setUp(self):
        self.strict_moat = HardenedASTPayloadMoat(strict=True)
        self.lenient_moat = HardenedASTPayloadMoat(strict=False)

    @settings(max_examples=250, deadline=None)
    @given(st.text(min_size=0, max_size=12000))
    def test_arbitrary_text_never_crashes_moat(self, arbitrary_text: str):
        """Property 1: No arbitrary Unicode or oversized string can cause an unhandled crash."""
        try:
            res = self.strict_moat.secure_parse_payload(arbitrary_text)
            self.assertIsInstance(res, str)
            self.assertLessEqual(len(res), self.strict_moat.max_input_length)
        except PayloadRejected:
            pass

    @settings(max_examples=250, deadline=None)
    @given(mutated_exploit_strategy())
    def test_mutated_and_encoded_exploits_always_rejected(self, mutated_payload: str):
        """Property 2: Mutated, case-shifted, and multi-encoded exploits are always blocked."""
        with self.assertRaises(PayloadRejected):
            self.strict_moat.secure_parse_payload(mutated_payload)

        neutralized = self.lenient_moat.secure_parse_payload(mutated_payload)
        self.assertIn(
            neutralized,
            {"[CRITICAL_AST_INJECTION_NEUTRALIZED]", "[PAYLOAD_LENGTH_ABORT]"},
        )

    @settings(max_examples=100, deadline=None)
    @given(
        st.text(
            alphabet=st.characters(
                whitelist_categories=("L", "N", "Zs"),
                min_codepoint=32,
                max_codepoint=126,
            ),
            min_size=1,
            max_size=256,
        )
    )
    def test_aes_ledger_round_trip_and_ciphertext_opacity(self, clean_text: str):
        """Property 3: Clean strings decrypt identically and never appear in raw SQLite blobs."""
        conn = sqlite3.connect(":memory:")
        try:
            ledger = AESEncryptedNarrativeLedger(conn)
            entry_id = ledger.polymorphically_commit("2026-11-29T00:00:00Z", clean_text)
            recovered = ledger.read_entry(entry_id)
            self.assertEqual(recovered, clean_text)

            row = conn.execute(
                "SELECT encrypted_blob FROM secured_ledger WHERE id = ?", (entry_id,)
            ).fetchone()
            self.assertIsNotNone(row)
            if len(clean_text.encode("utf-8")) >= 8:
                self.assertNotIn(clean_text.encode("utf-8"), row)
        finally:
            conn.close()

    @settings(max_examples=100, deadline=None)
    @given(st.binary(min_size=16, max_size=256))
    def test_scrambler_produces_distinct_outputs_per_cycle(self, raw_bytes: bytes):
        """Property 4: Memory scrambler never emits identical ciphertext/signatures across cycles."""
        scrambler = PolymorphicMemoryScrambler()
        blob1, sig1 = scrambler.shuffle_text_matrix(raw_bytes)
        blob2, sig2 = scrambler.shuffle_text_matrix(raw_bytes)
        self.assertNotEqual(blob1, blob2)
        self.assertNotEqual(sig1, sig2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
