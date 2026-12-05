"""The Workspace class: an object manager for models and experiments."""

from markovlab.exceptions import (InvalidParameterError, ModelInUseError,
                                  NotFoundError)
from markovlab.markov_model import MarkovModel


class Workspace:
    """Keeps every MarkovModel and Experiment of one session.

    OOP notes
    ---------
    * OBJECT MANAGER (Irene Module 08, Kalb ch. 4: the Bank that manages
      Account objects; Kalb ch. 17 calls this a design pattern). The menu
      talks to the Workspace; the Workspace finds the right object and
      calls its methods.
    * Objects are kept in DICTIONARIES keyed by id ('M1', 'E3'), not in
      lists, so deleting one object never changes another object's id
      (Module 08, "Multiple Objects with Unique Identifiers").
    * AGGREGATION (Module 13): models and experiments are created
      elsewhere (by the menu, by the JSON store, by a test) and then
      *added* here. They can exist without a workspace - a unit test can
      build a MarkovModel on its own. The workspace holds them; it does
      not build them.
    * The workspace enforces rules that involve several objects - the
      job a foreign-key constraint does in a database:
        - an experiment may only refer to a model in this workspace;
        - a model that experiments refer to cannot be edited or deleted
          (its saved results would no longer match it).
    """

    def __init__(self):
        self._models = {}            # id -> MarkovModel
        self._experiments = {}       # id -> Experiment
        self._next_model_number = 1
        self._next_experiment_number = 1

    # ------------------------------------------------------------------
    # Models
    # ------------------------------------------------------------------
    def add_model(self, model):
        """Add a model and give it an id ('M1', 'M2', ...) if it has none.

        Returns the model's id.
        """
        for other in self._models.values():
            if other.name.lower() == model.name.lower():
                raise InvalidParameterError(
                    "A model named '" + model.name + "' already exists.")
        if model.model_id is None:
            model.assign_id("M" + str(self._next_model_number))
        elif model.model_id in self._models:
            raise InvalidParameterError(
                "Duplicate model id " + model.model_id + ".")
        self._models[model.model_id] = model
        self._next_model_number = max(
            self._next_model_number,
            self._number_from_id(model.model_id, "M") + 1)
        return model.model_id

    def get_model(self, model_id):
        key = self._normalise_id(model_id)
        if key not in self._models:
            raise NotFoundError("There is no model with id '"
                                + str(model_id) + "'.")
        return self._models[key]

    def list_models(self):
        """All models, ordered by id number (M1, M2, ..., M10)."""
        return sorted(self._models.values(),
                      key=lambda m: self._number_from_id(m.model_id, "M"))

    def rename_model(self, model_id, new_name):
        model = self.get_model(model_id)
        if not isinstance(new_name, str):
            raise InvalidParameterError("A model name must be text.")
        for other in self._models.values():
            if other is not model and other.name.lower() == new_name.strip().lower():
                raise InvalidParameterError(
                    "A model named '" + new_name.strip() + "' already exists.")
        model.name = new_name          # the property setter validates

    def check_model_editable(self, model_id):
        """Raise ModelInUseError if experiments use the model.

        The menu calls this before asking for new numbers, so the user is
        told immediately instead of after typing a whole row.
        """
        self._refuse_if_in_use(self.get_model(model_id), "edited")

    def update_transition_row(self, model_id, from_label, probabilities):
        """Replace one row of a model's matrix, unless experiments use it."""
        model = self.get_model(model_id)
        self._refuse_if_in_use(model, "edited")
        model.set_transition_row(from_label, probabilities)

    def update_transition_matrix(self, model_id, transition_rows):
        """Replace a model's whole matrix (all or nothing), unless in use."""
        model = self.get_model(model_id)
        self._refuse_if_in_use(model, "edited")
        model.replace_matrix(transition_rows)

    def duplicate_model(self, model_id, new_name):
        """Add a copy of a model under a new name and return the new id.

        This is the way to 'edit' a model that experiments already use:
        the original (and its saved results) stays untouched.
        """
        original = self.get_model(model_id)
        copy = MarkovModel(new_name, original.state_labels,
                           original.matrix_rows(), original.description)
        return self.add_model(copy)

    def is_model_in_use(self, model_id):
        """True if at least one experiment refers to the model."""
        return len(self.experiments_for_model(model_id)) > 0

    def remove_model(self, model_id):
        """Delete a model, unless experiments still refer to it."""
        model = self.get_model(model_id)
        self._refuse_if_in_use(model, "deleted")
        del self._models[model.model_id]

    def experiments_for_model(self, model_id):
        model = self.get_model(model_id)
        return [e for e in self.list_experiments() if e.model is model]

    def _refuse_if_in_use(self, model, action):
        users = [e.experiment_id for e in self._experiments.values()
                 if e.model is model]
        if users:
            raise ModelInUseError(
                "Model " + model.model_id + " cannot be " + action
                + " because experiments " + ", ".join(sorted(users))
                + " use it. Delete those experiments first, or create a "
                "new model.")

    # ------------------------------------------------------------------
    # Experiments
    # ------------------------------------------------------------------
    def add_experiment(self, experiment):
        """Add a finished experiment and give it an id ('E1', 'E2', ...)."""
        if not experiment.is_completed:
            raise InvalidParameterError(
                "Only experiments that have been run can be added.")
        if self._models.get(experiment.model_id) is not experiment.model:
            raise InvalidParameterError(
                "The experiment's model is not in this workspace.")
        if experiment.experiment_id is None:
            experiment.assign_id("E" + str(self._next_experiment_number))
        elif experiment.experiment_id in self._experiments:
            raise InvalidParameterError(
                "Duplicate experiment id " + experiment.experiment_id + ".")
        self._experiments[experiment.experiment_id] = experiment
        self._next_experiment_number = max(
            self._next_experiment_number,
            self._number_from_id(experiment.experiment_id, "E") + 1)
        return experiment.experiment_id

    def get_experiment(self, experiment_id):
        key = self._normalise_id(experiment_id)
        if key not in self._experiments:
            raise NotFoundError("There is no experiment with id '"
                                + str(experiment_id) + "'.")
        return self._experiments[key]

    def list_experiments(self):
        return sorted(self._experiments.values(),
                      key=lambda e: self._number_from_id(e.experiment_id, "E"))

    def remove_experiment(self, experiment_id):
        experiment = self.get_experiment(experiment_id)
        del self._experiments[experiment.experiment_id]

    # ------------------------------------------------------------------
    # Report (our replacement for an SQL "GROUP BY" query)
    # ------------------------------------------------------------------
    def summary_lines(self):
        """Count experiments of each kind for every model."""
        lines = ["Workspace: " + str(len(self._models)) + " model(s), "
                 + str(len(self._experiments)) + " experiment(s)"]
        for model in self.list_models():
            counts = {}
            for experiment in self.experiments_for_model(model.model_id):
                name = experiment.DISPLAY_NAME
                counts[name] = counts.get(name, 0) + 1
            if counts:
                detail = ", ".join(name + ": " + str(count)
                                   for name, count in sorted(counts.items()))
            else:
                detail = "no experiments"
            lines.append("  " + model.model_id + "  " + model.name + " ("
                         + str(model.number_of_states) + " states) - " + detail)
        return lines

    @property
    def model_count(self):
        return len(self._models)

    @property
    def experiment_count(self):
        return len(self._experiments)

    # ------------------------------------------------------------------
    # Small private helpers
    # ------------------------------------------------------------------
    def _normalise_id(self, some_id):
        """Accept 'm1', ' M1 ' and 'M1' as the same id."""
        return str(some_id).strip().upper()

    def _number_from_id(self, some_id, prefix):
        """'M12' -> 12. Ids in another format sort first (return 0)."""
        text = str(some_id)
        if text.startswith(prefix) and text[len(prefix):].isdigit():
            return int(text[len(prefix):])
        return 0
