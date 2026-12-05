"""Tests for the graphical interface.

They open a real (hidden) MarkovLab window, fill in its fields and press
its buttons by calling the same methods the buttons call. They check that
the GUI uses the domain classes correctly - e.g. that the numbers shown
are the ones the experiment objects computed.

The tests are SKIPPED automatically when Tkinter or Matplotlib is not
installed, or when no screen is available (e.g. on a server).
"""

import shutil
import tempfile
import unittest
from pathlib import Path

try:
    import tkinter as tk
    import matplotlib  # noqa: F401
    from markovlab.gui.app import MarkovLabApp
    GUI_IMPORTS_OK = True
except ImportError:
    GUI_IMPORTS_OK = False

from markovlab.experiments import (DistributionExperiment,
                                   MonteCarloExperiment,
                                   SamplePathExperiment)
from markovlab.json_store import JsonWorkspaceStore
from markovlab.markov_model import MarkovModel
from markovlab.transition_matrix import TransitionMatrix

PHASE2_FILE = Path(__file__).resolve().parent / "fixtures" / "phase2_workspace.json"


def screen_available():
    if not GUI_IMPORTS_OK:
        return False
    try:
        root = tk.Tk()
        root.destroy()
        return True
    except tk.TclError:
        return False


SCREEN_OK = screen_available()


@unittest.skipUnless(SCREEN_OK, "Tkinter/Matplotlib or a display is not available")
class GuiTestCase(unittest.TestCase):
    """Creates a hidden window with its own temporary data file."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.data_file = self.folder / "workspace.json"
        self.app = MarkovLabApp(JsonWorkspaceStore(self.data_file),
                                use_dialogs=False)
        self.app.withdraw()            # never shown on screen
        self.app.start()               # no file yet -> example weather model
        self.app.update()

    def tearDown(self):
        self.app.update_idletasks()    # let pending chart redraws finish
        self.app.destroy()
        shutil.rmtree(self.folder)

    @property
    def workspace(self):
        return self.app.workspace

    def weather(self):
        return self.workspace.list_models()[0]


class StartupAndModelTests(GuiTestCase):

    def test_starts_with_the_example_model_selected(self):
        self.assertEqual(self.workspace.model_count, 1)
        self.assertEqual(self.app.selected_model.name, "Weather")
        self.assertFalse(self.app.has_unsaved_changes)

    def test_create_a_model_through_the_form(self):
        tab = self.app.model_tab
        self.app.start_new_model()
        tab.fill_new_model_form("Coin", "Heads, Tails", "fair coin")
        tab.setup_matrix()
        tab.matrix_editor.set_cell(0, 0, "1/2")
        tab.matrix_editor.set_cell(0, 1, "0.5")
        tab.create_model()
        self.assertEqual(self.workspace.model_count, 2)
        coin = self.app.selected_model
        self.assertEqual(coin.name, "Coin")
        self.assertEqual(coin.state_labels, ("Heads", "Tails"))
        self.assertTrue(self.app.has_unsaved_changes)

    def test_invalid_matrix_shows_a_message_and_creates_nothing(self):
        tab = self.app.model_tab
        self.app.start_new_model()
        tab.fill_new_model_form("Coin", "Heads, Tails")
        tab.setup_matrix()
        tab.matrix_editor.set_cell(0, 0, "0.7")          # row sums to 1.2
        tab.create_model()
        self.assertIn("sums to", tab.message.text)
        self.assertEqual(self.workspace.model_count, 1)

    def test_bad_text_in_a_cell_names_the_cell(self):
        tab = self.app.model_tab
        self.app.start_new_model()
        tab.fill_new_model_form("Coin", "Heads, Tails")
        tab.setup_matrix()
        tab.matrix_editor.set_cell(1, 0, "half")
        tab.create_model()
        self.assertIn("Row Tails, column Heads", tab.message.text)

    def test_huge_number_in_a_cell_gives_a_message(self):
        tab = self.app.model_tab
        tab.matrix_editor.set_cell(0, 0, "1e400")      # used to crash
        tab.apply_matrix()
        self.assertIn("too large", tab.message.text)

    def test_row_sum_hint_is_not_rounded_to_one(self):
        tab = self.app.model_tab
        self.app.start_new_model()
        tab.fill_new_model_form("Third", "A, B, C")
        tab.setup_matrix()
        for j in range(3):
            tab.matrix_editor.set_cell(0, j, "0.33333")
        sums = tab.matrix_editor.row_sum_texts()
        self.assertEqual(sums[0], "0.99999")          # not a red "1"
        self.assertEqual(sums[1], "1")

    def test_duplicate_states_are_reported(self):
        tab = self.app.model_tab
        self.app.start_new_model()
        tab.fill_new_model_form("Bad", "A, a")
        tab.setup_matrix()
        self.assertIn("Duplicate", tab.message.text)

    def test_editing_the_matrix_goes_through_the_workspace(self):
        tab = self.app.model_tab
        tab.matrix_editor.set_cell(0, 0, "0.6")
        tab.matrix_editor.set_cell(0, 1, "0.3")
        tab.apply_matrix()
        self.assertAlmostEqual(
            self.weather().transition_probability("Sunny", "Cloudy"), 0.3)

    def test_invalid_edit_leaves_the_model_unchanged(self):
        tab = self.app.model_tab
        before = self.weather().matrix_rows()
        tab.matrix_editor.set_cell(0, 0, "0.6")       # row 0 now sums to 0.9
        tab.matrix_editor.set_cell(2, 2, "0.5")       # row 2 sums to 1.1
        tab.apply_matrix()
        self.assertIn("not changed", tab.message.text)
        self.assertEqual(self.weather().matrix_rows(), before)

    def test_model_used_by_experiments_is_locked(self):
        self.app.distribution_tab.run_experiment()
        editor = self.app.model_tab.matrix_editor
        entry = editor.grid_slaves(row=1, column=1)[0]
        self.assertEqual(str(entry.cget("state")), "disabled")
        # Deleting the experiment unlocks it again.
        self.app.delete_experiment_by_id("E1")
        entry = editor.grid_slaves(row=1, column=1)[0]
        self.assertEqual(str(entry.cget("state")), "normal")

    def test_rename_duplicate_and_delete(self):
        tab = self.app.model_tab
        tab._name_entry.delete(0, "end")
        tab._name_entry.insert(0, "Weather A")
        tab.save_details()
        self.assertEqual(self.weather().name, "Weather A")
        tab.duplicate()
        self.assertEqual(self.workspace.model_count, 2)
        self.assertEqual(self.app.selected_model.name, "Weather A (copy)")
        self.app.model_tab.delete()                      # deletes the copy
        self.assertEqual(self.workspace.model_count, 1)

    def test_deleting_a_model_in_use_is_refused(self):
        self.app.sample_path_tab.run_experiment()
        self.app.model_tab.delete()
        self.assertIn("cannot be deleted", self.app.model_tab.message.text)
        self.assertEqual(self.workspace.model_count, 1)


class ExperimentTabTests(GuiTestCase):

    def test_sample_path_matches_the_domain_object(self):
        tab = self.app.sample_path_tab
        tab.set_inputs("Sunny", 12)
        tab.set_seed("11")
        tab.run_experiment()
        stored = self.workspace.get_experiment("E1")
        self.assertIsInstance(stored, SamplePathExperiment)
        reference = SamplePathExperiment(self.weather(), "Sunny", 12, seed=11)
        reference.run()
        self.assertEqual(stored.path, reference.path)
        self.assertIn("  →  ".join(reference.path), tab.result_text())

    def test_sample_path_with_zero_steps(self):
        tab = self.app.sample_path_tab
        tab.set_inputs("Rainy", 0)
        tab.run_experiment()
        self.assertIn("P = 1", tab.result_text())

    def test_bad_input_is_reported_not_raised(self):
        tab = self.app.sample_path_tab
        tab.set_inputs("Sunny", "abc")
        tab.run_experiment()
        self.assertIn("whole number", tab.message.text)
        self.assertEqual(self.workspace.experiment_count, 0)

    def test_distribution_is_computed_once_and_reused_by_the_slider(self):
        calls = []
        original = TransitionMatrix.next_distribution

        def counting(matrix, distribution):
            calls.append(1)
            return original(matrix, distribution)

        TransitionMatrix.next_distribution = counting
        try:
            tab = self.app.distribution_tab
            tab.set_inputs("Sunny", 10)
            tab.run_experiment()
            computed = len(calls)
            for k in [0, 5, 10, 3, 1, 2]:
                tab.show_step(k)
        finally:
            TransitionMatrix.next_distribution = original
        self.assertEqual(computed, 10)          # N vector-matrix products
        self.assertEqual(len(calls), computed)  # slider moves cost nothing

    def test_distribution_chart_shows_pi_k_and_gray_pi_k_minus_1(self):
        tab = self.app.distribution_tab
        tab.set_inputs("Sunny", 6)
        tab.run_experiment()
        experiment = self.workspace.get_experiment("E1")
        self.assertIsInstance(experiment, DistributionExperiment)
        tab.show_step(2)
        ax = tab.chart.figure.axes[0]
        heights = [round(p.get_height(), 9) for p in ax.patches]
        self.assertEqual(heights[3:], [0.57, 0.26, 0.17])     # pi_2
        self.assertEqual(heights[:3], [0.7, 0.2, 0.1])        # pi_1, gray
        tab.show_step(0)
        heights = [round(p.get_height(), 9) for p in ax.patches]
        self.assertEqual(heights, [1.0, 0.0, 0.0])            # no gray bars
        self.assertEqual(tab.current_step, 0)

    def test_monte_carlo_run_with_progress_and_convergence(self):
        tab = self.app.monte_carlo_tab
        tab.set_inputs("Sunny", 5)
        tab.set_runs_and_seed(3000, 3)
        tab.run_experiment()
        experiment = self.workspace.get_experiment("E1")
        self.assertIsInstance(experiment, MonteCarloExperiment)
        self.assertEqual(sum(experiment.terminal_counts().values()), 3000)
        self.assertTrue(experiment.has_convergence_data)
        self.assertFalse(self.app.busy)
        self.assertEqual(tab.comparison_table.row_count(), 3)
        ax = tab.convergence_chart.figure.axes[0]
        self.assertIn("runs", ax.get_xlabel())

    def test_monte_carlo_limit_is_reported(self):
        tab = self.app.monte_carlo_tab
        tab.set_inputs("Sunny", 10_000)
        tab.set_runs_and_seed(10_000, 1)
        tab.run_experiment()
        self.assertIn("R x n", tab.message.text)
        self.assertFalse(self.app.busy)

    def test_data_cannot_be_changed_during_a_run(self):
        # A timer fires while the simulation is running (the progress
        # callback lets Tkinter handle events) and tries to interfere.
        seen = {}

        def interfere():
            seen["model tab"] = str(self.app.notebook.tab(self.app.model_tab, "state"))
            self.app.add_example_model()          # must be ignored
            seen["models"] = self.workspace.model_count

        tab = self.app.monte_carlo_tab
        self.app.notebook.select(tab)
        tab.set_inputs("Sunny", 20)
        tab.set_runs_and_seed(5000, 1)
        self.app.after(0, interfere)
        tab.run_experiment()
        self.assertEqual(seen, {"model tab": "disabled", "models": 1})
        self.assertEqual(str(self.app.notebook.tab(self.app.model_tab, "state")),
                         "normal")
        self.assertEqual(self.workspace.experiment_count, 1)

    def test_one_state_chain(self):
        single = MarkovModel("Single", ["Only"], [[1.0]])
        self.app.add_model(single)
        self.app.distribution_tab.set_inputs("Only", 0)
        self.app.distribution_tab.run_experiment()
        self.app.monte_carlo_tab.set_inputs("Only", 3)
        self.app.monte_carlo_tab.set_runs_and_seed(10, 1)
        self.app.monte_carlo_tab.run_experiment()
        self.assertEqual(self.workspace.experiment_count, 2)


class HistoryAndFileTests(GuiTestCase):

    def test_reopening_from_history_selects_the_right_tab(self):
        self.app.monte_carlo_tab.set_runs_and_seed(200, 1)
        self.app.monte_carlo_tab.run_experiment()                # E1
        self.app.sample_path_tab.run_experiment()                # E2
        self.app.open_experiment_by_id("E1")
        self.assertEqual(self.app.notebook.select(),
                         str(self.app.monte_carlo_tab))
        self.app.open_experiment_by_id("E2")
        self.assertEqual(self.app.notebook.select(),
                         str(self.app.sample_path_tab))

    def test_save_and_load_round_trip(self):
        self.app.distribution_tab.run_experiment()
        self.assertTrue(self.app.save_to(self.data_file))
        self.assertFalse(self.app.has_unsaved_changes)
        self.assertTrue(self.app.load_from(self.data_file))
        self.assertEqual(self.workspace.experiment_count, 1)

    def test_corrupted_file_keeps_the_current_workspace(self):
        bad = self.folder / "bad.json"
        bad.write_text("{ not json", encoding="utf-8")
        before = self.workspace
        self.assertFalse(self.app.load_from(bad))
        self.assertIs(self.app.workspace, before)

    def test_phase2_file_opens_and_explains_missing_convergence(self):
        self.assertTrue(self.app.load_from(PHASE2_FILE))
        self.app.open_experiment_by_id("E3")
        ax = self.app.monte_carlo_tab.convergence_chart.figure.axes[0]
        texts = " ".join(t.get_text() for t in ax.texts)
        self.assertIn("older MarkovLab version", texts)
        self.assertEqual(len(ax.get_lines()), 0)


if __name__ == "__main__":
    unittest.main()
