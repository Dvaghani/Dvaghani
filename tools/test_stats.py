import unittest
import xml.etree.ElementTree as ElementTree

from stats import draw, language_shares, longest_streak


def repository(**sizes):
    return {"languages": {"edges": [{"size": size, "node": {"name": name}} for name, size in sizes.items()]}}


class Stats(unittest.TestCase):
    def test_longest_streak_ignores_gaps(self):
        self.assertEqual(longest_streak([1, 1, 0, 3, 1, 2, 0]), 3)
        self.assertEqual(longest_streak([]), 0)

    def test_small_languages_are_grouped(self):
        shares = language_shares([repository(A=50, B=20, C=10), repository(D=8, E=6, F=4, G=2)])
        self.assertEqual(shares[0], ("A", 50))
        self.assertEqual(shares[-1][0], "Other")
        self.assertAlmostEqual(sum(share for _, share in shares), 100)

    def test_a_new_account_still_gets_a_card(self):
        week = {"contributionDays": [{"date": "2026-01-04", "contributionCount": 0}]}
        user = {
            "contributionsCollection": {"contributionCalendar": {"totalContributions": 0, "weeks": [week]}},
            "repositories": {"totalCount": 0, "nodes": []},
        }
        for phone in (True, False):
            ElementTree.fromstring(draw(user, phone))


if __name__ == "__main__":
    unittest.main()
