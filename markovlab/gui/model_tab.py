"""ModelTab: create, view, edit, duplicate and delete Markov chain models."""

from tkinter import ttk

from markovlab.exceptions import MarkovLabError
from markovlab.gui import charts
from markovlab.gui.widgets import (ChartArea, MatrixEditor, MessageLabel,
                                   wrap_to_width)
from markovlab.markov_model import MarkovModel
from markovlab.state_space import StateSpace


class ModelTab(ttk.Frame):
    """The "Model" tab.

    Two modes:
      * NEW  - the user types a name and states, presses "Set up matrix",
               fills in the table and presses "Create model";
      * EDIT - shows the selected model; the matrix can be edited and
               applied unless experiments use the model (integrity rule
               enforced by Workspace).

    Every change goes through a domain method (MarkovModel constructor,
    Workspace.update_transition_matrix, Workspace.rename_model, ...). This
    tab never checks probabilities itself; it shows the error message
    that the domain raises.
    """

    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self._app = app
        self._model = None            # None = NEW mode
        self.columnconfigure(0, weight=3, minsize=420)   # the form
        self.columnconfigure(1, weight=2, minsize=280)   # the heat map
        self.rowconfigure(0, weight=1)
        self._build_form()
        self._build_preview()
        self.start_new()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_form(self):
        form = ttk.Frame(self)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        form.columnconfigure(1, weight=1)

        self._title = ttk.Label(form, text="", style="Title.TLabel")
        self._title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))

        ttk.Label(form, text="Name").grid(row=1, column=0, sticky="w", pady=3)
        self._name_entry = ttk.Entry(form)
        self._name_entry.grid(row=1, column=1, columnspan=2, sticky="ew", pady=3)

        ttk.Label(form, text="Description").grid(row=2, column=0, sticky="w", pady=3)
        self._description_entry = ttk.Entry(form)
        self._description_entry.grid(row=2, column=1, columnspan=2, sticky="ew",
                                     pady=3)

        ttk.Label(form, text="States").grid(row=3, column=0, sticky="w", pady=3)
        self._states_entry = ttk.Entry(form)
        self._states_entry.grid(row=3, column=1, sticky="ew", pady=3)
        self._setup_button = ttk.Button(form, text="Set up matrix",
                                        command=self.setup_matrix)
        self._setup_button.grid(row=3, column=2, padx=(6, 0))
        self._states_hint = ttk.Label(
            form, text="Separate the states with commas, e.g.  Sunny, Cloudy, Rainy",
            style="Muted.TLabel")
        self._states_hint.grid(row=4, column=1, columnspan=2, sticky="w")

        matrix_box = ttk.LabelFrame(
            form, text="Transition matrix P   (row = from, column = to)",
            padding=8)
        matrix_box.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(10, 4))
        self._matrix_editor = MatrixEditor(matrix_box)
        self._matrix_editor.pack(anchor="w")
        self._matrix_placeholder = ttk.Label(
            matrix_box, text="Enter the states above, then press 'Set up matrix'.",
            style="Muted.TLabel")
        ttk.Label(matrix_box, text="Decimals (0.25) and fractions (1/4) are "
                  "allowed.\nEvery row must sum to 1.",
                  style="Muted.TLabel").pack(anchor="w", pady=(6, 0))
        self._lock_label = ttk.Label(form, text="", style="Muted.TLabel",
                                     wraplength=450, justify="left")
        self._lock_label.grid(row=6, column=0, columnspan=3, sticky="ew")
        wrap_to_width(self._lock_label)

        # Buttons for NEW mode and for EDIT mode (only one set is shown).
        self._new_buttons = ttk.Frame(form)
        ttk.Button(self._new_buttons, text="Create model", style="Accent.TButton",
                   command=self.create_model).pack(side="left")

        self._edit_buttons = ttk.Frame(form)
        matrix_row = ttk.Frame(self._edit_buttons)
        matrix_row.pack(anchor="w")
        self._apply_button = ttk.Button(matrix_row, text="Apply matrix changes",
                                        style="Accent.TButton",
                                        command=self.apply_matrix)
        self._apply_button.pack(side="left")
        self._revert_button = ttk.Button(matrix_row, text="Revert",
                                         command=self.revert)
        self._revert_button.pack(side="left", padx=4)
        model_row = ttk.Frame(self._edit_buttons)
        model_row.pack(anchor="w", pady=(8, 0))
        ttk.Button(model_row, text="Save name & description",
                   command=self.save_details).pack(side="left")
        ttk.Button(model_row, text="Duplicate",
                   command=self.duplicate).pack(side="left", padx=4)
        ttk.Button(model_row, text="Delete model",
                   command=self.delete).pack(side="left", padx=4)
        self._buttons_row = 7

        self._message = MessageLabel(form, wraplength=460)
        self._message.grid(row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def _build_preview(self):
        preview = ttk.Frame(self)
        preview.grid(row=0, column=1, sticky="nsew")
        preview.rowconfigure(0, weight=1)
        preview.columnconfigure(0, weight=1)
        self._chart = ChartArea(preview, width=5.0, height=4.0)
        self._chart.grid(row=0, column=0, sticky="nsew")
        self._info = ttk.Label(preview, text="", justify="left",
                               style="Big.TLabel", wraplength=480)
        self._info.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        wrap_to_width(self._info)

    # ------------------------------------------------------------------
    # Modes
    # ------------------------------------------------------------------
    def start_new(self):
        """Empty form for a new model."""
        self._model = None
        self._title.configure(text="New model")
        self._set_entry(self._name_entry, "")
        self._set_entry(self._description_entry, "")
        self._states_entry.configure(state="normal")
        self._set_entry(self._states_entry, "")
        self._setup_button.configure(state="normal")
        self._states_hint.grid()
        self._matrix_editor.set_matrix([], [])
        self._matrix_editor.set_editable(True)
        self._matrix_placeholder.pack(anchor="w")
        self._lock_label.configure(text="")
        self._edit_buttons.grid_remove()
        self._new_buttons.grid(row=self._buttons_row, column=0, columnspan=3,
                               sticky="w", pady=(8, 0))
        self._message.clear()
        charts.show_message(self._chart.axes(),
                            "The transition matrix of the new model\nwill be "
                            "shown here once it is created.")
        self._chart.refresh()
        self._info.configure(text="")
        self._name_entry.focus_set()

    def show_model(self, model):
        """Display an existing model (EDIT mode)."""
        self._model = model
        self._title.configure(text=model.name)
        self._set_entry(self._name_entry, model.name)
        self._set_entry(self._description_entry, model.description)
        self._set_entry(self._states_entry, ", ".join(model.state_labels))
        self._states_entry.configure(state="disabled")   # states are fixed
        self._setup_button.configure(state="disabled")
        self._states_hint.grid_remove()
        self._matrix_placeholder.pack_forget()
        self._matrix_editor.set_matrix(model.state_labels, model.matrix_rows())
        self._new_buttons.grid_remove()
        self._edit_buttons.grid(row=self._buttons_row, column=0, columnspan=3,
                                sticky="w", pady=(8, 0))
        self._update_lock()
        self._message.clear()
        self._draw_preview()

    def _update_lock(self):
        """Disable matrix editing if experiments use the model."""
        workspace = self._app.workspace
        users = workspace.experiments_for_model(self._model.model_id)
        locked = len(users) > 0
        self._matrix_editor.set_editable(not locked)
        self._apply_button.configure(state="disabled" if locked else "normal")
        self._revert_button.configure(state="disabled" if locked else "normal")
        if locked:
            names = ", ".join(e.experiment_id for e in users)
            self._lock_label.configure(
                text="Locked: the matrix cannot be changed because experiments "
                + names + " use this model (their results would no longer "
                "match). Press 'Duplicate' to edit a copy instead.")
        else:
            self._lock_label.configure(text="")

    def refresh_lock(self):
        """Re-check the lock after experiments were added or deleted."""
        if self._model is not None:
            self._update_lock()
            self._draw_preview()

    def _draw_preview(self):
        model = self._model
        charts.draw_transition_matrix(self._chart.axes(), model.state_labels,
                                      model.matrix_rows())
        self._chart.refresh()
        used = len(self._app.workspace.experiments_for_model(model.model_id))
        self._info.configure(
            text="State space  S = {" + ", ".join(model.state_labels) + "}\n"
            + "m = " + str(model.number_of_states) + " states   ·   "
            + "used by " + str(used) + " experiment(s)\n"
            + "Created " + str(model.created_at).replace("T", " "))

    # ------------------------------------------------------------------
    # Actions (each one calls the domain and reports the outcome)
    # ------------------------------------------------------------------
    def setup_matrix(self):
        """Build an empty table for the typed states (NEW mode)."""
        try:
            # StateSpace checks the labels (blank, duplicates) for us.
            labels = StateSpace(self._states_entry.get().split(",")).labels
        except MarkovLabError as error:
            self._message.show_error(str(error))
            return
        size = len(labels)
        # Start from an even split "1/m" so every row is valid at once.
        even = "1/" + str(size) if size > 1 else "1"
        self._matrix_placeholder.pack_forget()
        self._matrix_editor.set_matrix(labels, [[even] * size for _ in labels])
        self._message.show_info("Edit the probabilities, then press 'Create model'.")

    def create_model(self):
        try:
            labels = self._matrix_editor.labels
            if not labels:
                self._message.show_error("Press 'Set up matrix' first.")
                return
            typed = StateSpace(self._states_entry.get().split(",")).labels
            if list(typed) != labels:
                self._message.show_error(
                    "The states were changed after the matrix was set up. "
                    "Press 'Set up matrix' again.")
                return
            model = MarkovModel(self._name_entry.get(), labels,
                                self._matrix_editor.get_rows(),
                                self._description_entry.get())
            self._app.add_model(model)          # Workspace.add_model inside
        except MarkovLabError as error:
            self._message.show_error(str(error))
            return
        self._message.show_success("Model created.")

    def apply_matrix(self):
        try:
            rows = self._matrix_editor.get_rows()
            # All-or-nothing replacement, refused if experiments use it.
            self._app.workspace.update_transition_matrix(self._model.model_id, rows)
        except MarkovLabError as error:
            self._message.show_error(str(error) + "  The model was not changed.")
            return
        self._app.mark_changed("Matrix of '" + self._model.name + "' updated.")
        self.show_model(self._model)
        self._message.show_success("Matrix updated.")

    def revert(self):
        if self._model is not None:
            self.show_model(self._model)
            self._message.show_info("Changes discarded.")

    def save_details(self):
        model = self._model
        try:
            new_name = self._name_entry.get()
            if new_name.strip() != model.name:
                self._app.workspace.rename_model(model.model_id, new_name)
            model.description = self._description_entry.get()
        except MarkovLabError as error:
            self._message.show_error(str(error))
            return
        self._app.mark_changed("Details of '" + model.name + "' saved.")
        self.show_model(model)
        self._message.show_success("Name and description saved.")

    def duplicate(self):
        model = self._model
        existing = [m.name.lower() for m in self._app.workspace.list_models()]
        new_name = model.name + " (copy)"
        number = 2
        while new_name.lower() in existing:
            new_name = model.name + " (copy " + str(number) + ")"
            number += 1
        try:
            new_id = self._app.workspace.duplicate_model(model.model_id, new_name)
        except MarkovLabError as error:
            self._message.show_error(str(error))
            return
        self._app.mark_changed("Created '" + new_name + "'.")
        self._app.select_model_by_id(new_id)
        self._message.show_success("Copy created - you can edit its matrix.")

    def delete(self):
        model = self._model
        if not self._app.confirm("Delete model",
                                 "Delete the model '" + model.name + "'?"):
            return
        try:
            self._app.workspace.remove_model(model.model_id)
        except MarkovLabError as error:
            self._message.show_error(str(error))
            return
        self._app.after_model_deleted(model.name)

    # ------------------------------------------------------------------
    @property
    def message(self):
        return self._message

    @property
    def matrix_editor(self):
        return self._matrix_editor

    def fill_new_model_form(self, name, states_text, description=""):
        """Type into the NEW form (used by tests and the screenshot script)."""
        self._set_entry(self._name_entry, name)
        self._set_entry(self._description_entry, description)
        self._set_entry(self._states_entry, states_text)

    def _set_entry(self, entry, text):
        previous = str(entry.cget("state"))
        entry.configure(state="normal")
        entry.delete(0, "end")
        entry.insert(0, text)
        entry.configure(state=previous)
