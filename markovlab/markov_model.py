"""The MarkovModel class: one named Markov chain (S, P)."""

import math
from datetime import datetime

from markovlab.exceptions import (InvalidParameterError,
                                  InvalidTransitionMatrixError,
                                  UnknownStateError)
from markovlab.state_space import StateSpace
from markovlab.transition_matrix import TransitionMatrix


class MarkovModel:
    """A finite-state, discrete-time, time-homogeneous Markov chain.

    A model is the pair (S, P): a StateSpace and a TransitionMatrix, plus a
    name and a description chosen by the user.

    OOP notes
    ---------
    * COMPOSITION (Irene Module 13, Employee/Salary example): the model
      *creates* its StateSpace and TransitionMatrix inside ``__init__``
      from plain labels and numbers. Nobody else holds these parts, no
      method returns them, and they disappear together with the model.
    * ABSTRACTION (Module 10): users of this class speak in *labels*
      ("Sunny"); the class translates labels to indices and lets the
      TransitionMatrix do the arithmetic. Callers never see an index.
    * ENCAPSULATION: all attributes are private (leading underscore). Name
      and description are read and changed through properties
      (Module 10, "Decorators and @property"), whose setters validate.
    * Note that the *initial state* is NOT part of a model. The same chain
      can be started from different states, so the initial state belongs
      to each experiment.
    """

    MAX_NAME_LENGTH = 60

    def __init__(self, name, state_labels, transition_rows,
                 description="", model_id=None, created_at=None):
        # --- composition: the model builds and owns its two parts ---
        self._state_space = StateSpace(state_labels)
        self._matrix = TransitionMatrix(transition_rows)
        if self._matrix.size != self._state_space.size:
            raise InvalidTransitionMatrixError(
                "The matrix is " + str(self._matrix.size) + " x "
                + str(self._matrix.size) + " but there are "
                + str(self._state_space.size) + " states.")

        # Assigning through the properties runs their validation.
        self.name = name
        self.description = description

        self._model_id = model_id      # set later by the Workspace if None
        if created_at is None:
            created_at = datetime.now().isoformat(timespec="seconds")
        self._created_at = created_at

    # ------------------------------------------------------------------
    # Identity and descriptive data
    # ------------------------------------------------------------------
    @property
    def model_id(self):
        """Short id such as 'M1' (None until the model joins a Workspace)."""
        return self._model_id

    def assign_id(self, new_id):
        """Give the model its id. Allowed only once.

        Like an account number at a bank (Module 08), the id is handed out
        by the managing object (the Workspace) when the model is added.
        """
        if self._model_id is not None:
            raise InvalidParameterError(
                "Model already has the id " + self._model_id + ".")
        self._model_id = new_id

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, new_name):
        """Setter: runs whenever code writes ``model.name = ...``."""
        if not isinstance(new_name, str) or new_name.strip() == "":
            raise InvalidParameterError("A model name cannot be blank.")
        new_name = new_name.strip()
        if len(new_name) > self.MAX_NAME_LENGTH:
            raise InvalidParameterError(
                "A model name can have at most "
                + str(self.MAX_NAME_LENGTH) + " characters.")
        self._name = new_name

    @property
    def description(self):
        return self._description

    @description.setter
    def description(self, new_description):
        if new_description is None:
            new_description = ""
        self._description = str(new_description).strip()

    @property
    def created_at(self):
        return self._created_at

    # ------------------------------------------------------------------
    # Questions about the states and transitions
    # ------------------------------------------------------------------
    @property
    def state_labels(self):
        """All state labels in matrix order (a tuple)."""
        return self._state_space.labels

    @property
    def number_of_states(self):
        return self._state_space.size

    def has_state(self, label):
        return self._state_space.contains(label)

    def canonical_label(self, label):
        """Stored spelling of a label: 'sunny' -> 'Sunny'."""
        return self._state_space.canonical_label(label)

    def transition_probability(self, from_label, to_label):
        """Return P(next = to_label | current = from_label)."""
        i = self._state_space.index_of(from_label)
        j = self._state_space.index_of(to_label)
        return self._matrix.probability(i, j)

    def transition_row(self, from_label):
        """Return {to_label: probability} for one current state."""
        i = self._state_space.index_of(from_label)
        row = self._matrix.row(i)
        return dict(zip(self.state_labels, row))

    def matrix_rows(self):
        """Return a copy of the matrix as a list of lists (for saving)."""
        return self._matrix.to_lists()

    def transitions(self):
        """Return (from, to, probability) for every positive entry."""
        result = []
        for from_label in self.state_labels:
            for to_label, p in self.transition_row(from_label).items():
                if p > 0.0:
                    result.append((from_label, to_label, p))
        return result

    # ------------------------------------------------------------------
    # Controlled change
    # ------------------------------------------------------------------
    def set_transition_row(self, from_label, probabilities):
        """Replace the row of ``from_label``.

        ``probabilities`` is a list in the same order as ``state_labels``.
        TransitionMatrix.set_row validates before writing, so an invalid
        row leaves the model unchanged.

        Note: inside the application, edits go through
        Workspace.update_transition_row, which first refuses the edit if
        saved experiments use this model.
        """
        i = self._state_space.index_of(from_label)
        self._matrix.set_row(i, probabilities)

    def replace_matrix(self, transition_rows):
        """Replace the WHOLE matrix at once, all or nothing.

        Added in Phase 3 for the GUI's matrix table, where the user edits
        many cells and then presses one button. Changing the rows one by
        one could leave the model half-edited if, say, row 3 were invalid
        after rows 1 and 2 had already been replaced.

        A brand-new TransitionMatrix is built first (its constructor
        validates every row). Only if that succeeds is it swapped in, so
        the model still owns its part (composition) and is never left in
        an invalid state.
        """
        new_matrix = TransitionMatrix(transition_rows)
        if new_matrix.size != self._state_space.size:
            raise InvalidTransitionMatrixError(
                "The matrix must be " + str(self._state_space.size) + " x "
                + str(self._state_space.size) + " for this model's states.")
        self._matrix = new_matrix

    # ------------------------------------------------------------------
    # Mathematics in terms of labels
    # ------------------------------------------------------------------
    def _point_mass(self, initial_state):
        """Row vector e_{x0}: probability 1 on the initial state."""
        start_index = self._state_space.index_of(initial_state)
        vector = [0.0] * self.number_of_states
        vector[start_index] = 1.0
        return vector

    def distributions(self, initial_state, n_steps):
        """THEORETICAL distributions pi_0, ..., pi_n starting from X0.

        Returns a list of n+1 dictionaries {label: probability}. These are
        exact numbers (no randomness): pi_k(j) = P(X_k = j | X_0 = x0).
        """
        vectors = self._matrix.distributions(self._point_mass(initial_state),
                                             n_steps)
        return [dict(zip(self.state_labels, vector)) for vector in vectors]

    def sample_path(self, initial_state, n_steps, random_generator):
        """Generate ONE RANDOM sample path x0, x1, ..., xn (n+1 labels).

        Each step draws the next state from the current state's row of P.
        Two calls with differently seeded generators usually give
        different paths.
        """
        if not isinstance(n_steps, int) or isinstance(n_steps, bool) \
                or n_steps < 0:
            raise InvalidParameterError(
                "The number of steps must be a whole number >= 0.")
        current_index = self._state_space.index_of(initial_state)
        path = [self._state_space.label_of(current_index)]
        for step in range(n_steps):
            current_index = self._matrix.sample_next_state(current_index,
                                                           random_generator)
            path.append(self._state_space.label_of(current_index))
        return path

    def path_probability(self, path):
        """Probability of that EXACT path, given its first state:

            P(X1 = x1, ..., Xn = xn | X0 = x0) = p(x0,x1) * ... * p(x_{n-1},x_n)

        This is a number about one particular path. It is NOT the
        probability of ending in x_n (that is pi_n(x_n), which adds up the
        probabilities of all paths that end in x_n).
        """
        probability = 1.0
        for from_label, to_label in self._consecutive_pairs(path):
            probability *= self.transition_probability(from_label, to_label)
        return probability

    def path_log_probability(self, path):
        """Natural log of path_probability, computed as a sum of logs.

        Long paths have tiny probabilities (0.3**1000 is about 1e-523,
        which a float rounds to 0.0); the log stays accurate.
        Returns -inf when the path uses a zero-probability transition.
        """
        total = 0.0
        for from_label, to_label in self._consecutive_pairs(path):
            p = self.transition_probability(from_label, to_label)
            if p == 0.0:
                return -math.inf
            total += math.log(p)
        return total

    def _consecutive_pairs(self, path):
        labels = list(path)
        if len(labels) == 0:
            raise UnknownStateError("A path must contain at least one state.")
        for label in labels:
            self._state_space.index_of(label)    # raises if unknown
        return list(zip(labels[:-1], labels[1:]))

    # ------------------------------------------------------------------
    # Conversion for saving (no file handling here - see json_store.py)
    # ------------------------------------------------------------------
    def to_dict(self):
        """Return the model as plain Python data (dicts, lists, strings)."""
        return {
            "model_id": self._model_id,
            "name": self._name,
            "description": self._description,
            "created_at": self._created_at,
            "states": list(self.state_labels),
            "matrix": self.matrix_rows(),
        }

    def __str__(self):
        """Readable text block used when the menu prints a model."""
        width = max(8, max(len(label) for label in self.state_labels) + 2)
        header = " " * width + "".join(
            label.rjust(width) for label in self.state_labels)
        shown_id = self._model_id if self._model_id is not None else "(no id)"
        lines = [shown_id + "  " + self._name]
        if self._description:
            lines.append("  " + self._description)
        lines.append("  States: " + str(self._state_space))
        lines.append("  Transition matrix (row = from, column = to):")
        lines.append("  " + header)
        for label, row in zip(self.state_labels, self.matrix_rows()):
            cells = "".join("{:.4f}".format(p).rjust(width) for p in row)
            lines.append("  " + label.rjust(width) + cells)
        return "\n".join(lines)
