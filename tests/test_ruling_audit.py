import unittest

from ruling_audit import audit_rulings, validate_rulings


class RulingAuditTests(unittest.TestCase):
    def test_latest_approved_ruling_wins_and_old_row_is_retained(self):
        result = audit_rulings([
            {
                "topic": "format",
                "statement": "Use new format",
                "source": "Note A",
                "date": "2026-12-01",
                "status": "approved",
            },
            {
                "topic": "format",
                "statement": "Keep existing format",
                "source": "Ruling B",
                "date": "2026-12-10",
                "status": "approved",
            },
        ])

        self.assertTrue(result["ok"])
        self.assertEqual(result["active"]["format"]["statement"], "Keep existing format")
        self.assertEqual([row["statement"] for row in result["history"]], ["Use new format"])

    def test_pending_ruling_is_not_active(self):
        result = audit_rulings([
            {
                "topic": "export",
                "statement": "Add optional field",
                "source": "Discussion C",
                "date": "2026-12-12",
                "status": "pending",
            }
        ])

        self.assertTrue(result["ok"])
        self.assertEqual(result["active"], {})
        self.assertEqual(len(result["pending"]), 1)

    def test_same_day_conflicting_approved_rulings_are_reported(self):
        result = audit_rulings([
            {
                "topic": "format",
                "statement": "Use A",
                "source": "Note A",
                "date": "2026-12-10",
                "status": "approved",
            },
            {
                "topic": "format",
                "statement": "Use B",
                "source": "Note B",
                "date": "2026-12-10",
                "status": "approved",
            },
        ])

        self.assertFalse(result["ok"])
        self.assertNotIn("format", result["active"])
        self.assertEqual(len(result["conflicts"]), 1)

    def test_invalid_status_and_date_are_rejected(self):
        errors = validate_rulings([
            {
                "topic": "format",
                "statement": "Use A",
                "source": "Note A",
                "date": "10/12/2026",
                "status": "final-ish",
            }
        ])

        self.assertEqual(len(errors), 2)


if __name__ == "__main__":
    unittest.main()
