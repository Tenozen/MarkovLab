"""Tests for StateSpace: the rules on state labels."""

import unittest

from markovlab.exceptions import InvalidStateSpaceError, UnknownStateError
from markovlab.state_space import StateSpace


class StateSpaceTests(unittest.TestCase):

    def test_label_of_rejects_an_index_outside_the_list(self):
        # Python lists accept -1 (the last item); a state number must not.
        space = StateSpace(["Sunny", "Rainy"])
        self.assertEqual(space.label_of(1), "Rainy")
        for bad_index in [-1, 2, "0"]:
            with self.assertRaises(UnknownStateError):
                space.label_of(bad_index)

    def test_valid_labels_keep_their_order(self):
        space = StateSpace(["Sunny", "Cloudy", "Rainy"])
        self.assertEqual(space.size, 3)
        self.assertEqual(space.labels, ("Sunny", "Cloudy", "Rainy"))
        self.assertEqual(space.index_of("Rainy"), 2)
        self.assertEqual(space.label_of(1), "Cloudy")

    def test_whitespace_is_trimmed(self):
        space = StateSpace([" Sunny ", "Rainy"])
        self.assertEqual(space.labels, ("Sunny", "Rainy"))

    def test_lookup_ignores_upper_and_lower_case(self):
        space = StateSpace(["Sunny", "Rainy"])
        self.assertEqual(space.index_of("sUNNY"), 0)
        self.assertEqual(space.canonical_label("rainy"), "Rainy")
        self.assertTrue(space.contains("SUNNY"))
        self.assertFalse(space.contains("Snowy"))

    def test_empty_list_is_rejected(self):
        with self.assertRaises(InvalidStateSpaceError):
            StateSpace([])

    def test_blank_label_is_rejected(self):
        with self.assertRaises(InvalidStateSpaceError):
            StateSpace(["Sunny", "   "])

    def test_duplicate_label_is_rejected_regardless_of_case(self):
        with self.assertRaises(InvalidStateSpaceError):
            StateSpace(["Sunny", "sunny"])

    def test_non_text_label_is_rejected(self):
        with self.assertRaises(InvalidStateSpaceError):
            StateSpace(["Sunny", 3])

    def test_unknown_label_raises(self):
        space = StateSpace(["Sunny", "Rainy"])
        with self.assertRaises(UnknownStateError):
            space.index_of("Snowy")

    def test_labels_cannot_be_changed_from_outside(self):
        space = StateSpace(["A", "B"])
        labels = space.labels
        self.assertIsInstance(labels, tuple)   # tuples cannot be appended to
        self.assertEqual(space.size, 2)


if __name__ == "__main__":
    unittest.main()
