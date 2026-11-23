import numpy as np
import matplotlib.pyplot as plt
from generators import (
    sample_rademacher,
    sample_exponential,
    sample_normal,
    sample_pareto,
    sample_cauchy,
)


def plot_window_hist(ax, sample, bins, x_range, pdf_fn, title):
    counts, edges = np.histogram(sample, bins=bins, range=x_range)
    widths = np.diff(edges)
    heights = counts / (len(sample) * widths)
    ax.bar(
        edges[:-1], heights, width=widths, align="edge", alpha=0.6, edgecolor="black"
    )
    xs = np.linspace(x_range[0], x_range[1], 500)
    ax.plot(xs, pdf_fn(xs), "r-", lw=2)
    ax.set_title(title)


n = 20000
p = 0.35
lam = 1.5

fig, axes = plt.subplots(2, 3, figsize=(15, 8))

s_rad = sample_rademacher(n, p=p)
freqs = [np.mean(s_rad == -1), np.mean(s_rad == 1)]
axes[0, 0].bar([-1, 1], freqs, width=0.4, alpha=0.6, label="Выборка")
axes[0, 0].plot([-1, 1], [1 - p, p], "ro", ms=8, label="Теория")
axes[0, 0].set_xticks([-1, 1])
axes[0, 0].set_title(f"Дискретное (p={p})")
axes[0, 0].legend()

s_exp = sample_exponential(n, lam=lam)
plot_window_hist(
    axes[0, 1],
    s_exp,
    40,
    (0, 6 / lam),
    lambda x: lam * np.exp(-lam * x),
    f"Показательное (λ={lam})",
)

s_norm = sample_normal(n)
plot_window_hist(
    axes[0, 2],
    s_norm,
    40,
    (-4, 4),
    lambda x: np.exp(-0.5 * x**2) / np.sqrt(2 * np.pi),
    "Нормальное N(0, 1)",
)

s_par = sample_pareto(n)
plot_window_hist(
    axes[1, 0], s_par, 45, (1, 10), lambda x: 1.5 * x ** (-2.5), "Парето [1, 10]"
)

s_cauchy = sample_cauchy(n)
plot_window_hist(
    axes[1, 1],
    s_cauchy,
    50,
    (-10, 10),
    lambda x: 1.0 / (np.pi * (1.0 + x**2)),
    "Коши [-10, 10]",
)

axes[1, 2].axis("off")
plt.tight_layout()
plt.show()
