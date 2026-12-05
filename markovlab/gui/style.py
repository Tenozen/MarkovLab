"""Colours, fonts and ttk styles for the MarkovLab window.

Keeping every colour here means the look of the program can be changed in
one file, and the charts and widgets stay consistent with each other.
"""

# Tkinter is imported inside the functions below, so that the colour
# constants can be used (e.g. by charts.py in the tests) even on a Python
# installation without Tkinter.

# --- general palette -----------------------------------------------------
BACKGROUND = "#f4f6f9"      # window background
PANEL = "#ffffff"           # cards / chart background
BORDER = "#d9dee7"
TEXT = "#1f2933"
MUTED_TEXT = "#5f6b7a"
ACCENT = "#2f6fde"          # buttons, current distribution
ACCENT_DARK = "#2459b8"
ERROR = "#c0392b"
SUCCESS = "#1e8449"

# --- chart colours ---------------------------------------------------------
CURRENT_COLOR = ACCENT      # pi_k in the distribution explorer
PREVIOUS_COLOR = "#b8c0cc"  # pi_{k-1}: the gray comparison bars
THEORY_COLOR = "#7a8594"    # theoretical bars in the Monte Carlo comparison

# One colour per state (cycled if a model has more states than colours),
# so that a state has the same colour in every chart.
STATE_COLORS = ["#2f6fde", "#e8772e", "#2e9e5b", "#c23b3b", "#8a5cc2",
                "#8c6d4f", "#d45fa6", "#1aa3b8", "#b5a42a", "#5f6b7a"]


def state_color(index):
    """Colour for the state at position ``index`` of a model."""
    return STATE_COLORS[index % len(STATE_COLORS)]


def configure_styles(root):
    """Set fonts and ttk styles once, when the main window is created."""
    from tkinter import font as tkfont
    from tkinter import ttk
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")          # flat, looks the same on every OS

    default_font = tkfont.nametofont("TkDefaultFont")
    default_font.configure(size=10)
    tkfont.nametofont("TkTextFont").configure(size=10)
    family = default_font.actual("family")

    root.configure(background=BACKGROUND)
    style.configure(".", background=BACKGROUND, foreground=TEXT,
                    font=(family, 10))
    style.configure("TFrame", background=BACKGROUND)
    style.configure("Card.TFrame", background=PANEL, relief="solid",
                    borderwidth=1)
    style.configure("TLabel", background=BACKGROUND, foreground=TEXT)
    style.configure("Card.TLabel", background=PANEL)
    style.configure("Muted.TLabel", foreground=MUTED_TEXT)
    style.configure("Title.TLabel", font=(family, 15, "bold"))
    style.configure("Heading.TLabel", font=(family, 11, "bold"))
    style.configure("Big.TLabel", font=(family, 12))
    style.configure("Error.TLabel", foreground=ERROR)
    style.configure("Success.TLabel", foreground=SUCCESS)
    style.configure("TLabelframe", background=BACKGROUND, bordercolor=BORDER)
    style.configure("TLabelframe.Label", background=BACKGROUND,
                    foreground=TEXT, font=(family, 10, "bold"))
    style.configure("TButton", padding=(10, 4))
    style.configure("Accent.TButton", background=ACCENT, foreground="white",
                    bordercolor=ACCENT_DARK, padding=(12, 5),
                    font=(family, 10, "bold"))
    style.map("Accent.TButton",
              background=[("disabled", "#9db7e8"), ("active", ACCENT_DARK)],
              foreground=[("disabled", "#f0f0f0")])
    style.configure("Toolbar.TFrame", background="#e8ecf2")
    style.configure("Toolbar.TButton", padding=(8, 3))
    style.configure("Status.TLabel", background="#e8ecf2",
                    foreground=MUTED_TEXT, padding=(8, 3))
    style.configure("Treeview", rowheight=24, background=PANEL,
                    fieldbackground=PANEL)
    style.configure("Treeview.Heading", font=(family, 10, "bold"))
    style.map("Treeview", background=[("selected", ACCENT)],
              foreground=[("selected", "white")])
    style.configure("TNotebook", background=BACKGROUND)
    style.configure("TNotebook.Tab", padding=(14, 6))
    style.configure("Horizontal.TProgressbar", background=ACCENT)
    return style


def heading_font():
    """Bold font for a plain tk widget (e.g. a Text), which ttk cannot style."""
    from tkinter import font as tkfont
    family = tkfont.nametofont("TkDefaultFont").actual("family")
    return (family, 11, "bold")


def text_font(size=11):
    """Regular font of the given size for a plain tk widget."""
    from tkinter import font as tkfont
    family = tkfont.nametofont("TkDefaultFont").actual("family")
    return (family, size)

