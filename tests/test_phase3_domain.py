"""Tests for the small domain additions made in Phase 3.

* number_parsing.py (shared by the CLI and the GUI)
* MarkovModel.replace_matrix / Workspace.update_transition_matrix
* Workspace.duplicate_model and is_model_in_use
* Monte Carlo convergence checkpoints and the progress callback
* reading workspace files written by Phase 2 (no checkpoints)
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from markovlab.examples import build_weather_model
from markovlab.exceptions import (InvalidParameterError,
                                  InvalidTransitionMatrixError,
                                  ModelInUseError, StorageError)
from markovlab.experiments import (DistributionExperiment,
                                   MonteCarloExperiment, checkpoint_schedule)
from markovlab.json_store import JsonWorkspaceStore
from markovlab.markov_model import MarkovModel
from markovlab.number_parsing import (parse_number, parse_number_list,
                                      parse_whole_number)
from markovlab.workspace import Workspace

PHASE2_FILE = Path(__file__).resolve().parent / "fixtures" / "phase2_workspace.json"


class NumberParsingTests(unittest.TestCase):

    def test_decimals_and_fractions(self):
        self.assertEqual(parse_number("0.25"), 0.25)
        self.assertEqual(parse_number(" .5 "), 0.5)
        self.assertAlmostEqual(parse_number("1/3"), 1 / 3)
        self.assertEqual(parse_number("1"), 1.0)

    def test_bad_text_is_rejected(self):
        for text in ["", "abc", "1/0", "0.2.3"]:
            with self.assertRaises(InvalidParameterError):
                parse_number(text)

    def test_huge_number_gives_a_message_not_a_crash(self):
        # '1e400' is valid text but too large for a float (OverflowError).
        with self.assertRaises(InvalidParameterError):
            parse_number("1e400")

    def test_lists_need_the_right_count(self):
        self.assertEqual(parse_number_list("0.5, 1/2", 2), [0.5, 0.5])
        with self.assertRaises(InvalidParameterError):
            parse_number_list("0.5 0.5", 3)

    def test_whole_numbers(self):
        self.assertEqual(parse_whole_number("20", "n"), 20)
        self.assertIsNone(parse_whole_number("  ", "Seed", allow_blank=True))
        with self.assertRaises(InvalidParameterError):
            parse_whole_number("2.5", "n")


class WholeMatrixUpdateTests(unittest.TestCase):

    def test_replace_matrix_is_all_or_nothing(self):
        model = build_weather_model()
        bad = [[0.5, 0.5, 0.0], [0.5, 0.5, 0.0], [0.9, 0.9, 0.0]]   # row 3 bad
        with self.assertRaises(InvalidTransitionMatrixError):
            model.replace_matrix(bad)
        self.assertEqual(model.matrix_rows()[0], [0.7, 0.2, 0.1])  # untouched
        good = [[0, 1, 0], [0, 0, 1], [1, 0, 0]]
        model.replace_matrix(good)
        self.assertEqual(model.transition_probability("Sunny", "Cloudy"), 1.0)

    def test_replace_matrix_checks_the_size(self):
        model = build_weather_model()
        with self.assertRaises(InvalidTransitionMatrixError):
            model.replace_matrix([[0.5, 0.5], [0.5, 0.5]])

    def test_workspace_refuses_to_edit_a_model_in_use(self):
        workspace = Workspace()
        model = build_weather_model()
        workspace.add_model(model)
        self.assertFalse(workspace.is_model_in_use("M1"))
        experiment = DistributionExperiment(model, "Sunny", 2)
        experiment.run()
        workspace.add_experiment(experiment)
        self.assertTrue(workspace.is_model_in_use("M1"))
        with self.assertRaises(ModelInUseError):
            workspace.update_transition_matrix("M1", [[1, 0, 0]] * 3)

    def test_duplicate_model_copies_states_and_matrix(self):
        workspace = Workspace()
        workspace.add_model(build_weather_model())
        new_id = workspace.duplicate_model("M1", "Weather copy")
        copy = workspace.get_model(new_id)
        self.assertEqual(new_id, "M2")
        self.assertEqual(copy.matrix_rows(), workspace.get_model("M1").matrix_rows())
        workspace.update_transition_matrix("M2", [[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        self.assertAlmostEqual(
            workspace.get_model("M1").transition_probability("Sunny", "Sunny"), 0.7)
        with self.assertRaises(InvalidParameterError):
            workspace.duplicate_model("M1", "weather")       # name taken


class CheckpointTests(unittest.TestCase):

    def test_schedule_small_and_large(self):
        self.assertEqual(checkpoint_schedule(5), [1, 2, 3, 4, 5])
        big = checkpoint_schedule(100_000)
        self.assertEqual(big[0], 1)
        self.assertEqual(big[-1], 100_000)
        self.assertEqual(big, sorted(set(big)))         # increasing, no repeats
        self.assertLessEqual(len(big), 151)

    def test_checkpoints_are_running_counts(self):
        experiment = MonteCarloExperiment(build_weather_model(), "Sunny", 4,
                                          3000, seed=8)
        experiment.run()
        runs = experiment.convergence_runs()
        frequencies = experiment.convergence_frequencies()
        self.assertEqual(runs[-1], 3000)
        for label in ("Sunny", "Cloudy", "Rainy"):
            self.assertEqual(len(frequencies[label]), len(runs))
            # the last checkpoint equals the final empirical frequency
            self.assertAlmostEqual(frequencies[label][-1],
                                   experiment.empirical_probabilities()[label])
        # at every checkpoint the frequencies form a probability vector
        for index in range(len(runs)):
            total = sum(frequencies[label][index] for label in frequencies)
            self.assertAlmostEqual(total, 1.0)

    def test_first_checkpoint_is_a_single_run(self):
        experiment = MonteCarloExperiment(build_weather_model(), "Sunny", 3,
                                          50, seed=2)
        experiment.run()
        first = [values[0] for values in experiment.convergence_frequencies().values()]
        self.assertEqual(sorted(first), [0.0, 0.0, 1.0])  # one run ends somewhere

    def test_checkpoints_do_not_change_the_result(self):
        # Same seed -> same terminal counts as the Phase 2 code produced.
        workspace = JsonWorkspaceStore(PHASE2_FILE).load()
        old = workspace.get_experiment("E3")
        again = MonteCarloExperiment(old.model, old.initial_state, old.n_steps,
                                     old.replicates, seed=old.seed)
        again.run()
        self.assertEqual(again.terminal_counts(), old.terminal_counts())

    def test_standard_error_shrinks_like_one_over_root_r(self):
        experiment = MonteCarloExperiment(build_weather_model(), "Sunny", 2,
                                          400, seed=1)
        experiment.run()
        self.assertAlmostEqual(experiment.standard_error("Sunny", 100),
                               2 * experiment.standard_error("Sunny", 400))

    def test_standard_error_needs_at_least_one_run(self):
        experiment = MonteCarloExperiment(build_weather_model(), "Sunny", 2,
                                          10, seed=1)
        experiment.run()
        with self.assertRaises(InvalidParameterError):
            experiment.standard_error("Sunny", 0)

    def test_progress_callback_is_called_and_reaches_the_end(self):
        calls = []
        experiment = MonteCarloExperiment(build_weather_model(), "Sunny", 2,
                                          1000, seed=1)
        experiment.set_progress_callback(lambda done, total: calls.append((done, total)))
        experiment.run()
        self.assertEqual(calls[-1], (1000, 1000))
        self.assertEqual(len(calls), 100)

    def test_zero_steps_and_one_state(self):
        model = MarkovModel("Single", ["Only"], [[1.0]])
        experiment = MonteCarloExperiment(model, "Only", 0, 20, seed=1)
        experiment.run()
        self.assertEqual(experiment.terminal_counts(), {"Only": 20})
        self.assertEqual(experiment.convergence_frequencies()["Only"], [1.0] * 20)
        self.assertEqual(experiment.standard_error("Only"), 0.0)


class FileCompatibilityTests(unittest.TestCase):

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.folder)

    def test_phase2_file_still_loads(self):
        workspace = JsonWorkspaceStore(PHASE2_FILE).load()
        monte_carlo = workspace.get_experiment("E3")
        self.assertFalse(monte_carlo.has_convergence_data)
        self.assertEqual(sum(monte_carlo.terminal_counts().values()), 5000)

    def test_checkpoints_survive_save_and_load(self):
        workspace = Workspace()
        model = build_weather_model()
        workspace.add_model(model)
        experiment = MonteCarloExperiment(model, "Rainy", 5, 700, seed=3)
        experiment.run()
        workspace.add_experiment(experiment)
        store = JsonWorkspaceStore(self.folder / "w.json")
        store.save(workspace)
        loaded = store.load().get_experiment("E1")
        self.assertTrue(loaded.has_convergence_data)
        self.assertEqual(loaded.convergence_runs(), experiment.convergence_runs())
        self.assertEqual(loaded.convergence_frequencies(),
                         experiment.convergence_frequencies())

    def test_tampered_checkpoints_are_rejected(self):
        workspace = Workspace()
        model = build_weather_model()
        workspace.add_model(model)
        experiment = MonteCarloExperiment(model, "Sunny", 3, 100, seed=3)
        experiment.run()
        workspace.add_experiment(experiment)
        path = self.folder / "w.json"
        JsonWorkspaceStore(path).save(workspace)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["experiments"][0]["result"]["checkpoints"][5][1][0] += 1
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(StorageError):
            JsonWorkspaceStore(path).load()


if __name__ == "__main__":
    unittest.main()
