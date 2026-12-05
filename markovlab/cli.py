"""The MarkovLabCLI class: the text menu of the application."""

from markovlab.examples import build_weather_model
from markovlab.exceptions import (InvalidParameterError, MarkovLabError,
                                  NotFoundError, StorageError)
from markovlab.experiments import (DistributionExperiment,
                                   MonteCarloExperiment,
                                   SamplePathExperiment)
from markovlab.json_store import JsonWorkspaceStore
from markovlab.markov_model import MarkovModel
from markovlab.number_parsing import parse_number_list, parse_whole_number
from markovlab.state_space import StateSpace
from markovlab.workspace import Workspace

MENU = """
================ MarkovLab ================
 Models
   1  List models
   2  Create a model
   3  View a model
   4  Edit a model (rename / change a row)
   5  Delete a model
   6  Add the example weather model
 Experiments
   7  Sample path  - one random path and its probability
   8  Distribution - exact pi_0 ... pi_n
   9  Monte Carlo  - many random runs vs theory
  10  List experiments
  11  View an experiment
  12  Delete an experiment
 Data
  13  Workspace summary
   s  Save        l  Load from a file        q  Quit
==========================================="""


class MarkovLabCLI:
    """Menu-driven user interface.

    This is the ONLY class that calls input() and print(). The model and
    experiment classes never talk to the user, which is why they can be
    unit-tested without typing anything (compare Irene Module 08, where
    the main code handles the menu and the Bank handles the accounts).

    OOP notes
    ---------
    * EXCEPTION HANDLING (Module 09, "Main Code that Handles Exceptions"):
      ``run`` wraps every menu action in ``try`` and catches
      ``MarkovLabError``. Whatever goes wrong inside a model, experiment or
      file, the user sees a message and the menu continues.
    * POLYMORPHISM: running and showing an experiment uses the same calls
      (``run()``, ``summary_lines()``) whatever its class.
    * The input and output functions are passed in (default: the built-in
      input and print). Tests pass in fake functions to "type" answers.
    """

    def __init__(self, store, input_function=input, output_function=print):
        self._workspace = Workspace()
        self._store = store
        self._input = input_function
        self._output = output_function
        self._unsaved_changes = False
        # Menu choice -> method to call. A dictionary keeps the main loop
        # short; each method handles one menu item.
        self._actions = {
            "1": self.list_models,
            "2": self.create_model,
            "3": self.view_model,
            "4": self.edit_model,
            "5": self.delete_model,
            "6": self.add_example_model,
            "7": self.run_sample_path,
            "8": self.run_distribution,
            "9": self.run_monte_carlo,
            "10": self.list_experiments,
            "11": self.view_experiment,
            "12": self.delete_experiment,
            "13": self.show_summary,
            "s": self.save,
            "l": self.load_from_file,
        }

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self):
        self._say("Welcome to MarkovLab.")
        self._load_at_startup()
        while True:
            self._say(MENU)
            status = "Data file: " + str(self._store.file_path)
            if self._unsaved_changes:
                status += "   (unsaved changes)"
            self._say(status)
            try:
                choice = self._ask("Choose an option: ").lower()
            except EOFError:
                self._say("\nInput ended. Goodbye.")
                return
            if choice == "q":
                if self._confirm_quit():
                    self._say("Goodbye.")
                    return
                continue
            action = self._actions.get(choice)
            if action is None:
                self._say("Unknown option '" + choice + "'. Please try again.")
                continue
            try:
                action()
            except MarkovLabError as error:
                # Every MarkovLab error is reported here; the program
                # keeps running (Module 09).
                self._say("Error: " + str(error))
            except EOFError:
                self._say("\nInput ended. Goodbye.")
                return

    def _load_at_startup(self):
        if not self._store.exists():
            self._say("No data file yet at " + str(self._store.file_path)
                      + ". Starting with an empty workspace.")
            self._say("Tip: choose 6 to add an example weather model.")
            return
        try:
            self._workspace = self._store.load()
            self._say("Loaded " + str(self._workspace.model_count)
                      + " model(s) and " + str(self._workspace.experiment_count)
                      + " experiment(s) from " + str(self._store.file_path)
                      + ".")
        except StorageError as error:
            self._say("Error: " + str(error))
            self._say("Starting with an empty workspace. Saving will "
                      "overwrite that file.")

    def _confirm_quit(self):
        if not self._unsaved_changes:
            return True
        answer = self._ask("Save changes before quitting? (y = save, "
                           "n = discard, c = cancel): ").lower()
        if answer == "c":
            return False
        if answer == "y":
            try:
                self.save()
            except MarkovLabError as error:
                self._say("Error: " + str(error))
                return False
        return True

    # ------------------------------------------------------------------
    # Model actions
    # ------------------------------------------------------------------
    def list_models(self):
        models = self._workspace.list_models()
        if not models:
            self._say("No models yet. Choose 2 to create one or 6 for the example.")
            return
        for model in models:
            used_by = len(self._workspace.experiments_for_model(model.model_id))
            self._say("  " + model.model_id + "  " + model.name + "  states: "
                      + ", ".join(model.state_labels)
                      + "  (" + str(used_by) + " experiment(s))")

    def create_model(self):
        name = self._ask("Model name: ")
        description = self._ask("Short description (optional): ")
        text = self._ask("State labels separated by commas "
                         "(e.g. Sunny, Cloudy, Rainy): ")
        # Constructing a StateSpace checks the labels straight away, so
        # the user does not type a whole matrix for invalid states.
        labels = list(StateSpace(text.split(",")).labels)

        # Start from the identity matrix (always valid), then replace each
        # row. set_transition_row validates every row before storing it,
        # so the user can retype just the row that was wrong.
        size = len(labels)
        identity = [[1.0 if i == j else 0.0 for j in range(size)]
                    for i in range(size)]
        model = MarkovModel(name, labels, identity, description)

        self._say("Enter each row: the probabilities of moving FROM that "
                  "state TO " + ", ".join(labels) + " (in this order).")
        self._say("Separate numbers with spaces or commas; fractions such "
                  "as 1/3 are allowed. Each row must sum to 1.")
        for label in labels:
            self._ask_row_until_valid(model, label)

        new_id = self._workspace.add_model(model)
        self._unsaved_changes = True
        self._say("Created model " + new_id + ".")
        self._say(str(model))

    def _ask_row_until_valid(self, model, label, attempts=3):
        """Ask for one row, retrying a few times if it is invalid."""
        for attempt in range(attempts):
            try:
                values = self._ask_numbers("  Row " + label + ": ",
                                           model.number_of_states)
                model.set_transition_row(label, values)
                return
            except MarkovLabError as error:
                self._say("  " + str(error) + " Please try again.")
        raise InvalidParameterError("Too many invalid rows; model not created.")

    def view_model(self):
        model = self._choose_model()
        self._say(str(model))
        self._say("  Created: " + str(model.created_at))

    def edit_model(self):
        model = self._choose_model()
        choice = self._ask("r = rename, c = change a row: ").lower()
        if choice == "r":
            new_name = self._ask("New name: ")
            self._workspace.rename_model(model.model_id, new_name)
            self._say("Renamed to '" + model.name + "'.")
        elif choice == "c":
            self._workspace.check_model_editable(model.model_id)
            label = self._choose_state(model, "Change the row of state")
            values = self._ask_numbers(
                "New probabilities to " + ", ".join(model.state_labels) + ": ",
                model.number_of_states)
            self._workspace.update_transition_row(model.model_id, label, values)
            self._say("Row updated.")
            self._say(str(model))
        else:
            raise InvalidParameterError("Please type r or c.")
        self._unsaved_changes = True

    def delete_model(self):
        model = self._choose_model()
        if self._ask("Delete model " + model.model_id + " '" + model.name
                     + "'? (y/n): ").lower() == "y":
            self._workspace.remove_model(model.model_id)
            self._unsaved_changes = True
            self._say("Model deleted.")

    def add_example_model(self):
        name = "Weather"
        number = 2
        existing = [m.name.lower() for m in self._workspace.list_models()]
        while name.lower() in existing:
            name = "Weather " + str(number)
            number += 1
        model = build_weather_model(name)
        new_id = self._workspace.add_model(model)
        self._unsaved_changes = True
        self._say("Added example model " + new_id + ":")
        self._say(str(model))

    # ------------------------------------------------------------------
    # Experiment actions
    # ------------------------------------------------------------------
    def run_sample_path(self):
        model = self._choose_model()
        initial_state = self._choose_state(model, "Initial state X0")
        n_steps = self._ask_int("Number of steps n", default=10)
        seed = self._ask_optional_int("Seed (blank = random)")
        title = self._ask("Title (optional): ")
        experiment = SamplePathExperiment(model, initial_state, n_steps,
                                          seed=seed, title=title)
        self._run_and_store(experiment)

    def run_distribution(self):
        model = self._choose_model()
        initial_state = self._choose_state(model, "Initial state X0")
        n_steps = self._ask_int("Number of steps n", default=10)
        title = self._ask("Title (optional): ")
        experiment = DistributionExperiment(model, initial_state, n_steps,
                                            title=title)
        self._run_and_store(experiment)

    def run_monte_carlo(self):
        model = self._choose_model()
        initial_state = self._choose_state(model, "Initial state X0")
        n_steps = self._ask_int("Number of steps n", default=10)
        replicates = self._ask_int("Number of runs R", default=1000)
        seed = self._ask_optional_int("Seed (blank = random)")
        title = self._ask("Title (optional): ")
        experiment = MonteCarloExperiment(model, initial_state, n_steps,
                                          replicates, seed=seed, title=title)
        self._run_and_store(experiment)

    def _run_and_store(self, experiment):
        """Same steps for every experiment type (polymorphism)."""
        experiment.run()                       # may raise; then nothing is stored
        new_id = self._workspace.add_experiment(experiment)
        self._unsaved_changes = True
        self._say("Experiment " + new_id + " finished.")
        for line in experiment.summary_lines():
            self._say(line)

    def list_experiments(self):
        experiments = self._workspace.list_experiments()
        if not experiments:
            self._say("No experiments yet (options 7, 8, 9).")
            return
        for experiment in experiments:
            self._say("  " + experiment.describe())

    def view_experiment(self):
        experiment = self._choose_experiment()
        self._say(experiment.describe())
        self._say("Created " + str(experiment.created_at) + ", run "
                  + str(experiment.ran_at))
        for line in experiment.summary_lines():
            self._say(line)

    def delete_experiment(self):
        experiment = self._choose_experiment()
        if self._ask("Delete experiment " + experiment.experiment_id
                     + "? (y/n): ").lower() == "y":
            self._workspace.remove_experiment(experiment.experiment_id)
            self._unsaved_changes = True
            self._say("Experiment deleted.")

    # ------------------------------------------------------------------
    # Data actions
    # ------------------------------------------------------------------
    def show_summary(self):
        for line in self._workspace.summary_lines():
            self._say(line)

    def save(self):
        self._store.save(self._workspace)
        self._unsaved_changes = False
        self._say("Saved to " + str(self._store.file_path) + ".")

    def load_from_file(self):
        if self._unsaved_changes and self._ask(
                "Unsaved changes will be lost. Continue? (y/n): ").lower() != "y":
            return
        path = self._ask("File to load [" + str(self._store.file_path) + "]: ")
        store = JsonWorkspaceStore(path) if path else self._store
        workspace = store.load()     # raises StorageError if anything is wrong
        # Only after a successful load do we replace the current workspace.
        self._workspace = workspace
        self._store = store
        self._unsaved_changes = False
        self._say("Loaded " + str(workspace.model_count) + " model(s) and "
                  + str(workspace.experiment_count) + " experiment(s).")

    # ------------------------------------------------------------------
    # Input helpers
    # ------------------------------------------------------------------
    def _say(self, text):
        self._output(text)

    def _ask(self, prompt):
        return self._input(prompt).strip()

    def _ask_int(self, label, default):
        text = self._ask(label + " [" + str(default) + "]: ")
        if text == "":
            return default
        return parse_whole_number(text, label)      # shared with the GUI

    def _ask_optional_int(self, label):
        return parse_whole_number(self._ask(label + ": "), label,
                                  allow_blank=True)

    def _ask_numbers(self, prompt, count):
        """Read ``count`` numbers; '0.5', '1/3' and '.25' are accepted.

        The actual parsing lives in number_parsing.py, shared with the GUI.
        """
        return parse_number_list(self._ask(prompt), count)

    def _choose_model(self):
        models = self._workspace.list_models()
        if not models:
            raise NotFoundError("There are no models yet. Choose 2 or 6 first.")
        if len(models) == 1:
            self._say("Using model " + models[0].model_id + " '"
                      + models[0].name + "'.")
            return models[0]
        self.list_models()
        return self._workspace.get_model(self._ask("Model id (e.g. M1): "))

    def _choose_state(self, model, label):
        default = model.state_labels[0]
        text = self._ask(label + " (" + ", ".join(model.state_labels)
                         + ") [" + default + "]: ")
        if text == "":
            return default
        return model.canonical_label(text)    # raises UnknownStateError

    def _choose_experiment(self):
        if self._workspace.experiment_count == 0:
            raise NotFoundError("There are no experiments yet.")
        self.list_experiments()
        return self._workspace.get_experiment(
            self._ask("Experiment id (e.g. E1): "))
