"""Tests for the Experiment hierarchy."""

import math
import unittest

from markovlab.examples import build_weather_model
from markovlab.exceptions import (ExperimentStateError,
                                  InvalidParameterError,
                                  UnknownStateError)
from markovlab.experiments import (DistributionExperiment, Experiment,
                                   MonteCarloExperiment,
                                   SamplePathExperiment)


class AbstractBaseClassTests(unittest.TestCase):

    def test_experiment_cannot_be_created_directly(self):
        # Experiment is abstract (it inherits from ABC and has abstract
        # methods), so Python refuses to build one.
        with self.assertRaises(TypeError):
            Experiment(build_weather_model(), "Sunny", 3)

    def test_all_subclasses_are_experiments(self):
        model = build_weather_model()
        for experiment in [SamplePathExperiment(model, "Sunny", 3, seed=1),
                           DistributionExperiment(model, "Sunny", 3),
                           MonteCarloExperiment(model, "Sunny", 3, 10, seed=1)]:
            self.assertIsInstance(experiment, Experiment)


class TemplateMethodTests(unittest.TestCase):
    """run() validates first, so a bad experiment never gets a result."""

    def setUp(self):
        self.model = build_weather_model()

    def test_negative_steps_are_rejected_and_nothing_is_stored(self):
        experiment = DistributionExperiment(self.model, "Sunny", -2)
        with self.assertRaises(InvalidParameterError):
            experiment.run()
        self.assertFalse(experiment.is_completed)

    def test_unknown_initial_state_is_rejected(self):
        with self.assertRaises(UnknownStateError):
            SamplePathExperiment(self.model, "Snowy", 3, seed=1).run()

    def test_initial_state_spelling_is_normalised(self):
        experiment = DistributionExperiment(self.model, "rAiNy", 1)
        experiment.run()
        self.assertEqual(experiment.initial_state, "Rainy")

    def test_running_twice_is_refused(self):
        experiment = DistributionExperiment(self.model, "Sunny", 2)
        experiment.run()
        with self.assertRaises(ExperimentStateError):
            experiment.run()

    def test_results_are_unavailable_before_running(self):
        experiment = SamplePathExperiment(self.model, "Sunny", 2, seed=1)
        with self.assertRaises(ExperimentStateError):
            experiment.summary_lines()

    def test_monte_carlo_checks_its_extra_parameter(self):
        with self.assertRaises(InvalidParameterError):
            MonteCarloExperiment(self.model, "Sunny", 3, 0, seed=1).run()
        with self.assertRaises(InvalidParameterError):
            MonteCarloExperiment(self.model, "Sunny", 10_000, 10_000, seed=1).run()


class SamplePathExperimentTests(unittest.TestCase):

    def test_result_is_consistent(self):
        model = build_weather_model()
        experiment = SamplePathExperiment(model, "Sunny", 15, seed=2026)
        experiment.run()
        self.assertEqual(len(experiment.path), 16)
        self.assertEqual(experiment.path[0], "Sunny")
        self.assertAlmostEqual(experiment.probability,
                               model.path_probability(experiment.path))
        self.assertAlmostEqual(math.exp(experiment.log_probability),
                               experiment.probability)

    def test_same_seed_same_path(self):
        model = build_weather_model()
        first = SamplePathExperiment(model, "Sunny", 20, seed=5)
        second = SamplePathExperiment(model, "Sunny", 20, seed=5)
        first.run()
        second.run()
        self.assertEqual(first.path, second.path)

    def test_seed_is_chosen_and_kept_when_not_given(self):
        experiment = SamplePathExperiment(build_weather_model(), "Sunny", 5)
        self.assertIsInstance(experiment.seed, int)


class DistributionExperimentTests(unittest.TestCase):

    def test_values_match_hand_computation(self):
        experiment = DistributionExperiment(build_weather_model(), "Sunny", 3)
        experiment.run()
        self.assertAlmostEqual(experiment.distribution_at(2)["Sunny"], 0.57)
        self.assertAlmostEqual(experiment.distribution_at(3)["Sunny"], 0.511)
        with self.assertRaises(InvalidParameterError):
            experiment.distribution_at(4)

    def test_long_table_is_shortened_in_the_summary(self):
        experiment = DistributionExperiment(build_weather_model(), "Sunny", 100)
        experiment.run()
        short = experiment.summary_lines()
        full = experiment.summary_lines(show_all=True)
        self.assertLess(len(short), len(full))
        self.assertEqual(len(full), 2 + 101)


class MonteCarloExperimentTests(unittest.TestCase):

    def setUp(self):
        self.experiment = MonteCarloExperiment(build_weather_model(), "Sunny",
                                               5, 20000, seed=11)
        self.experiment.run()

    def test_counts_add_up_to_the_number_of_runs(self):
        self.assertEqual(sum(self.experiment.terminal_counts().values()), 20000)

    def test_theory_is_the_exact_distribution(self):
        exact = build_weather_model().distributions("Sunny", 5)[-1]
        for label, value in self.experiment.theoretical_probabilities().items():
            self.assertAlmostEqual(value, exact[label], places=12)

    def test_empirical_values_are_within_four_standard_errors(self):
        # With a fixed seed this test is deterministic; 4 standard errors
        # would be exceeded by chance far less than once in 10,000 seeds.
        for label, count, emp, pi, error, se in self.experiment.comparison_rows():
            self.assertLess(error, 4 * se, label)

    def test_same_seed_same_counts(self):
        again = MonteCarloExperiment(build_weather_model(), "Sunny", 5, 20000,
                                     seed=11)
        again.run()
        self.assertEqual(again.terminal_counts(),
                         self.experiment.terminal_counts())


class PolymorphismTests(unittest.TestCase):

    def test_same_calls_work_for_every_type(self):
        model = build_weather_model()
        experiments = [SamplePathExperiment(model, "Sunny", 4, seed=1),
                       DistributionExperiment(model, "Sunny", 4),
                       MonteCarloExperiment(model, "Sunny", 4, 100, seed=1)]
        kinds = set()
        for experiment in experiments:          # no type checks needed
            experiment.run()
            lines = experiment.summary_lines()
            self.assertTrue(len(lines) > 1)
            data = experiment.to_dict()
            kinds.add(data["kind"])
            self.assertEqual(data["parameters"]["n_steps"], 4)
        self.assertEqual(kinds, {"sample_path", "distribution", "monte_carlo"})


if __name__ == "__main__":
    unittest.main()
