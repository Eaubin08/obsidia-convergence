import unittest

from obsidia_codex2.binary_representation import (
    BinaryContractError, Claim, TransformLaw, add_modular, compose, decode_unsigned,
    encode_twos_complement, encode_unsigned, python_byte_law_catalogue,
    decode_bitvector, encode_bitvector, ieee754_fields, lit, pred,
    reinterpret_twos_complement, sign_extend, signed_overflow_add, truncate,
    var, zero_extend,
)


class BinaryRepresentationTests(unittest.TestCase):
    def test_ctypes_abi_probe_reports_host_scoped_alignment_and_offsets(self):
        from obsidia_codex2.abi_layout import probe_ctypes_structure
        layout = probe_ctypes_structure((("tag", "u8"), ("count", "u32"), ("small", "u16")))
        self.assertEqual([x["name"] for x in layout["fields"]], ["tag", "count", "small"])
        offsets = [x["offset"] for x in layout["fields"]]
        self.assertEqual(offsets, sorted(offsets))
        self.assertGreaterEqual(layout["size"], layout["fields"][-1]["offset"] + layout["fields"][-1]["size"])
        self.assertEqual(layout["status"], "HOST_PROFILE_OBSERVED")

    def test_same_bits_have_distinct_unsigned_and_signed_interpretations(self):
        bits = bytes([0xFF])
        unsigned = decode_unsigned(bits, width=8, byteorder="little")
        signed = reinterpret_twos_complement(unsigned, width=8)
        self.assertEqual(unsigned, 255)
        self.assertEqual(signed, -1)

    def test_unsigned_byte_codec_roundtrips_all_values(self):
        for value in range(256):
            encoded = encode_unsigned(value, width=8, byteorder="little")
            self.assertEqual(decode_unsigned(encoded, width=8, byteorder="little"), value)

    def test_bitvector_roundtrips_byte_and_non_byte_widths(self):
        for width in (1, 5, 7, 8, 13, 16, 24, 32, 64, 127):
            samples = {0, 1, (1 << width) - 1, 1 << (width - 1)}
            for value in samples:
                for order in ("little", "big"):
                    with self.subTest(width=width, value=value, order=order):
                        self.assertEqual(decode_bitvector(encode_bitvector(value, width=width,
                                          byteorder=order), width=width, byteorder=order), value)
        with self.assertRaisesRegex(BinaryContractError, "BITVECTOR_PADDING_BITS_NONZERO"):
            decode_bitvector(b"\xff\xff", width=13, byteorder="little")

    def test_width_conversions_are_explicit_bitvector_operations(self):
        self.assertEqual(sign_extend(0xff, source_width=8, target_width=16), 0xffff)
        self.assertEqual(zero_extend(0xff, source_width=8, target_width=16), 0x00ff)
        self.assertEqual(truncate(0x1234, source_width=16, target_width=8), 0x34)

    def test_ieee754_field_decoder_preserves_signed_zero_and_special_classes(self):
        self.assertEqual(ieee754_fields(b"\x00\x80", width=16, byteorder="little")["category"], "ZERO")
        negative_zero = ieee754_fields(b"\x00\x80", width=16, byteorder="little")
        self.assertEqual(negative_zero["sign"], 1)
        self.assertEqual(ieee754_fields(b"\x00\x7c", width=16, byteorder="little")["category"], "INFINITY")
        self.assertEqual(ieee754_fields(b"\x01\x7c", width=16, byteorder="little")["category"], "NAN")

    def test_endianness_is_part_of_the_interpretation_contract(self):
        data = bytes([0x01, 0x02])
        self.assertEqual(decode_unsigned(data, width=16, byteorder="big"), 0x0102)
        self.assertEqual(decode_unsigned(data, width=16, byteorder="little"), 0x0201)

    def test_signed_encode_decode_boundary(self):
        for value in (-128, -1, 0, 1, 127):
            encoded = encode_twos_complement(value, width=8, byteorder="little")
            unsigned = decode_unsigned(encoded, width=8, byteorder="little")
            self.assertEqual(reinterpret_twos_complement(unsigned, width=8), value)
        with self.assertRaisesRegex(BinaryContractError, "SIGNED_VALUE_OUT_OF_RANGE"):
            encode_twos_complement(128, width=8, byteorder="little")

    def test_modular_add_and_signed_overflow_are_distinct_properties(self):
        self.assertEqual(add_modular(127, 1, width=8), 128)
        self.assertTrue(signed_overflow_add(127, 1, width=8))
        self.assertFalse(signed_overflow_add(1, 1, width=8))
        self.assertEqual(add_modular(31, 1, width=5), 0)

    def test_industrial_contract_laws_compose_and_roundtrip_bytes(self):
        bytes_to_unsigned, unsigned_to_signed, signed_to_bytes = python_byte_law_catalogue()
        composed = compose(compose(bytes_to_unsigned, unsigned_to_signed), signed_to_bytes)
        self.assertEqual(composed.domain, "bytes[1]")
        self.assertEqual(composed.codomain, "bytes[1]")
        for byte in range(256):
            self.assertEqual(composed.apply(bytes([byte])), bytes([byte]))
        self.assertEqual(len(composed.components), 3)
        self.assertEqual(composed.status, "COMPOSITION_CONTRACTS_PROVEN_BOUNDED")

    def test_incompatible_transform_domains_do_not_compose(self):
        first, _, third = python_byte_law_catalogue()
        candidate = compose(first, third)
        self.assertEqual(candidate.status, "COMPOSITION_REFUSED_NOMINAL_MISMATCH")
        self.assertEqual(candidate.compatibility["nominal"], "INCOMPATIBLE")

    def test_signed_encoder_rejects_implicit_coercions(self):
        _, _, law = python_byte_law_catalogue()
        for value in (True, 1.9, "12"):
            with self.subTest(value=value), self.assertRaises((BinaryContractError, TypeError)):
                law.apply(value)
        self.assertEqual(law.apply(12), b"\x0c")

    def test_composition_refuses_contradictory_precondition(self):
        value = var("value")
        claim = Claim("identity", "integer", "test", "PROVEN")
        first = TransformLaw("A", "integer", "integer", (),
                             (pred("eq", value, lit(1)),), (claim,), (), "fixture", "TESTED", lambda x: x)
        second = TransformLaw("B", "integer", "integer",
                              (pred("eq", value, lit(2)),), (), (claim,), (), "fixture", "TESTED", lambda x: x)
        composed = compose(first, second)
        self.assertEqual(composed.status, "COMPOSITION_REFUSED_PRECONDITION_CONTRADICTION")
        self.assertEqual(composed.compatibility["precondition_entailment"], "CONTRADICTED")
        with self.assertRaisesRegex(BinaryContractError, "COMPOSITION_NOT_QUALIFIED"):
            composed.apply(1)

    def test_unknown_predicate_does_not_qualify_composition(self):
        value = var("value")
        claim = Claim("identity", "integer", "test", "PROVEN")
        unknown = pred("relation_exists", "DEPENDENCY", "a")
        first = TransformLaw("A", "integer", "integer", (), (pred("ge", value, lit(0)),),
                             (claim,), (), "fixture", "TESTED", lambda x: x)
        second = TransformLaw("B", "integer", "integer", (unknown,), (), (claim,), (),
                              "fixture", "TESTED", lambda x: x)
        composed = compose(first, second)
        self.assertEqual(composed.status, "COMPOSITION_CANDIDATE_PRECONDITION_UNKNOWN")

    def test_free_status_label_does_not_qualify_a_transformation(self):
        value = var("value")
        claim = Claim("identity", "integer", "test", "PROVEN")
        first = TransformLaw("A", "integer", "integer", (), (pred("ge", value, lit(0)),),
                             (claim,), (), "unverified", "PROFILE_QUALIFIED", lambda x: x)
        second = TransformLaw("B", "integer", "integer", (pred("ge", value, lit(0)),), (),
                              (claim,), (), "unverified", "STANDARD_LIBRARY_CONTRACT_AND_TESTED", lambda x: x)
        self.assertEqual(compose(first, second).status, "COMPOSITION_CANDIDATE_PRECONDITION_UNKNOWN")

    def test_contradictory_interval_is_not_treated_as_vacuously_entailing(self):
        from obsidia_codex2.binary_representation import DomainStatus, domain_satisfiability, entails, Truth
        v = var("value")
        assumptions = (pred("ge", v, lit(2)), pred("le", v, lit(1)))
        self.assertEqual(domain_satisfiability(assumptions), DomainStatus.UNSATISFIABLE)
        self.assertEqual(entails(assumptions, assumptions[0]), Truth.UNKNOWN)

    def test_declared_integer_type_rejects_bool_and_string_at_runtime(self):
        first, _, _ = python_byte_law_catalogue()
        for value in (True, "2"):
            with self.subTest(value=value), self.assertRaisesRegex(BinaryContractError, "TRANSFORM_INPUT_TYPE_OR_DOMAIN_MISMATCH"):
                first.apply(value)

    def test_direct_malformed_predicate_construction_is_rejected(self):
        from obsidia_codex2.binary_representation import evaluate, Truth, Predicate, Expr
        malformed = Predicate("ge", (Expr("var", ("not_allowed",)), Expr("literal", (1,))))
        self.assertEqual(evaluate(malformed, {"value": 2}), Truth.UNKNOWN)

    def test_equal_domain_labels_do_not_override_structural_type_mismatch(self):
        from obsidia_codex2.binary_representation import RepresentationType
        claim = Claim("p", "scope", "fixture", "PROVEN")
        first = TransformLaw("A", "integer", "integer", (), (), (claim,), (), "fixture", "TESTED", lambda x: x,
                             domain_type=RepresentationType("integer", "i8", 8, True),
                             codomain_type=RepresentationType("integer", "i8", 8, True))
        second = TransformLaw("B", "integer", "integer", (), (), (claim,), (), "fixture", "TESTED", lambda x: x,
                              domain_type=RepresentationType("integer", "u8", 8, False),
                              codomain_type=RepresentationType("integer", "u8", 8, False))
        candidate = compose(first, second)
        self.assertEqual(candidate.status, "COMPOSITION_REFUSED_TYPE_MISMATCH")


if __name__ == "__main__":
    unittest.main()
