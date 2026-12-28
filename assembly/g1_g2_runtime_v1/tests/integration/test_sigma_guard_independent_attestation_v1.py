import contextlib
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sigma.contracts import AgentVote, DomainAggregate
from sigma.guard import GuardX108


class GuardIndependentAttestationV1(unittest.TestCase):

    def test_c132_gate_requires_authenticated_independence_fields(self):
        accepted, reason = GuardX108._c132_independence_gate({
            "verified": True,
            "cryptographic_signature_valid": True,
            "independent_attestation": False,
            "independence_claims_authenticated": False,
            "rollback_resistance_proven": False,
        })
        self.assertFalse(accepted)
        self.assertEqual(reason, "C132_INDEPENDENCE_CLAIMS_NOT_AUTHENTICATED")

        accepted, reason = GuardX108._c132_independence_gate({
            "verified": True,
            "cryptographic_signature_valid": True,
            "independent_attestation": True,
            "independence_claims_authenticated": True,
            "rollback_resistance_proven": False,
        })
        self.assertFalse(accepted)
        self.assertEqual(reason, "C132_ANTI_ROLLBACK_NOT_PROVEN")

        # A bare truthy callback result is not a C132 proof envelope.
        accepted, reason = GuardX108._c132_independence_gate(True)
        self.assertFalse(accepted)
        self.assertEqual(reason, "INDEPENDENT_ATTESTATION_INVALID")

        accepted, reason = GuardX108._c132_independence_gate({
            "verified": True,
            "cryptographic_signature_valid": True,
            "independent_attestation": True,
            "independence_claims_authenticated": True,
            "rollback_resistance_proven": True,
        })
        self.assertTrue(accepted)
        self.assertIsNone(reason)

    def _evaluate(self, rule_id, measure_valid, provenance):
        vote = AgentVote(
            agent_id="p1_c137_probe",
            domain="gps_defense_aviation",
            proposed_verdict="AUTHORIZE",
            confidence=1.0,
            rule_id=rule_id,
            rule_version="1.0",
            measure_valid=measure_valid,
            measure_provenance=provenance,
            measure_age_s=0.0,
            observed_value=0.0,
        )

        aggregate = DomainAggregate(
            domain="gps_defense_aviation",
            agent_votes=[vote],
            market_verdict="AUTHORIZE",
            confidence=1.0,
        )

        with contextlib.redirect_stdout(io.StringIO()):
            return GuardX108().decide(aggregate)

    def _assert_hold_without_ticket(self, decision):
        gate = decision.x108_gate
        value = getattr(gate, "value", gate)

        self.assertEqual(value, "HOLD")
        self.assertFalse(decision.ticket_required)
        self.assertIsNone(decision.ticket_id)
        self.assertEqual(decision.market_verdict, "HOLD")

    def test_ruleless_unqualified(self):
        decision = self._evaluate("", False, None)

        self._assert_hold_without_ticket(decision)
        self.assertEqual(
            decision.reason_code,
            "RULELESS_VOTE_CANNOT_AUTHORIZE",
        )

    def test_ruleless_claimed_valid(self):
        decision = self._evaluate(
            "",
            True,
            "caller:unattested",
        )

        self._assert_hold_without_ticket(decision)
        self.assertEqual(
            decision.reason_code,
            "RULELESS_VOTE_CANNOT_AUTHORIZE",
        )

    def test_registered_rule_self_attestation(self):
        decision = self._evaluate(
            "INV_GPS_DRIFT_MAX",
            True,
            "caller:unattested",
        )

        self._assert_hold_without_ticket(decision)
        self.assertEqual(
            decision.reason_code,
            "INDEPENDENT_MEASURE_ATTESTATION_REQUIRED",
        )

    def test_tooling_build_measurement_omission_cannot_bypass_c132(self):
        vote = AgentVote(
            agent_id="candidate_rule_probe",
            domain="tooling_build",
            proposed_verdict="AUTHORIZE",
            confidence=1.0,
            rule_id="INV_GPS_DRIFT_MAX",
            rule_version="1.0",
            measure_valid=True,
            measure_provenance="test-fixture-only",
            measure_age_s=0.0,
            observed_value=0.0,
        )
        aggregate = DomainAggregate(
            domain="tooling_build",
            agent_votes=[vote],
            market_verdict="AUTHORIZE",
            confidence=1.0,
            rule_measurements=[],
        )
        with contextlib.redirect_stdout(io.StringIO()):
            decision = GuardX108().decide(aggregate)
        self._assert_hold_without_ticket(decision)
        self.assertEqual(decision.reason_code, "INDEPENDENT_MEASURE_ATTESTATION_REQUIRED")


if __name__ == "__main__":
    unittest.main()
