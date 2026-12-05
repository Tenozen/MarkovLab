"""End-to-end tests of the menu, using scripted answers instead of a keyboard."""

import shutil
import tempfile
import unittest
from pathlib import Path

from markovlab.cli import MarkovLabCLI
from markovlab.json_store import JsonWorkspaceStore


class ScriptedSession:
    """Feeds prepared answers to the CLI and records everything it prints."""

    def __init__(self, answers):
        self._answers = list(answers)
        self.output = []

    def fake_input(self, prompt):
        self.output.append(prompt)
        if not self._answers:
            raise EOFError        # behaves like the user closing the input
        return self._answers.pop(0)

    def fake_print(self, text=""):
        self.output.append(str(text))

    def text(self):
        return "\n".join(self.output)


class CliTests(unittest.TestCase):

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.path = self.folder / "data.json"

    def tearDown(self):
        shutil.rmtree(self.folder)

    def run_session(self, answers):
        session = ScriptedSession(answers)
        cli = MarkovLabCLI(JsonWorkspaceStore(self.path),
                           input_function=session.fake_input,
                           output_function=session.fake_print)
        cli.run()
        return session.text()

    def test_example_model_distribution_and_save(self):
        text = self.run_session([
            "6",                          # add the weather example
            "8", "", "2", "",             # distribution from Sunny, n = 2
            "s",                          # save
            "q",
        ])
        self.assertIn("Added example model M1", text)
        self.assertIn("0.570000", text)
        self.assertIn("Saved to", text)
        self.assertTrue(self.path.is_file())

    def test_saved_data_is_loaded_next_time(self):
        self.run_session(["6", "9", "", "3", "200", "1", "", "s", "q"])
        text = self.run_session(["10", "q"])
        self.assertIn("Loaded 1 model(s) and 1 experiment(s)", text)
        self.assertIn("Monte Carlo", text)

    def test_create_model_with_a_retry_and_fractions(self):
        text = self.run_session([
            "2", "Coin", "", "Heads, Tails",
            "0.6 0.6",                    # invalid: sums to 1.2 -> retry
            "1/2 1/2",
            "1, 0",
            "3",                          # view it (only one model)
            "q", "n",
        ])
        self.assertIn("Please try again", text)
        self.assertIn("Created model M1", text)
        self.assertIn("Heads", text)

    def test_errors_are_reported_and_the_menu_continues(self):
        text = self.run_session([
            "3",                          # view a model when there is none
            "99",                         # unknown menu option
            "6",
            "7", "Snowy",                 # unknown initial state
            "q", "n",
        ])
        self.assertIn("Error: There are no models yet", text)
        self.assertIn("Unknown option '99'", text)
        self.assertIn("Error: Unknown state 'Snowy'", text)
        self.assertIn("Goodbye.", text)

    def test_corrupted_file_does_not_crash_startup(self):
        self.path.write_text("not json at all", encoding="utf-8")
        text = self.run_session(["1", "q"])
        self.assertIn("is not valid JSON", text)
        self.assertIn("Starting with an empty workspace", text)

    def test_model_in_use_cannot_be_deleted_from_the_menu(self):
        text = self.run_session([
            "6", "8", "", "1", "",        # experiment E1 uses M1
            "5", "y",                     # try to delete M1
            "q", "n",
        ])
        self.assertIn("cannot be deleted because experiments E1", text)


if __name__ == "__main__":
    unittest.main()
