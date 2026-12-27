import json
import tempfile
import unittest
from pathlib import Path

from memory_system import belief_history, load_claims, replay_claims, run_pipeline, summarize
from agents.extraction_agent import normalize_object, claim_extraction_agent
from agents.verification_agent import verification_agent

def claim(identifier, obj, *, source="A", subject="Company", predicate="funding",
          score=0.8, label="SUPPORTS", timestamp="2024-01-01T00:00:00Z"):
    return dict(id=identifier, timestamp=timestamp, source_id=source,
                source_reliability=score, verifiable="VERIFIABLE", label=label,
                claim=f"{subject} {predicate} {obj}", subject=subject,
                predicate=predicate, object=obj)

class PipelineTests(unittest.TestCase):
    def test_actual_fixture_is_repeatable(self):
        raw = load_claims()
        a = replay_claims(raw)
        b = replay_claims(raw)
        self.assertEqual(a, b)
        memory, history = a
        self.assertEqual(summarize(raw, memory, history)["claims_processed"], 49)
        self.assertEqual({row["claim_id"] for row in history}, {c["id"] for c in raw})
        self.assertEqual(memory["Startup A|raised funding of"]["object"], "$8M in 2022")
        self.assertEqual(memory["GreenTech Corp|was founded in"]["object"], "2010")
        self.assertEqual(memory["Roman Atwood|has"]["object"], "15 million YouTube subscribers")
        self.assertEqual(memory["Startup A|raised funding of"]["sources"], ["Bloomberg", "TechCrunch"])

    def test_normalization_preserves_year(self):
        self.assertEqual(normalize_object("five million dollars in 2021"), "$5M in 2021")
        self.assertNotEqual(normalize_object("$8M in 2021"), normalize_object("$8M in 2022"))

    def test_corrections_change_value_and_reset_provenance(self):
        memory, log = replay_claims([
            claim("1", "$5M in 2021", score=.7),
            claim("2", "five million dollars in 2021", source="B", score=.7),
            claim("3", "$8M in 2021", source="C", score=.8),
            claim("4", "$8M in 2022", source="D", score=.9),
        ])
        entry = memory["Company|funding"]
        self.assertEqual(entry["object"], "$8M in 2022")
        self.assertEqual(entry["sources"], ["D"])
        self.assertEqual(entry["corroboration_count"], 1)
        self.assertEqual(log[-1]["action"], "UPDATED")

    def test_repeat_source_does_not_inflate(self):
        memory, _ = replay_claims([claim("1", "2010"), claim("2", "2010")])
        self.assertEqual(memory["Company|funding"]["confidence"], .8)
        self.assertEqual(memory["Company|funding"]["corroboration_count"], 1)

    def test_refutation_cannot_become_support(self):
        memory, log = replay_claims([claim("1", "2010"), claim("2", "2012", score=1., label="REFUTES", source="B")])
        self.assertEqual(memory["Company|funding"]["object"], "2010")
        self.assertEqual(memory["Company|funding"]["sources"], ["A"])
        self.assertEqual(log[-1]["action"], "DOWNGRADED")
        self.assertEqual(replay_claims([claim("3", "2012", score=1., label="REFUTES")])[0], {})

    def test_stale_support_or_refutation_cannot_regress(self):
        for label in ("SUPPORTS", "REFUTES"):
            memory, history = replay_claims([
                claim("1", "2022", timestamp="2024-02-01T00:00:00Z"),
                claim("2", "2021", source="B", score=1, label=label,
                      timestamp="2024-01-01T00:00:00Z"),
            ])
            self.assertEqual(memory["Company|funding"]["object"], "2022")
            self.assertEqual(memory["Company|funding"]["confidence"], .8)
            self.assertEqual(history[-1]["action"], "REJECTED")

    def test_newer_source_revision(self):
        memory, _ = replay_claims([
            claim("1", "10 million", timestamp="2024-01-01T00:00:00Z"),
            claim("2", "15 million", timestamp="2024-01-02T00:00:00Z")
        ])
        self.assertEqual(memory["Company|funding"]["object"], "15 million")

    def test_same_conflict_does_not_replace(self):
        memory, log = replay_claims([claim("1", "2010"), claim("2", "2012", source="B")])
        self.assertEqual(memory["Company|funding"]["object"], "2010")
        self.assertEqual(log[-1]["action"], "DOWNGRADED")

    def test_eviction_and_exact_history(self):
        memory, history = replay_claims([
            claim("1", "x", subject="A", score=.7),
            claim("2", "x", subject="B", score=.8)
        ], max_entries=1)
        self.assertEqual(set(memory), {"B|funding"})
        self.assertEqual(history[-1]["action"], "FORGOTTEN")
        self.assertEqual(history[-1]["memory_key"], "A|funding")
        self.assertEqual([x["claim_id"] for x in belief_history("A", "funding", history)], ["1", "2"])
        self.assertEqual([x["claim_id"] for x in belief_history("B", "funding", history)], ["2"])

    def test_annotations_and_missing_timestamp(self):
        raw = claim("1", "a", timestamp=None, score=.40) | {"notes": "ignored"}
        normalized = claim_extraction_agent(raw)
        self.assertNotIn("notes", normalized)
        self.assertEqual(verification_agent(normalized), .34)
        self.assertEqual(replay_claims([raw])[0], {})

    def test_validation_duplicate_input(self):
        with self.assertRaisesRegex(ValueError, "duplicate claim ID"):
            replay_claims([claim("1", "a"), claim("1", "b")])
        with self.assertRaisesRegex(ValueError, "source_reliability"):
            replay_claims([claim("1", "a", score=float("nan"))])
        with self.assertRaisesRegex(ValueError, "timestamp"):
            replay_claims([claim("1", "a", timestamp="2024-01-01")])

    def test_cli_outputs_repeatable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run_pipeline(output_dir=out)
            names = ("memory_store.json", "change_log.json")
            first = [(out / n).read_bytes() for n in names]
            run_pipeline(output_dir=out)
            self.assertEqual(first, [(out / n).read_bytes() for n in names])
            self.assertIsInstance(json.loads(first[0]), dict)
            self.assertIsInstance(json.loads(first[1]), list)

if __name__ == "__main__":
    unittest.main()
