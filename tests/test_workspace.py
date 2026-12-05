"""Tests for Workspace: the object manager and its cross-object rules."""

import unittest

from markovlab.examples import build_weather_model
from markovlab.exceptions import (InvalidParameterError, ModelInUseError,
                                  NotFoundError)
from markovlab.experiments import DistributionExperiment
from markovlab.markov_model import MarkovModel
from markovlab.workspace import Workspace


def coin_model():
    return MarkovModel("Coin", ["Heads", "Tails"], [[0.5, 0.5], [0.5, 0.5]])


class ModelManagementTests(unittest.TestCase):

    def setUp(self):
        self.workspace = Workspace()

    def test_ids_are_handed_out_in_order(self):
        self.assertEqual(self.workspace.add_model(build_weather_model()), "M1")
        self.assertEqual(self.workspace.add_model(coin_model()), "M2")
        names = [m.name for m in self.workspace.list_models()]
        self.assertEqual(names, ["Weather", "Coin"])

    def test_lookup_ignores_case_and_spaces(self):
        self.workspace.add_model(build_weather_model())
        self.assertEqual(self.workspace.get_model(" m1 ").name, "Weather")

    def test_unknown_id_raises(self):
        with self.assertRaises(NotFoundError):
            self.workspace.get_model("M9")

    def test_duplicate_names_are_refused(self):
        self.workspace.add_model(build_weather_model())
        with self.assertRaises(InvalidParameterError):
            self.workspace.add_model(build_weather_model("weather"))

    def test_ids_stay_stable_after_deleting(self):
        self.workspace.add_model(build_weather_model())
        self.workspace.add_model(coin_model())
        self.workspace.remove_model("M1")
        self.assertEqual(self.workspace.get_model("M2").name, "Coin")
        # A new model gets M3, not the freed M1 (Module 08: dictionaries).
        self.assertEqual(self.workspace.add_model(build_weather_model()), "M3")

    def test_models_with_existing_ids_move_the_counter(self):
        model = build_weather_model()
        model.assign_id("M7")
        self.workspace.add_model(model)
        self.assertEqual(self.workspace.add_model(coin_model()), "M8")

    def test_rename_checks_for_duplicates(self):
        self.workspace.add_model(build_weather_model())
        self.workspace.add_model(coin_model())
        with self.assertRaises(InvalidParameterError):
            self.workspace.rename_model("M2", "WEATHER")
        self.workspace.rename_model("M2", "Fair coin")
        self.assertEqual(self.workspace.get_model("M2").name, "Fair coin")

    def test_rename_needs_text(self):
        self.workspace.add_model(build_weather_model())
        self.workspace.add_model(coin_model())
        with self.assertRaises(InvalidParameterError):
            self.workspace.rename_model("M2", 42)
        self.assertEqual(self.workspace.get_model("M2").name, "Coin")


class IntegrityRuleTests(unittest.TestCase):
    """Replacements for database foreign-key constraints."""

    def setUp(self):
        self.workspace = Workspace()
        self.model = build_weather_model()
        self.workspace.add_model(self.model)
        self.experiment = DistributionExperiment(self.model, "Sunny", 3)
        self.experiment.run()
        self.workspace.add_experiment(self.experiment)

    def test_experiment_gets_an_id(self):
        self.assertEqual(self.experiment.experiment_id, "E1")
        self.assertEqual(self.workspace.experiments_for_model("M1"),
                         [self.experiment])

    def test_model_in_use_cannot_be_deleted(self):
        with self.assertRaises(ModelInUseError):
            self.workspace.remove_model("M1")
        self.assertEqual(self.workspace.model_count, 1)

    def test_model_in_use_cannot_be_edited(self):
        with self.assertRaises(ModelInUseError):
            self.workspace.update_transition_row("M1", "Sunny", [1, 0, 0])
        self.assertAlmostEqual(
            self.model.transition_probability("Sunny", "Sunny"), 0.7)

    def test_model_can_be_deleted_after_its_experiments(self):
        self.workspace.remove_experiment("E1")
        self.workspace.remove_model("M1")
        self.assertEqual(self.workspace.model_count, 0)
        # Association: the model object itself is still usable elsewhere.
        self.assertEqual(self.model.name, "Weather")

    def test_unrun_experiment_is_refused(self):
        with self.assertRaises(InvalidParameterError):
            self.workspace.add_experiment(
                DistributionExperiment(self.model, "Sunny", 3))

    def test_experiment_on_a_foreign_model_is_refused(self):
        outsider = coin_model()                     # never added
        experiment = DistributionExperiment(outsider, "Heads", 2)
        experiment.run()
        with self.assertRaises(InvalidParameterError):
            self.workspace.add_experiment(experiment)

    def test_summary_counts_experiments_per_model(self):
        lines = self.workspace.summary_lines()
        self.assertIn("1 model(s), 1 experiment(s)", lines[0])
        self.assertIn("Distribution: 1", lines[1])


if __name__ == "__main__":
    unittest.main()
