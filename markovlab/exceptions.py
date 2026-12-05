"""Custom exceptions for MarkovLab.

OOP notes
---------
* Every MarkovLab error inherits from one base class, ``MarkovLabError``.
  This is inheritance used in the simplest possible way (Irene Module 09,
  "The raise Statement and Custom Exceptions"; Kalb ch. 4, the
  ``AbortTransaction`` exception).
* Because they share a base class, the menu (cli.py) can catch *all* of
  them with a single ``except MarkovLabError as error:`` clause, while a
  unit test can still check for one specific error type.
* The classes contain only ``pass``: their *name* is the information.
"""


class MarkovLabError(Exception):
    """Base class for every error that MarkovLab raises on purpose."""
    pass


class InvalidStateSpaceError(MarkovLabError):
    """The list of state labels is empty, has blanks or has duplicates."""
    pass


class InvalidTransitionMatrixError(MarkovLabError):
    """A transition matrix (or one of its rows) is not row-stochastic."""
    pass


class UnknownStateError(MarkovLabError):
    """A state label was used that does not belong to the model."""
    pass


class InvalidParameterError(MarkovLabError):
    """An experiment parameter or a user input value is not acceptable."""
    pass


class NotFoundError(MarkovLabError):
    """No model or experiment exists with the requested id."""
    pass


class ModelInUseError(MarkovLabError):
    """A model cannot be changed or deleted because experiments use it."""
    pass


class ExperimentStateError(MarkovLabError):
    """An experiment was used in the wrong order (e.g. run twice)."""
    pass


class StorageError(MarkovLabError):
    """A workspace file could not be saved or loaded."""
    pass
