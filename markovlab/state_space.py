"""The StateSpace class: the finite, ordered set of state labels S."""

from markovlab.exceptions import InvalidStateSpaceError, UnknownStateError


class StateSpace:
    """An ordered list of unique state labels, e.g. Sunny, Cloudy, Rainy.

    Mathematically a Markov chain needs a finite state space S. To use a
    matrix we also need a fixed *order*: state number 0, 1, ..., m-1.
    This class keeps that order and translates between labels (what the
    user types) and indices (what the matrix uses).

    Why a class and not just a list of strings?
        The list must obey rules: at least one label, no blank labels and
        no duplicates. A class can check these rules once, in __init__,
        and then guarantee them for the object's whole life
        (encapsulation, Irene Module 10). An individual state has no rules
        of its own, so there is deliberately no separate ``State`` class.

    Labels are compared without regard to upper/lower case, so "sunny"
    finds the state "Sunny". The original spelling is kept for display.
    """

    def __init__(self, labels):
        cleaned_labels = []
        seen_lowercase = set()
        for label in labels:
            if not isinstance(label, str):
                raise InvalidStateSpaceError(
                    "State labels must be text, got " + repr(label))
            label = label.strip()
            if label == "":
                raise InvalidStateSpaceError("State labels cannot be blank.")
            if label.lower() in seen_lowercase:
                raise InvalidStateSpaceError(
                    "Duplicate state label: '" + label + "'.")
            seen_lowercase.add(label.lower())
            cleaned_labels.append(label)

        if len(cleaned_labels) == 0:
            raise InvalidStateSpaceError("A model needs at least one state.")

        # A leading underscore marks the attribute as private (Module 10,
        # "Implicitly Private"). Other classes use the methods below.
        self._labels = cleaned_labels

    @property
    def size(self):
        """The number of states m (read-only property, Module 10)."""
        return len(self._labels)

    @property
    def labels(self):
        """All labels in order, as a tuple.

        A tuple is returned instead of the internal list so that client
        code cannot append or delete labels behind the object's back.
        """
        return tuple(self._labels)

    def contains(self, label):
        """Return True if ``label`` (any upper/lower case) is a state."""
        return self._find_index(label) is not None

    def index_of(self, label):
        """Return the position (0, 1, ...) of ``label`` in the order."""
        index = self._find_index(label)
        if index is None:
            raise UnknownStateError(
                "Unknown state '" + str(label) + "'. Known states: "
                + ", ".join(self._labels) + ".")
        return index

    def label_of(self, index):
        """Return the label stored at position ``index``."""
        # Without this check, Python would accept index -1 and quietly
        # return the LAST label instead of reporting a mistake.
        if not isinstance(index, int) or isinstance(index, bool) \
                or index < 0 or index >= len(self._labels):
            raise UnknownStateError(
                "There is no state number " + str(index) + ".")
        return self._labels[index]

    def canonical_label(self, label):
        """Return the stored spelling of ``label`` ('sunny' -> 'Sunny')."""
        return self._labels[self.index_of(label)]

    def _find_index(self, label):
        """Private helper: index of ``label`` or None if not found."""
        if not isinstance(label, str):
            return None
        wanted = label.strip().lower()
        for index, stored_label in enumerate(self._labels):
            if stored_label.lower() == wanted:
                return index
        return None

    def __str__(self):
        """Magic method used by print() (polymorphism, Module 11)."""
        return "{" + ", ".join(self._labels) + "}"
