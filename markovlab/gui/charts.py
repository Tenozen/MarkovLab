"""Drawing functions for the MarkovLab charts.

Every function receives a Matplotlib ``Axes`` object and the numbers to
show, and only draws. None of them computes probabilities: the numbers
come from the domain classes (MarkovModel and the experiments).

Why plain functions and not a class? A function that draws one picture
has no data of its own to look after between calls, so a class would add
nothing (Phase 1 spec; Meyer OOSC 22.2). It also means these functions
need no window at all - the tests draw on an off-screen Figure.
"""

from markovlab.gui.style import (CURRENT_COLOR, MUTED_TEXT, PREVIOUS_COLOR,
                                 THEORY_COLOR, state_color)


def _finish_axes(ax):
    """Common look: light grid behind the data, no top/right frame lines."""
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#e3e7ee", linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def show_message(ax, text):
    """An empty chart with a centred message (e.g. 'Run an experiment')."""
    ax.clear()
    ax.set_axis_off()
    ax.text(0.5, 0.5, text, ha="center", va="center", fontsize=11,
            color=MUTED_TEXT, wrap=True, transform=ax.transAxes)


# ----------------------------------------------------------------------
def draw_transition_matrix(ax, labels, rows):
    """Heat map of P: row = from-state, column = to-state, value printed."""
    ax.clear()
    size = len(labels)
    image = ax.imshow(rows, cmap="Blues", vmin=0.0, vmax=1.0, aspect="auto")
    ax.set_xticks(range(size))
    ax.set_yticks(range(size))
    tilt = size > 4 or max(len(label) for label in labels) > 6
    ax.set_xticklabels(labels, rotation=30 if tilt else 0,
                       ha="right" if tilt else "center")
    ax.set_yticklabels(labels)
    ax.set_xlabel("to state (next step)")
    ax.set_ylabel("from state (now)")
    ax.set_title("Transition matrix P", fontsize=11)
    if size <= 10:
        for i in range(size):
            for j in range(size):
                value = rows[i][j]
                ax.text(j, i, "{:.3g}".format(value), ha="center",
                        va="center", fontsize=9 if size > 6 else 10,
                        color="white" if value > 0.6 else "#1f2933")
    return image


# ----------------------------------------------------------------------
def draw_distribution(ax, labels, current, previous, step, initial_state):
    """Bar chart of pi_k, with pi_{k-1} as gray comparison bars.

    ``current`` and ``previous`` are lists in the order of ``labels``.
    ``previous`` is None at k = 0, where no earlier step exists; then the
    gray bars and their legend entry are left out.
    The y-axis is always 0..1, so heights can be compared between steps.
    """
    ax.clear()
    positions = list(range(len(labels)))
    if previous is not None:
        width = 0.38
        ax.bar([x - width / 2 for x in positions], previous, width,
               color=PREVIOUS_COLOR, label="previous step  π$_{%d}$" % (step - 1))
        current_x = [x + width / 2 for x in positions]
    else:
        width = 0.6
        current_x = positions
    bars = ax.bar(current_x, current, width, color=CURRENT_COLOR,
                  label="current step  π$_{%d}$" % step)
    for bar, value in zip(bars, current):
        inside = value > 0.9
        ax.text(bar.get_x() + bar.get_width() / 2,
                value - 0.02 if inside else value + 0.015,
                "{:.4f}".format(value), ha="center",
                va="top" if inside else "bottom", fontsize=9,
                color="white" if inside else "#1f2933", fontweight="bold")
    ax.set_xticks(positions)
    ax.set_xticklabels(labels)
    ax.set_ylim(0.0, 1.0)
    ax.set_ylabel("probability")
    ax.set_xlabel("state")
    ax.set_title("Distribution after k = %d step%s   (X$_0$ = %s)"
                 % (step, "" if step == 1 else "s", initial_state), fontsize=11)
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    _finish_axes(ax)
    return bars


# ----------------------------------------------------------------------
def draw_path(ax, labels, path):
    """Time line of one sample path: time step k across, state up."""
    ax.clear()
    index_of = {label: i for i, label in enumerate(labels)}
    steps = list(range(len(path)))
    levels = [index_of[label] for label in path]
    show_markers = len(path) <= 80
    ax.plot(steps, levels, color="#9aa5b4", linewidth=1.2, zorder=1)
    if show_markers:
        colors = [state_color(level) for level in levels]
        ax.scatter(steps, levels, c=colors, s=46, zorder=2,
                   edgecolors="white", linewidths=0.8)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    ax.set_ylim(-0.5, len(labels) - 0.5)
    ax.set_xlabel("time step k")
    ax.set_title("One random sample path  X$_0$, X$_1$, …, X$_n$",
                 fontsize=11)
    if len(path) <= 25:
        ax.set_xticks(steps)
    _finish_axes(ax)
    ax.grid(axis="x", color="#eef1f5", linewidth=0.6)


# ----------------------------------------------------------------------
def draw_comparison(ax, labels, empirical, theoretical, standard_errors,
                    replicates, n_steps):
    """Empirical frequencies of X_n (with +-2 SE whiskers) next to pi_n."""
    ax.clear()
    positions = list(range(len(labels)))
    width = 0.38
    ax.bar([x - width / 2 for x in positions], theoretical, width,
           color=THEORY_COLOR, alpha=0.55, label="theory  π$_n$ (exact)")
    ax.bar([x + width / 2 for x in positions], empirical, width,
           color=CURRENT_COLOR, label="empirical  count / R")
    ax.errorbar([x + width / 2 for x in positions], empirical,
                yerr=[2 * se for se in standard_errors], fmt="none",
                ecolor="#1f2933", elinewidth=1, capsize=4,
                label="±2 standard errors")
    ax.set_xticks(positions)
    ax.set_xticklabels(labels)
    ax.set_ylim(0.0, 1.0)
    ax.set_ylabel("probability of X$_n$ = state")
    ax.set_title("Final state after n = %d steps: %d runs vs theory"
                 % (n_steps, replicates), fontsize=11)
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    _finish_axes(ax)


# ----------------------------------------------------------------------
def draw_convergence(ax, labels, runs, frequencies, theoretical,
                     bands=None, log_scale=True):
    """Running empirical frequencies against the number of runs r.

    ``frequencies[label]`` and ``bands[label]`` are lists matching
    ``runs``; ``bands`` holds the standard error at each r (or None to
    hide the shaded +-2 SE funnel). The horizontal axis is the number of
    INDEPENDENT RUNS r - not the time step of the chain.
    """
    ax.clear()
    for index, label in enumerate(labels):
        color = state_color(index)
        pi = theoretical[label]
        ax.plot(runs, frequencies[label], color=color, linewidth=1.6,
                label=label)
        ax.axhline(pi, color=color, linestyle="--", linewidth=1.0, alpha=0.9)
        if bands is not None:
            low = [max(0.0, pi - 2 * se) for se in bands[label]]
            high = [min(1.0, pi + 2 * se) for se in bands[label]]
            ax.fill_between(runs, low, high, color=color, alpha=0.10,
                            linewidth=0)
    use_log = log_scale and len(runs) > 0 and runs[-1] > 1
    if use_log:
        ax.set_xscale("log")
    ax.set_xlim(1, max(runs[-1], 2) if runs else 2)
    ax.set_ylim(0.0, 1.0)
    ax.set_xlabel("number of independent runs r" + ("  (log scale)" if use_log else ""))
    ax.set_ylabel("empirical frequency of X$_n$ = state")
    ax.set_title("Running frequencies settle at π$_n$ (dashed lines)",
                 fontsize=11)
    ax.legend(loc="best", frameon=True, framealpha=0.85, fontsize=9,
              ncol=min(4, len(labels)))
    _finish_axes(ax)
