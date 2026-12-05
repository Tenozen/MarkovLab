"""Small reusable widgets used by several tabs.

Each class INHERITS from ttk.Frame (a Tkinter widget that can contain
other widgets) and adds one job:

    ChartArea     a Matplotlib figure embedded in the window
    ResultTable   a scrollable table (ttk.Treeview) for numbers
    MessageLabel  one line of feedback: errors in red, success in green
    MatrixEditor  a grid of entry boxes for a transition matrix

Inheriting from ttk.Frame means each of them can be placed in a window
exactly like a built-in widget (``widget.pack(...)``, ``widget.grid(...)``)
- the same "is a" relationship Kalb ch. 10 shows with pygwidgets.
"""

import math
import tkinter as tk
from tkinter import ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from markovlab.exceptions import InvalidParameterError
from markovlab.gui import style
from markovlab.number_parsing import parse_number
from markovlab.transition_matrix import TransitionMatrix


class ChartArea(ttk.Frame):
    """A Matplotlib Figure shown inside the Tkinter window.

    The figure is created once; redrawing reuses it (``axes()`` clears and
    returns the drawing area, ``refresh()`` repaints). This is how the
    distribution slider can redraw instantly without opening new windows.
    """

    def __init__(self, parent, width=6.0, height=3.6):
        super().__init__(parent, style="Card.TFrame", padding=2)
        # matplotlib.figure.Figure (not pyplot): no hidden global state.
        self._figure = Figure(figsize=(width, height), dpi=100,
                              facecolor=style.PANEL, layout="constrained")
        self._axes = self._figure.add_subplot(1, 1, 1)
        self._canvas = FigureCanvasTkAgg(self._figure, master=self)
        self._canvas.get_tk_widget().pack(fill="both", expand=True)

    def axes(self):
        """The drawing area, cleared and ready for a chart function."""
        self._axes.clear()
        self._axes.set_axis_on()
        return self._axes

    @property
    def figure(self):
        return self._figure

    def refresh(self):
        """Repaint the figure on screen."""
        self._canvas.draw_idle()

    def draw_now(self):
        """Repaint immediately (used by tests and screenshots)."""
        self._canvas.draw()


class ResultTable(ttk.Frame):
    """A read-only table with column headings and a vertical scrollbar."""

    def __init__(self, parent, height=8):
        super().__init__(parent)
        self._tree = ttk.Treeview(self, show="headings", height=height,
                                  selectmode="browse")
        scrollbar = ttk.Scrollbar(self, orient="vertical",
                                  command=self._tree.yview)
        self._tree.configure(yscrollcommand=scrollbar.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    @property
    def tree(self):
        return self._tree

    def set_columns(self, headings, widths=None):
        self._tree.configure(columns=[str(i) for i in range(len(headings))])
        for i, heading in enumerate(headings):
            width = widths[i] if widths else 90
            self._tree.heading(str(i), text=heading)
            self._tree.column(str(i), width=width, anchor="center",
                              stretch=True)

    def set_rows(self, rows):
        self._tree.delete(*self._tree.get_children())
        for index, row in enumerate(rows):
            self._tree.insert("", "end", iid=str(index), values=row)

    def select_row(self, index):
        iid = str(index)
        if self._tree.exists(iid):
            self._tree.selection_set(iid)
            self._tree.see(iid)

    def row_count(self):
        return len(self._tree.get_children())


def wrap_to_width(label):
    """Make a label re-wrap its text whenever its width changes.

    Tk labels wrap at a fixed number of pixels; binding to <Configure>
    (sent when the widget is resized) keeps long texts inside the window
    on small screens as well as large ones.
    """
    label.bind("<Configure>",
               lambda event: label.configure(wraplength=max(200, event.width - 8)))


class MessageLabel(ttk.Label):
    """One line of feedback below a form (instead of a popup window)."""

    def __init__(self, parent, wraplength=420):
        super().__init__(parent, text="", wraplength=wraplength,
                         justify="left")

    def show_error(self, text):
        self.configure(text=text, style="Error.TLabel")

    def show_success(self, text):
        self.configure(text=text, style="Success.TLabel")

    def show_info(self, text):
        self.configure(text=text, style="Muted.TLabel")

    def clear(self):
        self.configure(text="")

    @property
    def text(self):
        return str(self.cget("text"))


class MatrixEditor(ttk.Frame):
    """A table of entry boxes for P, with a live row-sum column.

    The editor only collects TEXT and turns it into numbers with the shared
    parser. Whether the matrix is valid is decided by TransitionMatrix
    (through MarkovModel / Workspace) when the user presses a button. The
    live "row sum" column is only a visual hint while typing.
    """

    CELL_WIDTH = 8

    def __init__(self, parent):
        super().__init__(parent)
        self._labels = []
        self._cells = []          # list of rows of tk.StringVar
        self._entries = []        # list of rows of ttk.Entry
        self._sum_labels = []
        self._editable = True

    # --- building the grid ---------------------------------------------
    def set_matrix(self, labels, rows):
        """Show ``rows`` (numbers or text) for the states ``labels``."""
        for child in self.winfo_children():
            child.destroy()
        self._labels = list(labels)
        self._cells, self._entries, self._sum_labels = [], [], []
        if not self._labels:
            return                      # nothing to show yet

        ttk.Label(self, text="from \\ to", style="Muted.TLabel").grid(
            row=0, column=0, padx=4, pady=2, sticky="e")
        for j, label in enumerate(self._labels):
            ttk.Label(self, text=label, style="Heading.TLabel").grid(
                row=0, column=j + 1, padx=2, pady=2)
        ttk.Label(self, text="row sum", style="Muted.TLabel").grid(
            row=0, column=len(self._labels) + 1, padx=6)

        for i, label in enumerate(self._labels):
            ttk.Label(self, text=label, style="Heading.TLabel").grid(
                row=i + 1, column=0, padx=4, pady=2, sticky="e")
            row_vars, row_entries = [], []
            for j in range(len(self._labels)):
                variable = tk.StringVar(value=self._format(rows[i][j]))
                entry = ttk.Entry(self, textvariable=variable,
                                  width=self.CELL_WIDTH, justify="center")
                entry.grid(row=i + 1, column=j + 1, padx=2, pady=2)
                variable.trace_add("write", lambda *args: self._update_sums())
                row_vars.append(variable)
                row_entries.append(entry)
            sum_label = ttk.Label(self, text="", width=9)
            sum_label.grid(row=i + 1, column=len(self._labels) + 1, padx=6)
            self._cells.append(row_vars)
            self._entries.append(row_entries)
            self._sum_labels.append(sum_label)
        self.set_editable(self._editable)
        self._update_sums()

    def _format(self, value):
        if isinstance(value, str):
            return value
        return "{:.10g}".format(value)

    # --- reading the grid ------------------------------------------------
    def get_rows(self):
        """Parse every cell; raise InvalidParameterError naming the cell."""
        rows = []
        for i, row_vars in enumerate(self._cells):
            row = []
            for j, variable in enumerate(row_vars):
                try:
                    row.append(parse_number(variable.get()))
                except InvalidParameterError as error:
                    raise InvalidParameterError(
                        "Row " + self._labels[i] + ", column " + self._labels[j]
                        + ": " + str(error))
            rows.append(row)
        return rows

    def get_texts(self):
        return [[variable.get() for variable in row] for row in self._cells]

    def row_sum_texts(self):
        """The texts shown in the 'row sum' column (used by the tests)."""
        return [str(label.cget("text")) for label in self._sum_labels]

    def set_cell(self, i, j, text):
        self._cells[i][j].set(text)

    @property
    def labels(self):
        return list(self._labels)

    # --- appearance --------------------------------------------------------
    def set_editable(self, editable):
        self._editable = editable
        state = "normal" if editable else "disabled"
        for row in self._entries:
            for entry in row:
                entry.configure(state=state)

    def _update_sums(self):
        """Show each row's sum: green if it is 1, red otherwise."""
        for row_vars, sum_label in zip(self._cells, self._sum_labels):
            try:
                total = math.fsum(parse_number(v.get()) for v in row_vars)
            except InvalidParameterError:
                sum_label.configure(text="?", style="Error.TLabel")
                continue
            ok = abs(total - 1.0) <= TransitionMatrix.TOLERANCE
            # 8 significant digits, so a sum such as 0.99999 is not
            # rounded to a misleading red "1".
            sum_label.configure(text="{:.8g}".format(total),
                                style="Success.TLabel" if ok else "Error.TLabel")
