"""Experiments: computations that are run on a MarkovModel and kept.

This module contains one abstract base class and three subclasses:

    Experiment                 (abstract - cannot be created directly)
    |-- SamplePathExperiment   one random path + the probability of that path
    |-- DistributionExperiment exact distributions pi_0, ..., pi_n
    |-- MonteCarloExperiment   R random runs, empirical vs theoretical

OOP notes
---------
* INHERITANCE (Irene Modules 12-13, Kalb ch. 10): every experiment has a
  model, an initial state X0, a number of steps n, an id, a title and time
  stamps. This shared data and the shared ``run()`` logic are written once,
  in the base class. Each subclass adds only what is different.
* ABSTRACT CLASS (Kalb ch. 10, "Abstract Classes and Methods"): Experiment
  inherits from ``ABC`` and marks some methods with ``@abstractmethod``.
  Python then refuses ``Experiment(...)``: a "generic experiment" has
  nothing to compute. Every subclass MUST provide those methods.
* POLYMORPHISM (Module 11): the menu and the JSON store call the same
  methods (``run``, ``summary_lines``, ``to_dict``) on any experiment and
  get type-specific behaviour, without ``if`` tests on the type.
* DESIGN PATTERN - TEMPLATE METHOD: ``run()`` is written once in the base
  class and fixes the order of steps
      1. refuse if already run
      2. check the common parameters      (base class)
      3. check the extra parameters       (hook, subclass may override)
      4. compute                          (abstract, subclass must write)
      5. record the time it ran           (base class)
  so no subclass can forget the validation.
* ASSOCIATION (Module 13): an experiment stores a reference to the model
  it runs on and *uses* the model's methods, but does not own it. Deleting
  an experiment does not affect the model.
"""

import math
import random
from abc import ABC, abstractmethod
from datetime import datetime

from markovlab.exceptions import (ExperimentStateError,
                                  InvalidParameterError,
                                  UnknownStateError)


def format_probability(p):
    """Show a probability readably: 0.570000, or 4.5158e-05 when tiny."""
    if p == 0.0:
        return "0"
    if p < 1e-4:
        return "{:.4e}".format(p)
    return "{:.6f}".format(p)


def _is_whole_number(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _new_seed():
    """A fresh random seed, stored so that the run can be repeated."""
    return random.randrange(1, 1_000_000_000)


def checkpoint_schedule(replicates, max_points=150):
    """Run numbers r at which a Monte Carlo experiment records its counts.

    For up to ``max_points`` runs every r is recorded. For more runs the
    checkpoints are spread geometrically (1, 2, 3, 5, 8, ..., R), so the
    convergence graph has detail where the frequencies still move a lot
    (small r) without storing R separate entries. The last checkpoint is
    always R itself.
    """
    if replicates <= max_points:
        return list(range(1, replicates + 1))
    points = set()
    for k in range(max_points):
        r = round(replicates ** (k / (max_points - 1)))
        points.add(min(replicates, max(1, r)))
    points.add(replicates)
    return sorted(points)


class Experiment(ABC):
    """Abstract base class for one saved computation on one model."""

    KIND = "experiment"            # overridden by every subclass
    DISPLAY_NAME = "Experiment"    # overridden by every subclass
    MAX_STEPS = 10_000

    def __init__(self, model, initial_state, n_steps, title="",
                 experiment_id=None, created_at=None):
        # ASSOCIATION: we keep a reference to a model that someone else
        # created; we never copy or delete it.
        self._model = model
        self._initial_state = initial_state
        self._n_steps = n_steps
        self._title = str(title).strip() if title else ""
        self._experiment_id = experiment_id
        if created_at is None:
            created_at = datetime.now().isoformat(timespec="seconds")
        self._created_at = created_at
        self._ran_at = None            # None means "not run yet"
        self._progress_callback = None  # optional, see set_progress_callback

    # ------------------------------------------------------------------
    # Read-only properties shared by all experiments
    # ------------------------------------------------------------------
    @property
    def experiment_id(self):
        return self._experiment_id

    def assign_id(self, new_id):
        """Give the experiment its id (done once, by the Workspace)."""
        if self._experiment_id is not None:
            raise InvalidParameterError(
                "Experiment already has the id " + self._experiment_id + ".")
        self._experiment_id = new_id

    @property
    def model(self):
        return self._model

    @property
    def model_id(self):
        return self._model.model_id

    @property
    def initial_state(self):
        return self._initial_state

    @property
    def n_steps(self):
        return self._n_steps

    @property
    def title(self):
        return self._title

    @property
    def created_at(self):
        return self._created_at

    @property
    def ran_at(self):
        return self._ran_at

    @property
    def is_completed(self):
        return self._ran_at is not None

    def set_progress_callback(self, callback):
        """Register a function to be told how far a long run has got.

        ``callback(done, total)`` is called from time to time during
        ``run()`` (only MonteCarloExperiment uses it so far). The
        experiment does not know what the callback does - the GUI uses it
        to move a progress bar and keep its window responsive. Passing
        None removes the callback. Added in Phase 3.
        """
        self._progress_callback = callback

    def _report_progress(self, done, total):
        if self._progress_callback is not None:
            self._progress_callback(done, total)

    # ------------------------------------------------------------------
    # TEMPLATE METHOD
    # ------------------------------------------------------------------
    def run(self):
        """Validate the parameters, compute the result, record the time.

        Subclasses do not override run(); they fill in the steps it calls.
        If a check fails, an exception is raised before any result is
        stored, so the experiment stays "not run".
        """
        if self.is_completed:
            raise ExperimentStateError(
                "This experiment has already been run. Create a new one "
                "to run again.")
        self._check_common_parameters()
        self._check_extra_parameters()
        self._compute()
        self._ran_at = datetime.now().isoformat(timespec="seconds")

    def _check_common_parameters(self):
        """Step 2: rules that hold for every kind of experiment."""
        if not _is_whole_number(self._n_steps) or self._n_steps < 0 \
                or self._n_steps > self.MAX_STEPS:
            raise InvalidParameterError(
                "The number of steps n must be a whole number from 0 to "
                + str(self.MAX_STEPS) + ".")
        if not self._model.has_state(self._initial_state):
            raise UnknownStateError(
                "The initial state '" + str(self._initial_state)
                + "' is not a state of model " + self._model.name + ".")
        # Store the official spelling, e.g. 'sunny' -> 'Sunny'.
        self._initial_state = self._model.canonical_label(self._initial_state)

    def _check_extra_parameters(self):
        """Step 3 (a 'hook'): subclasses with extra parameters override it.

        The base version does nothing, so subclasses without extra
        parameters (DistributionExperiment) need not mention it.
        """
        pass

    @abstractmethod
    def _compute(self):
        """Step 4: do the actual work and store the result."""
        raise NotImplementedError

    # ------------------------------------------------------------------
    # Showing results (polymorphic)
    # ------------------------------------------------------------------
    def describe(self):
        """One line for lists, e.g. 'E2  Distribution  M1 Weather  X0=Sunny n=5'."""
        parts = [str(self._experiment_id), self.DISPLAY_NAME,
                 str(self.model_id) + " " + self._model.name,
                 "X0=" + str(self._initial_state), "n=" + str(self._n_steps)]
        for key, value in self._extra_parameters_to_dict().items():
            parts.append(key + "=" + str(value))
        if self._title:
            parts.append('"' + self._title + '"')
        return "  ".join(parts)

    def parameter_summary(self):
        """Short settings text, e.g. 'X0=Sunny, n=10, replicates=1000, seed=7'.

        Works for every subclass because each one reports its own extra
        parameters through _extra_parameters_to_dict (polymorphism).
        """
        parts = ["X0=" + str(self._initial_state), "n=" + str(self._n_steps)]
        for key, value in self._extra_parameters_to_dict().items():
            parts.append(key + "=" + str(value))
        return ", ".join(parts)

    @abstractmethod
    def summary_lines(self):
        """Return the result as a list of printable text lines."""
        raise NotImplementedError

    def _require_completed(self):
        if not self.is_completed:
            raise ExperimentStateError("The experiment has not been run yet.")

    # ------------------------------------------------------------------
    # Conversion for saving and loading (used by JsonWorkspaceStore)
    # ------------------------------------------------------------------
    def to_dict(self):
        """Plain-data form of the experiment, common part + subclass part.

        The "parameters" keys are exactly the constructor's argument names,
        so the store can rebuild the object with  Class(model, **parameters).
        """
        self._require_completed()
        parameters = {"initial_state": self._initial_state,
                      "n_steps": self._n_steps}
        parameters.update(self._extra_parameters_to_dict())
        return {
            "experiment_id": self._experiment_id,
            "kind": self.KIND,
            "model_id": self.model_id,
            "title": self._title,
            "created_at": self._created_at,
            "ran_at": self._ran_at,
            "parameters": parameters,
            "result": self._result_to_dict(),
        }

    def restore(self, result_data, ran_at):
        """Put a saved result back into a freshly constructed experiment.

        Also a small template method: the base class checks the common
        parameters again, the subclass checks and restores its own result.
        """
        if self.is_completed:
            raise ExperimentStateError("This experiment already has a result.")
        self._check_common_parameters()
        self._check_extra_parameters()
        self._restore_result(result_data)
        self._ran_at = ran_at

    def _extra_parameters_to_dict(self):
        """Extra parameters of a subclass (none by default)."""
        return {}

    @abstractmethod
    def _result_to_dict(self):
        raise NotImplementedError

    @abstractmethod
    def _restore_result(self, result_data):
        raise NotImplementedError


# ======================================================================
class SamplePathExperiment(Experiment):
    """Simulate ONE random path X0, X1, ..., Xn and report its probability.

    Result:
        path             - the n+1 visited states (random)
        probability      - P(X1=x1, ..., Xn=xn | X0=x0) of THIS path (a number)
        log_probability  - natural log of that number (safe for long paths)
    """

    KIND = "sample_path"
    DISPLAY_NAME = "Sample path"

    def __init__(self, model, initial_state, n_steps, seed=None, title="",
                 experiment_id=None, created_at=None):
        # super() runs the base-class __init__ (Kalb ch. 10, Module 13).
        super().__init__(model, initial_state, n_steps, title,
                         experiment_id, created_at)
        self._seed = seed if seed is not None else _new_seed()
        self._path = None
        self._probability = None
        self._log_probability = None

    def _check_extra_parameters(self):
        if not _is_whole_number(self._seed):
            raise InvalidParameterError("The seed must be a whole number.")

    def _compute(self):
        generator = random.Random(self._seed)   # private, seeded generator
        self._path = self._model.sample_path(self._initial_state,
                                             self._n_steps, generator)
        self._probability = self._model.path_probability(self._path)
        self._log_probability = self._model.path_log_probability(self._path)

    @property
    def seed(self):
        return self._seed

    @property
    def path(self):
        self._require_completed()
        return tuple(self._path)

    @property
    def probability(self):
        self._require_completed()
        return self._probability

    @property
    def log_probability(self):
        self._require_completed()
        return self._log_probability

    def summary_lines(self):
        self._require_completed()
        lines = ["Sample path (random), " + str(self._n_steps)
                 + " steps, seed " + str(self._seed) + ":"]
        # Print at most 6 states per line so long paths stay readable.
        for start in range(0, len(self._path), 6):
            chunk = " -> ".join(self._path[start:start + 6])
            prefix = "  " if start == 0 else "  -> "
            lines.append(prefix + chunk)
        lines.append("Probability of this exact path, given X0 = "
                     + self._initial_state + ":")
        lines.append("  P = " + format_probability(self._probability)
                     + "    ln P = " + "{:.4f}".format(self._log_probability))
        lines.append("  (This is NOT the probability of ending in "
                     + self._path[-1] + "; see a distribution experiment.)")
        return lines

    def _extra_parameters_to_dict(self):
        return {"seed": self._seed}

    def _result_to_dict(self):
        return {"path": list(self._path),
                "probability": self._probability,
                "log_probability": self._log_probability}

    def _restore_result(self, result_data):
        path = list(result_data["path"])
        if len(path) != self._n_steps + 1:
            raise InvalidParameterError(
                "Saved path has the wrong length for n = "
                + str(self._n_steps) + ".")
        path = [self._model.canonical_label(label) for label in path]
        if path[0] != self._initial_state:
            raise InvalidParameterError(
                "Saved path does not start in the initial state.")
        # The probabilities are recomputed from the model rather than
        # trusted from the file, so they always agree with the matrix.
        probability = self._model.path_probability(path)
        if probability == 0.0:
            raise InvalidParameterError(
                "Saved path uses a transition with probability 0.")
        self._path = path
        self._probability = probability
        self._log_probability = self._model.path_log_probability(path)


# ======================================================================
class DistributionExperiment(Experiment):
    """Compute the THEORETICAL distributions pi_0, ..., pi_n exactly.

    pi_k(j) = P(X_k = j | X_0 = x0). No randomness is involved, so there
    is no seed and repeated runs always give the same numbers.
    """

    KIND = "distribution"
    DISPLAY_NAME = "Distribution"
    TABLE_HEAD_ROWS = 11      # rows shown at the top of a long table
    TABLE_TAIL_ROWS = 5       # rows shown at the bottom of a long table

    def __init__(self, model, initial_state, n_steps, title="",
                 experiment_id=None, created_at=None):
        super().__init__(model, initial_state, n_steps, title,
                         experiment_id, created_at)
        self._distributions = None

    # No _check_extra_parameters here: the base-class hook (does nothing)
    # is inherited unchanged.

    def _compute(self):
        self._distributions = self._model.distributions(self._initial_state,
                                                        self._n_steps)

    def distribution_at(self, step):
        """Return pi_step as {label: probability}."""
        self._require_completed()
        if not _is_whole_number(step) or step < 0 or step > self._n_steps:
            raise InvalidParameterError(
                "Step must be between 0 and " + str(self._n_steps) + ".")
        return dict(self._distributions[step])

    def summary_lines(self, show_all=False):
        self._require_completed()
        labels = self._model.state_labels
        width = max(10, max(len(label) for label in labels) + 2)
        lines = ["Theoretical distributions pi_k = pi_0 P^k  (X0 = "
                 + self._initial_state + ", exact, no randomness):",
                 "  " + "k".rjust(6) + "".join(l.rjust(width) for l in labels)]
        steps = list(range(self._n_steps + 1))
        long_table = len(steps) > self.TABLE_HEAD_ROWS + self.TABLE_TAIL_ROWS
        if long_table and not show_all:
            shown = steps[:self.TABLE_HEAD_ROWS] + [None] \
                + steps[-self.TABLE_TAIL_ROWS:]
        else:
            shown = steps
        for k in shown:
            if k is None:
                hidden_from = self.TABLE_HEAD_ROWS
                hidden_to = self._n_steps - self.TABLE_TAIL_ROWS
                lines.append("  " + "...".rjust(6) + "   (k = "
                             + str(hidden_from) + " to " + str(hidden_to)
                             + " not shown)")
                continue
            row = self._distributions[k]
            lines.append("  " + str(k).rjust(6) + "".join(
                "{:.6f}".format(row[label]).rjust(width) for label in labels))
        return lines

    def _result_to_dict(self):
        # Stored as lists in state order: compact and easy to read.
        labels = self._model.state_labels
        return {"distributions": [[row[label] for label in labels]
                                  for row in self._distributions]}

    def _restore_result(self, result_data):
        rows = result_data["distributions"]
        labels = self._model.state_labels
        if len(rows) != self._n_steps + 1:
            raise InvalidParameterError(
                "Saved table has the wrong number of steps.")
        # The distributions are exact, so - like pi_n in MonteCarloExperiment
        # and the path probability in SamplePathExperiment - they are
        # recomputed from the model. The saved numbers are only checked
        # against them: a file whose table does not belong to its matrix
        # (e.g. edited by hand) is rejected instead of being shown as "exact".
        recomputed = self._model.distributions(self._initial_state,
                                               self._n_steps)
        for saved_row, exact in zip(rows, recomputed):
            values = [float(value) for value in saved_row]
            if len(values) != len(labels) or any(
                    abs(value - exact[label]) > 1e-6
                    for value, label in zip(values, labels)):
                raise InvalidParameterError(
                    "Saved distributions do not match the model's matrix.")
        self._distributions = recomputed


# ======================================================================
class MonteCarloExperiment(Experiment):
    """Run R independent random paths and compare where they end with pi_n.

    For every state j:
        empirical frequency   = (number of runs ending in j) / R   (random)
        theoretical value     = pi_n(j)                           (exact)
        standard error        = sqrt(pi_n(j) (1 - pi_n(j)) / R)
    By the law of large numbers the empirical frequency approaches pi_n(j)
    as R grows; typical differences are a few standard errors at most.
    """

    KIND = "monte_carlo"
    DISPLAY_NAME = "Monte Carlo"
    MAX_REPLICATES = 200_000
    MAX_TOTAL_STEPS = 2_000_000     # R * n, keeps a run to a few seconds

    def __init__(self, model, initial_state, n_steps, replicates,
                 seed=None, title="", experiment_id=None, created_at=None):
        super().__init__(model, initial_state, n_steps, title,
                         experiment_id, created_at)
        self._replicates = replicates
        self._seed = seed if seed is not None else _new_seed()
        self._terminal_counts = None
        self._theoretical = None
        # Convergence data (Phase 3): a list of (r, counts after r runs),
        # counts in the order of model.state_labels. Empty for experiments
        # loaded from files written before Phase 3.
        self._checkpoints = []

    def _check_extra_parameters(self):
        if not _is_whole_number(self._replicates) or self._replicates < 1 \
                or self._replicates > self.MAX_REPLICATES:
            raise InvalidParameterError(
                "The number of runs R must be a whole number from 1 to "
                + str(self.MAX_REPLICATES) + ".")
        if self._replicates * self._n_steps > self.MAX_TOTAL_STEPS:
            raise InvalidParameterError(
                "R x n may be at most " + str(self.MAX_TOTAL_STEPS)
                + " to keep the run short; reduce R or n.")
        if not _is_whole_number(self._seed):
            raise InvalidParameterError("The seed must be a whole number.")

    def _compute(self):
        generator = random.Random(self._seed)
        labels = self._model.state_labels
        counts = {label: 0 for label in labels}
        record_at = set(checkpoint_schedule(self._replicates))
        checkpoints = []
        report_every = max(1, self._replicates // 100)
        for run_number in range(1, self._replicates + 1):
            # Each run is an independent path from the same X0; only its
            # final state X_n is kept, never the whole path.
            path = self._model.sample_path(self._initial_state,
                                           self._n_steps, generator)
            counts[path[-1]] += 1
            if run_number in record_at:
                checkpoints.append(
                    (run_number, [counts[label] for label in labels]))
            if run_number % report_every == 0:
                self._report_progress(run_number, self._replicates)
        self._terminal_counts = counts
        self._checkpoints = checkpoints
        self._theoretical = self._model.distributions(
            self._initial_state, self._n_steps)[-1]

    @property
    def replicates(self):
        return self._replicates

    @property
    def seed(self):
        return self._seed

    def terminal_counts(self):
        self._require_completed()
        return dict(self._terminal_counts)

    def empirical_probabilities(self):
        """Estimated P(X_n = j): count / R for every state (random)."""
        self._require_completed()
        return {label: count / self._replicates
                for label, count in self._terminal_counts.items()}

    def theoretical_probabilities(self):
        """Exact pi_n(j) for every state."""
        self._require_completed()
        return dict(self._theoretical)

    def comparison_rows(self):
        """Rows (label, count, empirical, theoretical, |error|, std. error)."""
        empirical = self.empirical_probabilities()
        rows = []
        for label in self._model.state_labels:
            pi = self._theoretical[label]
            standard_error = math.sqrt(pi * (1.0 - pi) / self._replicates)
            rows.append((label, self._terminal_counts[label], empirical[label],
                         pi, abs(empirical[label] - pi), standard_error))
        return rows

    def max_absolute_error(self):
        return max(row[4] for row in self.comparison_rows())

    # --- convergence data (Phase 3) ------------------------------------
    @property
    def has_convergence_data(self):
        """False for experiments loaded from pre-Phase-3 files."""
        return len(self._checkpoints) > 0

    def convergence_runs(self):
        """The run numbers r = 1, ..., R at which frequencies were recorded."""
        self._require_completed()
        return [r for r, counts in self._checkpoints]

    def convergence_frequencies(self):
        """{label: [empirical frequency after r runs, for each checkpoint r]}.

        This is the Law of Large Numbers data: as r grows, each list should
        settle near the theoretical value pi_n(label).
        """
        self._require_completed()
        labels = self._model.state_labels
        result = {label: [] for label in labels}
        for r, counts in self._checkpoints:
            for label, count in zip(labels, counts):
                result[label].append(count / r)
        return result

    def standard_error(self, label, runs=None):
        """sqrt(pi_n(j) (1 - pi_n(j)) / r) for one state; r defaults to R."""
        self._require_completed()
        if runs is None:
            runs = self._replicates
        if not _is_whole_number(runs) or runs < 1:
            raise InvalidParameterError("The number of runs must be at least 1.")
        pi = self._theoretical[self._model.canonical_label(label)]
        return math.sqrt(pi * (1.0 - pi) / runs)

    def summary_lines(self):
        self._require_completed()
        lines = ["Monte Carlo: " + str(self._replicates) + " runs of "
                 + str(self._n_steps) + " steps from " + self._initial_state
                 + " (seed " + str(self._seed) + ")",
                 "  Distribution of the final state X_n:",
                 "  " + "state".ljust(12) + "count".rjust(9)
                 + "empirical".rjust(12) + "theory".rjust(12)
                 + "|error|".rjust(11) + "std.err".rjust(11)]
        for label, count, emp, pi, error, se in self.comparison_rows():
            lines.append("  " + label[:12].ljust(12) + str(count).rjust(9)
                         + "{:.4f}".format(emp).rjust(12)
                         + "{:.4f}".format(pi).rjust(12)
                         + "{:.4f}".format(error).rjust(11)
                         + "{:.4f}".format(se).rjust(11))
        lines.append("  Largest |error|: "
                     + "{:.4f}".format(self.max_absolute_error())
                     + "  (empirical values are random; theory is exact)")
        return lines

    def _extra_parameters_to_dict(self):
        return {"replicates": self._replicates, "seed": self._seed}

    def _result_to_dict(self):
        # "checkpoints" was added in Phase 3. Phase 2 files simply do not
        # have it, and Phase 2 code ignores it, so both versions can read
        # each other's files (schema_version stays 1).
        return {"terminal_counts": dict(self._terminal_counts),
                "theoretical": dict(self._theoretical),
                "checkpoints": [[r, list(counts)]
                                for r, counts in self._checkpoints]}

    def _restore_result(self, result_data):
        counts = {}
        for label, count in result_data["terminal_counts"].items():
            if not _is_whole_number(count) or count < 0:
                raise InvalidParameterError("Saved counts must be whole numbers.")
            counts[self._model.canonical_label(label)] = count
        if sorted(counts) != sorted(self._model.state_labels) \
                or sum(counts.values()) != self._replicates:
            raise InvalidParameterError(
                "Saved counts do not match the states or the number of runs.")
        checkpoints = self._restored_checkpoints(
            result_data.get("checkpoints", []), counts)
        # pi_n is exact, so it is recomputed instead of read from the file.
        self._terminal_counts = counts
        self._checkpoints = checkpoints
        self._theoretical = self._model.distributions(
            self._initial_state, self._n_steps)[-1]

    def _restored_checkpoints(self, saved, final_counts):
        """Check saved checkpoints; [] if the file has none (old format)."""
        labels = self._model.state_labels
        checkpoints = []
        previous_r = 0
        for entry in saved:
            r, counts = int(entry[0]), [int(c) for c in entry[1]]
            if r <= previous_r or r > self._replicates \
                    or len(counts) != len(labels) or sum(counts) != r \
                    or min(counts) < 0:
                raise InvalidParameterError("Saved convergence data is invalid.")
            checkpoints.append((r, counts))
            previous_r = r
        if checkpoints and (checkpoints[-1][0] != self._replicates or
                            checkpoints[-1][1] != [final_counts[l] for l in labels]):
            raise InvalidParameterError(
                "Saved convergence data does not end at the final counts.")
        return checkpoints
