"""Tests for the chart functions (gui/charts.py), drawn off-screen.

These need Matplotlib but no window: each test draws on a Figure that is
never shown. They are skipped if Matplotlib is not installed.
"""

import unittest

try:
    from matplotlib.figure import Figure
    from markovlab.gui import charts
    from markovlab.gui.style import CURRENT_COLOR, PREVIOUS_COLOR
    HAVE_MATPLOTLIB = True
except ImportError:
    HAVE_MATPLOTLIB = False

from markovlab.examples import build_weather_model
from markovlab.experiments import MonteCarloExperiment


def bar_heights(ax):
    return [round(patch.get_height(), 12) for patch in ax.patches]


@unittest.skipUnless(HAVE_MATPLOTLIB, "Matplotlib is not installed")
class DistributionChartTests(unittest.TestCase):

    def setUp(self):
        self.ax = Figure().add_subplot(1, 1, 1)
        self.labels = ["Sunny", "Cloudy", "Rainy"]

    def test_step_zero_has_no_gray_bars(self):
        charts.draw_distribution(self.ax, self.labels, [1.0, 0.0, 0.0], None,
                                 0, "Sunny")
        self.assertEqual(bar_heights(self.ax), [1.0, 0.0, 0.0])
        legend_texts = [t.get_text() for t in self.ax.get_legend().get_texts()]
        self.assertEqual(len(legend_texts), 1)          # only "current"

    def test_later_step_shows_previous_in_gray(self):
        charts.draw_distribution(self.ax, self.labels, [0.57, 0.26, 0.17],
                                 [0.7, 0.2, 0.1], 2, "Sunny")
        heights = bar_heights(self.ax)
        self.assertEqual(heights[:3], [0.7, 0.2, 0.1])      # gray, drawn first
        self.assertEqual(heights[3:], [0.57, 0.26, 0.17])   # current
        colors = [patch.get_facecolor() for patch in self.ax.patches]
        from matplotlib.colors import to_rgba
        self.assertEqual(colors[0], to_rgba(PREVIOUS_COLOR))
        self.assertEqual(colors[3], to_rgba(CURRENT_COLOR))
        self.assertEqual(len(self.ax.get_legend().get_texts()), 2)

    def test_y_axis_is_always_zero_to_one(self):
        charts.draw_distribution(self.ax, self.labels, [0.2, 0.3, 0.5],
                                 [0.2, 0.3, 0.5], 7, "Rainy")
        self.assertEqual(self.ax.get_ylim(), (0.0, 1.0))


@unittest.skipUnless(HAVE_MATPLOTLIB, "Matplotlib is not installed")
class OtherChartTests(unittest.TestCase):

    def setUp(self):
        self.ax = Figure().add_subplot(1, 1, 1)

    def test_path_chart_plots_one_point_per_time_step(self):
        charts.draw_path(self.ax, ["A", "B"], ["A", "B", "B", "A"])
        line = self.ax.get_lines()[0]
        self.assertEqual(list(line.get_xdata()), [0, 1, 2, 3])
        self.assertEqual(list(line.get_ydata()), [0, 1, 1, 0])

    def test_transition_matrix_heat_map(self):
        model = build_weather_model()
        image = charts.draw_transition_matrix(self.ax, model.state_labels,
                                              model.matrix_rows())
        self.assertEqual(image.get_array().shape, (3, 3))

    def test_comparison_chart(self):
        charts.draw_comparison(self.ax, ["A", "B"], [0.4, 0.6], [0.5, 0.5],
                               [0.05, 0.05], 100, 3)
        self.assertEqual(bar_heights(self.ax), [0.5, 0.5, 0.4, 0.6])

    def test_convergence_chart_uses_runs_on_the_x_axis(self):
        experiment = MonteCarloExperiment(build_weather_model(), "Sunny", 3,
                                          500, seed=4)
        experiment.run()
        runs = experiment.convergence_runs()
        labels = list(experiment.model.state_labels)
        bands = {label: [experiment.standard_error(label, r) for r in runs]
                 for label in labels}
        charts.draw_convergence(self.ax, labels, runs,
                                experiment.convergence_frequencies(),
                                experiment.theoretical_probabilities(),
                                bands=bands, log_scale=True)
        self.assertIn("number of independent runs r", self.ax.get_xlabel())
        self.assertEqual(self.ax.get_xscale(), "log")
        frequency_lines = [line for line in self.ax.get_lines()
                           if len(line.get_xdata()) == len(runs)]
        self.assertEqual(len(frequency_lines), 3)
        self.assertEqual(list(frequency_lines[0].get_xdata()), runs)

    def test_message_chart(self):
        charts.show_message(self.ax, "Nothing yet")
        self.assertFalse(self.ax.axison)


if __name__ == "__main__":
    unittest.main()
