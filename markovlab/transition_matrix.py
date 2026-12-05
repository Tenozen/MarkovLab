"""The TransitionMatrix class: a validated row-stochastic matrix P."""

import math

from markovlab.exceptions import (InvalidParameterError,
                                  InvalidTransitionMatrixError)


class TransitionMatrix:
    """An m x m matrix P with p[i][j] = P(next state = j | current state = i).

    Convention used throughout MarkovLab (row-stochastic):
        * row i holds the probabilities of moving *from* state i;
        * every entry is a finite number in [0, 1];
        * every row sums to 1 (up to TOLERANCE, because of rounding);
        * distributions are ROW vectors and evolve as  pi_{k+1} = pi_k P.

    This class works only with state *indices* 0..m-1. It knows nothing
    about labels, files or menus; MarkovModel adds the labels.

    OOP notes
    ---------
    * Encapsulation (Irene Module 10): the numbers live in the private
      attribute ``_rows``. The only code that writes to it is ``__init__``
      and ``set_row``, and both validate first. Therefore a
      TransitionMatrix object can never hold an invalid matrix - this is
      the class *invariant* (Meyer, OOSC section 11.8).
    * Abstraction: callers ask for ``next_distribution`` or
      ``sample_next_state`` without knowing how the loops are written.
    """

    # A class constant shared by all TransitionMatrix objects.
    # 1e-9 accepts rounding noise such as 0.1 + 0.2 + 0.7, but rejects a
    # typed row like 0.3333, 0.3333, 0.3333 (sum 0.9999).
    TOLERANCE = 1e-9

    def __init__(self, rows):
        rows = list(rows)
        size = len(rows)
        if size == 0:
            raise InvalidTransitionMatrixError(
                "The transition matrix needs at least one row.")
        checked_rows = []
        for row_number, row in enumerate(rows):
            checked_rows.append(self._validated_row(row, size, row_number))
        self._rows = checked_rows

    # ------------------------------------------------------------------
    # Validation (private helpers)
    # ------------------------------------------------------------------
    def _validated_row(self, row, size, row_number):
        """Return ``row`` as a list of floats, or raise an error.

        This is the single place where the row-stochastic rule is checked,
        so ``__init__`` and ``set_row`` cannot disagree about it.
        """
        try:
            values = list(row)
        except TypeError:
            raise InvalidTransitionMatrixError(
                "Row " + str(row_number) + " is not a list of numbers.")
        if len(values) != size:
            raise InvalidTransitionMatrixError(
                "Row " + str(row_number) + " has " + str(len(values))
                + " entries, but the matrix must be " + str(size) + " x "
                + str(size) + " (square).")

        numbers = []
        for value in values:
            # bool is a subclass of int in Python, so True would quietly
            # become 1.0. We reject it explicitly.
            if isinstance(value, bool):
                raise InvalidTransitionMatrixError(
                    "Probabilities must be numbers, not True/False.")
            try:
                number = float(value)
            except (TypeError, ValueError):
                raise InvalidTransitionMatrixError(
                    "Row " + str(row_number) + " contains a non-number: "
                    + repr(value) + ".")
            if not math.isfinite(number):
                raise InvalidTransitionMatrixError(
                    "Row " + str(row_number) + " contains " + str(number)
                    + "; probabilities must be finite.")
            if number < 0.0 or number > 1.0:
                raise InvalidTransitionMatrixError(
                    "Row " + str(row_number) + " contains " + str(number)
                    + "; probabilities must lie between 0 and 1.")
            numbers.append(number)

        row_sum = math.fsum(numbers)   # fsum adds floats without drift
        if abs(row_sum - 1.0) > self.TOLERANCE:
            raise InvalidTransitionMatrixError(
                "Row " + str(row_number) + " sums to " + repr(row_sum)
                + ", but every row must sum to 1.")
        return numbers

    def _check_distribution(self, distribution):
        """Check that ``distribution`` is a probability row vector."""
        values = [float(value) for value in distribution]
        if len(values) != self.size:
            raise InvalidParameterError(
                "A distribution must have " + str(self.size) + " entries.")
        if any(value < 0.0 or not math.isfinite(value) for value in values):
            raise InvalidParameterError(
                "A distribution cannot contain negative or infinite values.")
        if abs(math.fsum(values) - 1.0) > self.TOLERANCE:
            raise InvalidParameterError("A distribution must sum to 1.")
        return values

    def _check_index(self, index):
        if not isinstance(index, int) or isinstance(index, bool) \
                or index < 0 or index >= self.size:
            raise InvalidParameterError(
                "State index must be an integer from 0 to "
                + str(self.size - 1) + ".")

    # ------------------------------------------------------------------
    # Read access
    # ------------------------------------------------------------------
    @property
    def size(self):
        """The number of states m."""
        return len(self._rows)

    def probability(self, from_index, to_index):
        """Return p[from_index][to_index]."""
        self._check_index(from_index)
        self._check_index(to_index)
        return self._rows[from_index][to_index]

    def row(self, index):
        """Return row ``index`` as a tuple (a copy, not the internal list)."""
        self._check_index(index)
        return tuple(self._rows[index])

    def to_lists(self):
        """Return a deep copy of the whole matrix as a list of lists."""
        return [list(row) for row in self._rows]

    # ------------------------------------------------------------------
    # Controlled write access
    # ------------------------------------------------------------------
    def set_row(self, index, values):
        """Replace one row, but only if the new row is valid.

        The new row is fully validated *before* anything is written, so a
        failed call leaves the matrix exactly as it was ("all or nothing",
        our replacement for a database transaction).
        """
        self._check_index(index)
        new_row = self._validated_row(values, self.size, index)
        self._rows[index] = new_row

    # ------------------------------------------------------------------
    # Mathematics
    # ------------------------------------------------------------------
    def next_distribution(self, distribution):
        """Return pi P for a row vector pi (one time step forward).

        Component j of the result is  sum_i pi[i] * p[i][j].
        """
        current = self._check_distribution(distribution)
        result = []
        for j in range(self.size):
            terms = [current[i] * self._rows[i][j] for i in range(self.size)]
            result.append(math.fsum(terms))
        return result

    def distributions(self, start_distribution, n_steps):
        """Return [pi_0, pi_1, ..., pi_n] where pi_{k+1} = pi_k P.

        P^n is never formed explicitly: n vector-matrix products are
        cheaper and give every intermediate step, which we want to show.
        """
        if not isinstance(n_steps, int) or isinstance(n_steps, bool) \
                or n_steps < 0:
            raise InvalidParameterError(
                "The number of steps must be a whole number >= 0.")
        current = self._check_distribution(start_distribution)
        all_distributions = [current]
        for step in range(n_steps):
            current = self.next_distribution(current)
            all_distributions.append(current)
        return all_distributions

    def sample_next_state(self, from_index, random_generator):
        """Draw the next state index from row ``from_index``.

        Inverse-CDF method: draw u uniformly from [0, 1) and return the
        first j whose cumulative probability exceeds u. A state with
        probability 0 can never be returned, because its cumulative value
        equals that of the previous state.

        ``random_generator`` is a ``random.Random`` object. Passing it in
        (instead of using the global ``random`` module) lets an experiment
        use its own seed, which makes results reproducible and testable.
        """
        self._check_index(from_index)
        row = self._rows[from_index]
        u = random_generator.random()
        cumulative = 0.0
        last_possible = None
        for j, p in enumerate(row):
            if p > 0.0:
                last_possible = j
                cumulative += p
                if u < cumulative:
                    return j
        # Only reached if rounding made the cumulative sum slightly < 1.
        return last_possible

    def __str__(self):
        lines = []
        for row in self._rows:
            lines.append("  ".join("{:.4f}".format(p) for p in row))
        return "\n".join(lines)
