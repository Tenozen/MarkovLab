"""Tests for MarkovModel: labels, path probabilities, distributions."""

import math
import random
import unittest

from markovlab.examples import build_weather_model
from markovlab.exceptions import (InvalidParameterError,
                                  InvalidTransitionMatrixError,
                                  UnknownStateError)
from markovlab.markov_model import MarkovModel


class ConstructionTests(unittest.TestCase):

    def test_example_model_is_valid(self):
        model = build_weather_model()
        self.assertEqual(model.state_labels, ("Sunny", "Cloudy", "Rainy"))
        self.assertEqual(model.number_of_states, 3)
        self.assertIsNone(model.model_id)       # no id before joining a workspace

    def test_matrix_size_must_match_number_of_states(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            MarkovModel("Bad", ["A", "B", "C"], [[0.5, 0.5], [0.5, 0.5]])

    def test_blank_name_is_rejected(self):
        with self.assertRaises(InvalidParameterError):
            MarkovModel("  ", ["A"], [[1.0]])

    def test_name_property_validates_on_assignment(self):
        model = build_weather_model()
        model.name = "  Weather 2  "
        self.assertEqual(model.name, "Weather 2")
        with self.assertRaises(InvalidParameterError):
            model.name = ""

    def test_id_can_only_be_assigned_once(self):
        model = build_weather_model()
        model.assign_id("M7")
        self.assertEqual(model.model_id, "M7")
        with self.assertRaises(InvalidParameterError):
            model.assign_id("M8")


class LabelInterfaceTests(unittest.TestCase):

    def setUp(self):
        self.model = build_weather_model()

    def test_transition_probability_by_label(self):
        self.assertAlmostEqual(
            self.model.transition_probability("Cloudy", "Rainy"), 0.3)
        self.assertEqual(self.model.transition_row("sunny"),
                         {"Sunny": 0.7, "Cloudy": 0.2, "Rainy": 0.1})

    def test_unknown_label_raises(self):
        with self.assertRaises(UnknownStateError):
            self.model.transition_probability("Snowy", "Sunny")

    def test_set_transition_row_validates(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            self.model.set_transition_row("Sunny", [0.9, 0.9, 0.0])
        self.assertAlmostEqual(self.model.transition_probability("Sunny", "Sunny"), 0.7)
        self.model.set_transition_row("Sunny", [0.0, 0.0, 1.0])
        self.assertEqual(self.model.transition_probability("Sunny", "Rainy"), 1.0)

    def test_transitions_lists_only_positive_entries(self):
        model = MarkovModel("Cycle", ["A", "B"], [[0.0, 1.0], [1.0, 0.0]])
        self.assertEqual(model.transitions(), [("A", "B", 1.0), ("B", "A", 1.0)])

    def test_matrix_rows_returns_a_copy(self):
        rows = self.model.matrix_rows()
        rows[0][0] = 0.0
        self.assertAlmostEqual(self.model.transition_probability("Sunny", "Sunny"), 0.7)


class PathProbabilityTests(unittest.TestCase):

    def setUp(self):
        self.model = build_weather_model()

    def test_hand_computed_example(self):
        # Sunny -> Cloudy (0.2), Cloudy -> Rainy (0.3): 0.2 * 0.3 = 0.06
        path = ["Sunny", "Cloudy", "Rainy"]
        self.assertAlmostEqual(self.model.path_probability(path), 0.06)
        self.assertAlmostEqual(self.model.path_log_probability(path),
                               math.log(0.06))

    def test_single_state_path_has_probability_one(self):
        self.assertEqual(self.model.path_probability(["Rainy"]), 1.0)

    def test_impossible_path_has_probability_zero(self):
        model = MarkovModel("Cycle", ["A", "B"], [[0.0, 1.0], [1.0, 0.0]])
        self.assertEqual(model.path_probability(["A", "A"]), 0.0)
        self.assertEqual(model.path_log_probability(["A", "A"]), -math.inf)

    def test_long_path_log_probability_stays_finite(self):
        path = ["Sunny"] + ["Cloudy", "Rainy"] * 500       # 1000 transitions
        self.assertEqual(self.model.path_probability(path), 0.0)   # underflow
        log_p = self.model.path_log_probability(path)
        self.assertTrue(math.isfinite(log_p))
        expected = math.log(0.2) + 499 * math.log(0.4) + 500 * math.log(0.3)
        self.assertAlmostEqual(log_p, expected, places=6)


class SamplingAndDistributionTests(unittest.TestCase):

    def setUp(self):
        self.model = build_weather_model()

    def test_sample_path_shape(self):
        path = self.model.sample_path("sunny", 25, random.Random(0))
        self.assertEqual(len(path), 26)            # n steps give n+1 states
        self.assertEqual(path[0], "Sunny")         # stored spelling is used
        self.assertGreater(self.model.path_probability(path), 0.0)

    def test_sample_path_is_reproducible_with_a_seed(self):
        first = self.model.sample_path("Sunny", 40, random.Random(9))
        second = self.model.sample_path("Sunny", 40, random.Random(9))
        self.assertEqual(first, second)

    def test_deterministic_cycle(self):
        model = MarkovModel("Cycle", ["A", "B", "C"],
                            [[0, 1, 0], [0, 0, 1], [1, 0, 0]])
        path = model.sample_path("A", 6, random.Random(4))
        self.assertEqual(path, ["A", "B", "C", "A", "B", "C", "A"])

    def test_distributions_are_labelled(self):
        table = self.model.distributions("Sunny", 2)
        self.assertEqual(table[0], {"Sunny": 1.0, "Cloudy": 0.0, "Rainy": 0.0})
        self.assertAlmostEqual(table[2]["Cloudy"], 0.26)

    def test_negative_steps_are_rejected(self):
        with self.assertRaises(InvalidParameterError):
            self.model.sample_path("Sunny", -1, random.Random(0))


class ConversionTests(unittest.TestCase):

    def test_to_dict_can_rebuild_an_equal_model(self):
        model = build_weather_model()
        model.assign_id("M1")
        data = model.to_dict()
        copy = MarkovModel(data["name"], data["states"], data["matrix"],
                           data["description"], data["model_id"],
                           data["created_at"])
        self.assertEqual(copy.to_dict(), data)


if __name__ == "__main__":
    unittest.main()
