"""Tests for JsonWorkspaceStore: saving, loading and corrupted files."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from markovlab.examples import build_weather_model
from markovlab.exceptions import StorageError
from markovlab.experiments import (DistributionExperiment,
                                   MonteCarloExperiment,
                                   SamplePathExperiment)
from markovlab.json_store import JsonWorkspaceStore
from markovlab.workspace import Workspace

EXAMPLE_FILE = Path(__file__).resolve().parent.parent / "examples" / "weather_workspace.json"


def full_workspace():
    """A workspace with one model and one experiment of each kind."""
    workspace = Workspace()
    model = build_weather_model()
    workspace.add_model(model)
    for experiment in [SamplePathExperiment(model, "Sunny", 12, seed=3),
                       DistributionExperiment(model, "Cloudy", 6),
                       MonteCarloExperiment(model, "Rainy", 8, 500, seed=4)]:
        experiment.run()
        workspace.add_experiment(experiment)
    return workspace


class StoreTestCase(unittest.TestCase):

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.path = self.folder / "workspace.json"
        self.store = JsonWorkspaceStore(self.path)

    def tearDown(self):
        shutil.rmtree(self.folder)

    def write_json(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def saved_data(self):
        self.store.save(full_workspace())
        return json.loads(self.path.read_text(encoding="utf-8"))


class RoundTripTests(StoreTestCase):

    def test_save_then_load_gives_the_same_data(self):
        original = full_workspace()
        self.store.save(original)
        loaded = self.store.load()
        self.assertEqual([m.to_dict() for m in loaded.list_models()],
                         [m.to_dict() for m in original.list_models()])
        self.assertEqual([e.to_dict() for e in loaded.list_experiments()],
                         [e.to_dict() for e in original.list_experiments()])

    def test_loaded_experiments_have_the_right_classes(self):
        self.store.save(full_workspace())
        loaded = self.store.load()
        classes = [type(e) for e in loaded.list_experiments()]
        self.assertEqual(classes, [SamplePathExperiment,
                                   DistributionExperiment,
                                   MonteCarloExperiment])
        # Association restored: experiments point to the loaded model object.
        self.assertIs(loaded.get_experiment("E1").model, loaded.get_model("M1"))

    def test_no_temporary_file_is_left_behind(self):
        self.store.save(full_workspace())
        self.assertEqual([p.name for p in self.folder.iterdir()],
                         ["workspace.json"])

    def test_new_ids_continue_after_loading(self):
        self.store.save(full_workspace())
        loaded = self.store.load()
        experiment = DistributionExperiment(loaded.get_model("M1"), "Sunny", 1)
        experiment.run()
        self.assertEqual(loaded.add_experiment(experiment), "E4")

    def test_shipped_example_file_loads(self):
        workspace = JsonWorkspaceStore(EXAMPLE_FILE).load()
        self.assertGreaterEqual(workspace.model_count, 1)
        self.assertEqual(workspace.get_model("M1").name, "Weather")


class CorruptedFileTests(StoreTestCase):

    def assert_rejected(self):
        with self.assertRaises(StorageError):
            self.store.load()

    def test_missing_file(self):
        self.assertFalse(self.store.exists())
        self.assert_rejected()

    def test_not_json(self):
        self.path.write_text("{ this is not json", encoding="utf-8")
        self.assert_rejected()

    def test_wrong_format_name(self):
        self.write_json({"format": "something-else", "schema_version": 1})
        self.assert_rejected()

    def test_unsupported_version(self):
        data = self.saved_data()
        data["schema_version"] = 99
        self.write_json(data)
        self.assert_rejected()

    def test_missing_field(self):
        data = self.saved_data()
        del data["models"][0]["states"]
        self.write_json(data)
        self.assert_rejected()

    def test_invalid_matrix_is_caught_by_the_model(self):
        data = self.saved_data()
        data["models"][0]["matrix"][0] = [0.5, 0.5, 0.5]
        self.write_json(data)
        self.assert_rejected()

    def test_experiment_pointing_to_missing_model(self):
        data = self.saved_data()
        data["experiments"][0]["model_id"] = "M99"
        self.write_json(data)
        self.assert_rejected()

    def test_unknown_experiment_kind(self):
        data = self.saved_data()
        data["experiments"][0]["kind"] = "teleport"
        self.write_json(data)
        self.assert_rejected()

    def test_inconsistent_result(self):
        data = self.saved_data()
        data["experiments"][2]["result"]["terminal_counts"]["Sunny"] += 1
        self.write_json(data)
        self.assert_rejected()

    def test_wrong_path_length(self):
        data = self.saved_data()
        data["experiments"][0]["result"]["path"].pop()
        self.write_json(data)
        self.assert_rejected()

    def test_malformed_checkpoint_entry(self):
        # A checkpoint must be [r, counts]; a one-element list used to
        # escape as an IndexError instead of a StorageError.
        data = self.saved_data()
        data["experiments"][2]["result"]["checkpoints"][0] = [5]
        self.write_json(data)
        self.assert_rejected()

    def test_distribution_table_must_belong_to_the_matrix(self):
        # Swap two numbers in pi_1: still a probability vector, but no
        # longer the pi_1 of this model, so it must not be shown as exact.
        data = self.saved_data()
        row = data["experiments"][1]["result"]["distributions"][1]
        row[0], row[1] = row[1], row[0]
        self.write_json(data)
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
