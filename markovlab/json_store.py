"""The JsonWorkspaceStore class: saving and loading a workspace as JSON."""

import json
import os
from datetime import datetime
from pathlib import Path

from markovlab.exceptions import MarkovLabError, StorageError
from markovlab.experiments import (DistributionExperiment,
                                   MonteCarloExperiment,
                                   SamplePathExperiment)
from markovlab.markov_model import MarkovModel
from markovlab.workspace import Workspace


class JsonWorkspaceStore:
    """Reads and writes one workspace file in JSON format.

    This replaces the relational database of the original brief: Irene
    allowed non-SBD groups to keep their data in text/external files.
    The same idea appears in Kalb ch. 16 (HighScoresData uses JSON).

    OOP notes
    ---------
    * SEPARATION OF CONCERNS: only this class knows about files and JSON.
      MarkovModel and the experiments only produce plain dictionaries
      (``to_dict``). Changing the file format later means changing only
      this class.
    * ASSOCIATION ("uses-a", Module 13): ``save`` receives a Workspace as
      an argument and ``load`` returns a new one; the store does not keep
      a reference to any workspace.
    * POLYMORPHISM when loading: ``EXPERIMENT_TYPES`` maps the "kind"
      written in the file to the class to create. One line,
      ``experiment_class(model, **parameters)``, then builds the right
      subclass - no if/elif chain on the kind.
    * EXCEPTION HANDLING (Module 09): every low-level error (file missing,
      bad JSON, missing key, invalid matrix ...) is caught and re-raised
      as one StorageError with a clear message, exactly like the Bank
      example turns ValueError into AbortTransaction.
    """

    FORMAT_NAME = "markovlab-workspace"
    SCHEMA_VERSION = 1

    # kind (as written in the file) -> class to rebuild it with
    EXPERIMENT_TYPES = {
        SamplePathExperiment.KIND: SamplePathExperiment,
        DistributionExperiment.KIND: DistributionExperiment,
        MonteCarloExperiment.KIND: MonteCarloExperiment,
    }

    def __init__(self, file_path):
        self._file_path = Path(file_path)

    @property
    def file_path(self):
        return self._file_path

    def exists(self):
        return self._file_path.is_file()

    # ------------------------------------------------------------------
    # Saving
    # ------------------------------------------------------------------
    def save(self, workspace):
        """Write the whole workspace to the file.

        The text is first written to a temporary file next to the target
        and then moved over it with os.replace. If the program crashes
        while writing, the old file is still complete ("all or nothing").
        """
        data = {
            "format": self.FORMAT_NAME,
            "schema_version": self.SCHEMA_VERSION,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "models": [model.to_dict() for model in workspace.list_models()],
            "experiments": [experiment.to_dict()       # polymorphic call
                            for experiment in workspace.list_experiments()],
        }
        try:
            text = json.dumps(data, indent=2, allow_nan=False)
            if self._file_path.parent != Path(""):
                self._file_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = self._file_path.with_name(
                self._file_path.name + ".tmp")
            temporary_path.write_text(text, encoding="utf-8")
            os.replace(temporary_path, self._file_path)
        except (OSError, ValueError) as error:
            raise StorageError("Could not save to " + str(self._file_path)
                               + ": " + str(error))

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def load(self):
        """Read the file and return a NEW Workspace.

        Loading is all-or-nothing: either every model and experiment is
        rebuilt and valid, or StorageError is raised. The caller's current
        workspace is never half-replaced.
        """
        try:
            text = self._file_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise StorageError("File not found: " + str(self._file_path))
        except OSError as error:
            raise StorageError("Could not read " + str(self._file_path)
                               + ": " + str(error))

        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise StorageError(str(self._file_path) + " is not valid JSON ("
                               + error.msg + ", line " + str(error.lineno)
                               + ").")

        try:
            return self._build_workspace(data)
        except StorageError:
            raise
        except (KeyError, IndexError, TypeError, ValueError, AttributeError,
                MarkovLabError) as error:
            # KeyError's message is just the key name, so say so.
            if isinstance(error, KeyError):
                message = "missing field " + str(error)
            else:
                message = str(error)
            raise StorageError("The file " + str(self._file_path)
                               + " contains invalid data: " + message)

    def _build_workspace(self, data):
        if not isinstance(data, dict) or data.get("format") != self.FORMAT_NAME:
            raise StorageError(str(self._file_path)
                               + " is not a MarkovLab workspace file.")
        if data.get("schema_version") != self.SCHEMA_VERSION:
            raise StorageError("Unsupported file version "
                               + str(data.get("schema_version")) + ".")

        workspace = Workspace()

        # 1. Models: rebuilt through the normal constructor, so a matrix
        #    that was edited by hand into an invalid one is rejected.
        for record in data["models"]:
            model = MarkovModel(name=record["name"],
                                state_labels=record["states"],
                                transition_rows=record["matrix"],
                                description=record.get("description", ""),
                                model_id=record["model_id"],
                                created_at=record.get("created_at"))
            workspace.add_model(model)

        # 2. Experiments: look up the class by its "kind", construct it,
        #    then restore the saved result (no recomputation of randomness).
        for record in data["experiments"]:
            kind = record["kind"]
            if kind not in self.EXPERIMENT_TYPES:
                raise StorageError("Unknown experiment kind '" + str(kind)
                                   + "'.")
            experiment_class = self.EXPERIMENT_TYPES[kind]
            model = workspace.get_model(record["model_id"])
            experiment = experiment_class(
                model,
                title=record.get("title", ""),
                experiment_id=record["experiment_id"],
                created_at=record.get("created_at"),
                **record["parameters"])
            experiment.restore(record["result"], record["ran_at"])
            workspace.add_experiment(experiment)

        return workspace
