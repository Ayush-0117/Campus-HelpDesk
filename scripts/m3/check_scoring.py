"""Run T07 formula assertions and score the independently labeled fixture split."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from incidents.matching import (
    Evidence, RankingUnavailable, TfidfVectorizer, location_similarity, match_band, normalize, rank_matches,
    score_components, tokenize_text,
)
from incidents.priority import band, score_priority


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class M3Scoring(unittest.TestCase):
    def test_worked_match(self):
        result, components = score_components({
            "text": 0.86, "category": 1, "subcategory": 1, "location": 0.5, "time": 0.9,
        })
        self.assertAlmostEqual(result, 87)
        self.assertAlmostEqual(components["text"]["points"], 43)
        self.assertEqual([match_band(score) for score in (64.999, 65, 84.999, 85)],
                         ["keep_separate", "review", "review", "bulk_confirmation"])
        self.assertEqual(normalize(" WI‑FI   LIC-04 Not "), "wifi lic-04 not")
        self.assertEqual(location_similarity("Science Block / Lab 2", "Science Block"), 0.5)
        self.assertEqual(location_similarity("Block A-Lab 1", "Block A-Lab 2"), 0.5)
        self.assertEqual(tokenize_text(normalize("परीक्षा पोर्टल-503 बंद है!")), ["परीक्षा", "पोर्टल-503", "बंद", "है"])
        self.assertEqual(tokenize_text(normalize("WI-FI err-503 ERR_502 v1.2 not working. ?!")),
                         ["wifi", "err-503", "err_502", "v1.2", "not", "working"])

    def test_ranking_ties_and_missing_evidence(self):
        query = Evidence("ticket", "q", "Exam portal 503", service="live_exam", activity=NOW)
        first = Evidence("incident", "a", query.title, service="shared_lab", activity=NOW)
        second = Evidence("ticket", "b", query.title, service="live_exam", activity=NOW)
        empty = Evidence("ticket", "c", "?!", service="live_exam", activity=NOW - timedelta(days=1))
        scores = rank_matches(query, [second, query, empty, first])
        self.assertEqual([row["id"] for row in scores], ["a", "b", "c"])
        self.assertTrue(scores[0]["service_conflict"])
        self.assertTrue(scores[0]["requires_individual_review"])
        self.assertTrue(scores[1]["requires_individual_review"])
        self.assertIsNone(scores[2]["components"]["text"]["points"])
        self.assertEqual(scores[2]["components"]["time"]["value"], 0)
        self.assertIn("missing_text", scores[2]["reason_flags"])

    def test_missing_text_never_bulk_confirms_or_outranks_text(self):
        common = {"category": "Campus Network", "subcategory": "Wi-Fi", "location": "Block A", "activity": NOW}
        query = Evidence("ticket", "q", "wifi down", **common)
        junk = Evidence("ticket", "junk", "?!", **common)
        real = Evidence("ticket", "real", "campus wireless disconnected", category="Other",
                        subcategory="Error message", location="Block B", activity=NOW - timedelta(hours=12))
        time_only = Evidence("ticket", "time", "?!", activity=NOW)
        ranked = rank_matches(query, [junk, time_only, real])
        self.assertEqual([row["id"] for row in ranked], ["real", "junk", "time"])
        for missing in ranked[1:]:
            self.assertNotEqual(missing["band"], "bulk_confirmation")
            self.assertEqual(missing["band"], "review")
            self.assertTrue(missing["requires_individual_review"])
            self.assertIn("missing_text", missing["reason_flags"])
        self.assertAlmostEqual(ranked[1]["score"], 100.0)
        self.assertAlmostEqual(ranked[2]["score"], 100.0)

    def test_priority_cutoffs_reporters_and_floors(self):
        self.assertEqual([band(value) for value in (34.99, 35, 59.99, 60, 79.99, 80)],
                         ["Low", "Medium", "Medium", "High", "High", "Urgent"])
        initial = {"severity": "minor", "service": "ordinary", "urgency": "routine", "now": NOW}
        for hours, minimum in [(47.99, "Low"), (48, "Medium"), (95.99, "Medium"), (96, "High")]:
            score = score_priority(**initial, reporters=["one", "one", "two", ""],
                                   detected_at=NOW - timedelta(hours=hours))
            self.assertEqual(score["reporter_count"], 2)
            self.assertEqual(score["computed_band"], minimum)
        full = score_priority(**initial, reporters=map(str, range(301)), detected_at=NOW)
        self.assertEqual(full["components"]["impact"]["value"], 100)
        resolved = score_priority(**initial, reporters=[], detected_at=NOW - timedelta(days=6), state="Resolved")
        self.assertIsNone(resolved["age_floor"])
        resolved_override = score_priority(
            severity="blocked", service="live_exam", urgency="active", reporters=["one"],
            detected_at=NOW - timedelta(days=6), now=NOW, state="Resolved",
            override={"band": "Low", "reason": "Fictional override", "expires_at": NOW + timedelta(hours=2)},
        )
        self.assertIsNone(resolved_override["override"])
        self.assertIsNone(resolved_override["age_floor"])
        self.assertIsNone(resolved_override["critical_floor"])
        self.assertEqual(resolved_override["effective_band"], resolved_override["base_band"])

    def test_protected_age_floors_and_independent_exam(self):
        lower = {"band": "Low", "expires_at": NOW + timedelta(hours=2)}
        for hours, expected in [(48, "Medium"), (96, "High")]:
            result = score_priority(severity="minor", service="ordinary", urgency="routine", reporters=["one"],
                                    detected_at=NOW-timedelta(hours=hours), now=NOW, override=lower)
            self.assertEqual(result["effective_band"], expected)
        exam = score_priority(severity="blocked", service="live_exam", urgency="active", reporters=["one"],
                              detected_at=NOW, now=NOW, override=lower)
        self.assertAlmostEqual(exam["score"], 62.04, places=2)
        self.assertEqual(exam["effective_band"], "Urgent")

    def test_scoring_failure_is_distinct_from_a_low_score(self):
        with patch.object(TfidfVectorizer, "fit_transform", side_effect=RuntimeError):
            with self.assertRaises(RankingUnavailable):
                rank_matches(Evidence("ticket", "one", "Exam 503"), [Evidence("ticket", "two", "Exam 503")])

    def test_exam_priority_and_expiring_override(self):
        initial = {"severity": "blocked", "service": "live_exam", "urgency": "active",
                   "reporters": list(map(str, range(12))), "detected_at": NOW, "now": NOW}
        lower = {"band": "Low", "reason": "Fictional review", "expires_at": NOW + timedelta(minutes=1)}
        score = score_priority(**initial, override=lower)
        self.assertAlmostEqual(score["score"], 70.24, places=2)
        self.assertEqual((score["computed_band"], score["effective_band"]), ("High", "Urgent"))
        self.assertEqual(score["override"]["band"], "Low")
        expired = score_priority(**{**initial, "now": lower["expires_at"]}, override=lower)
        self.assertIsNone(expired["override"])
        self.assertEqual(expired["effective_band"], "Urgent")


def evaluate():
    data = json.loads(Path(__file__).with_name("match_fixtures.json").read_text())
    assert {group["family"] for group in data["development"]}.isdisjoint(
        {group["family"] for group in data["held_out"]})
    for split, cases in data.items():
        tp = suggestions = positives = hits = 0
        for case in cases:
            query = Evidence("ticket", "query", *case["query"], activity=NOW)
            candidates = [Evidence("incident", row[0], *row[1:], activity=NOW - timedelta(hours=1))
                          for row in case["candidates"]]
            ranked = rank_matches(query, candidates)
            related = set(case["related"])
            flagged = {row["id"] for row in ranked if row["score"] >= 65}
            top = {row["id"] for row in ranked[:5]}
            tp += len(flagged & related)
            suggestions += len(flagged)
            positives += len(related)
            hits += bool(related & top)
            print(f"{split}/{case['family']} scores " + ", ".join(
                f"{row['id']}={row['score']:.2f}" for row in ranked))
            print(f"  missed={sorted(related - flagged)} unrelated suggestions={sorted(flagged - related)} "
                  f"outside top five={sorted(related - top)}")
        metrics = (f"{tp / suggestions:.3f}" if suggestions else "unavailable",
                   f"{tp / positives:.3f}" if positives else "unavailable", f"{hits / len(cases):.3f}")
        print(f"{split}: {len(cases)} incident families, {positives} related pairs, {suggestions} suggestions. "
              f"Precision {metrics[0]}, recall {metrics[1]}, top-five family hit rate {metrics[2]}.")


if __name__ == "__main__":
    results = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(M3Scoring))
    if not results.wasSuccessful():
        raise SystemExit(1)
    evaluate()
