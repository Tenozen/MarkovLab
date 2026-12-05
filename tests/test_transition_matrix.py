"""Tests for TransitionMatrix: the row-stochastic rule and the mathematics."""

import math
import random
import unittest

from markovlab.exceptions import (InvalidParameterError,
                                  InvalidTransitionMatrixError)
from markovlab.transition_matrix import TransitionMatrix

WEATHER = [[0.7, 0.2, 0.1],
           [0.3, 0.4, 0.3],
           [0.2, 0.4, 0.4]]


class ValidationTests(unittest.TestCase):

    def test_valid_matrix_is_accepted(self):
        matrix = TransitionMatrix(WEATHER)
        self.assertEqual(matrix.size, 3)
        self.assertAlmostEqual(matrix.probability(1, 2), 0.3)

    def test_integers_and_rounding_noise_are_accepted(self):
        TransitionMatrix([[1, 0], [0, 1]])
        TransitionMatrix([[0.1, 0.2, 0.7], [0.1, 0.2, 0.7], [1 / 3, 1 / 3, 1 / 3]])
        TransitionMatrix([[0.5, 0.5 + 1e-12], [1.0, 0.0]])

    def test_negative_entry_is_rejected(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[1.2, -0.2], [0.5, 0.5]])

    def test_row_not_summing_to_one_is_rejected(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[0.3333, 0.3333, 0.3333]] * 3)
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[0.5, 0.5 + 1e-6], [1.0, 0.0]])

    def test_nan_and_infinity_are_rejected(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[float("nan"), 1.0], [0.5, 0.5]])
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[float("inf"), 0.0], [0.5, 0.5]])

    def test_non_square_and_ragged_matrices_are_rejected(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[0.5, 0.5]])                 # 1 row, 2 columns
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[1.0], [0.5, 0.5]])          # rows differ

    def test_empty_matrix_is_rejected(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([])

    def test_booleans_and_text_are_rejected(self):
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([[True, False], [0.5, 0.5]])
        with self.assertRaises(InvalidTransitionMatrixError):
            TransitionMatrix([["half", 0.5], [0.5, 0.5]])


class EncapsulationTests(unittest.TestCase):

    def test_invalid_set_row_leaves_matrix_unchanged(self):
        matrix = TransitionMatrix(WEATHER)
        with self.assertRaises(InvalidTransitionMatrixError):
            matrix.set_row(0, [0.5, 0.5, 0.5])
        self.assertEqual(matrix.row(0), (0.7, 0.2, 0.1))

    def test_valid_set_row_replaces_the_row(self):
        matrix = TransitionMatrix(WEATHER)
        matrix.set_row(0, [0.0, 0.5, 0.5])
        self.assertEqual(matrix.row(0), (0.0, 0.5, 0.5))

    def test_returned_lists_are_copies(self):
        matrix = TransitionMatrix(WEATHER)
        copy = matrix.to_lists()
        copy[0][0] = 99.0
        self.assertEqual(matrix.probability(0, 0), 0.7)

    def test_bad_index_is_rejected(self):
        matrix = TransitionMatrix(WEATHER)
        with self.assertRaises(InvalidParameterError):
            matrix.probability(3, 0)


class DistributionTests(unittest.TestCase):

    def setUp(self):
        self.matrix = TransitionMatrix(WEATHER)

    def test_two_steps_from_sunny(self):
        pi = self.matrix.distributions([1.0, 0.0, 0.0], 2)
        self.assertEqual(len(pi), 3)                     # pi_0, pi_1, pi_2
        expected = [0.57, 0.26, 0.17]
        for actual, wanted in zip(pi[2], expected):
            self.assertAlmostEqual(actual, wanted, places=12)

    def test_thirty_steps_approach_six_four_three_thirteenths(self):
        pi_30 = self.matrix.distributions([1.0, 0.0, 0.0], 30)[-1]
        for actual, wanted in zip(pi_30, [6 / 13, 4 / 13, 3 / 13]):
            self.assertAlmostEqual(actual, wanted, places=9)

    def test_every_distribution_is_a_probability_vector(self):
        for pi in self.matrix.distributions([0.2, 0.5, 0.3], 50):
            self.assertTrue(all(p >= 0 for p in pi))
            self.assertAlmostEqual(math.fsum(pi), 1.0, places=12)

    def test_zero_steps_returns_only_the_start(self):
        self.assertEqual(self.matrix.distributions([0, 1, 0], 0), [[0.0, 1.0, 0.0]])

    def test_invalid_start_distribution_is_rejected(self):
        with self.assertRaises(InvalidParameterError):
            self.matrix.next_distribution([0.5, 0.5, 0.5])
        with self.assertRaises(InvalidParameterError):
            self.matrix.distributions([1.0, 0.0, 0.0], -1)


class SamplingTests(unittest.TestCase):

    def test_same_seed_gives_same_draws(self):
        matrix = TransitionMatrix(WEATHER)
        first = [matrix.sample_next_state(0, random.Random(5)) for _ in range(3)]
        second = [matrix.sample_next_state(0, random.Random(5)) for _ in range(3)]
        self.assertEqual(first, second)

    def test_zero_probability_state_is_never_drawn(self):
        matrix = TransitionMatrix([[0.0, 0.5, 0.5], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        generator = random.Random(1)
        for _ in range(5000):
            self.assertNotEqual(matrix.sample_next_state(0, generator), 0)

    def test_certain_transition_is_always_drawn(self):
        matrix = TransitionMatrix([[0.0, 1.0], [1.0, 0.0]])
        generator = random.Random(3)
        for _ in range(100):
            self.assertEqual(matrix.sample_next_state(0, generator), 1)

    def test_frequencies_match_the_row(self):
        matrix = TransitionMatrix(WEATHER)
        generator = random.Random(123)
        draws = 30000
        counts = [0, 0, 0]
        for _ in range(draws):
            counts[matrix.sample_next_state(0, generator)] += 1
        for count, p in zip(counts, [0.7, 0.2, 0.1]):
            standard_error = math.sqrt(p * (1 - p) / draws)
            self.assertLess(abs(count / draws - p), 4 * standard_error)


if __name__ == "__main__":
    unittest.main()
