import numpy as np
import matplotlib.pyplot as plt
from generators import f_task2, sample_task2, sample_normal

grid = np.linspace(0, 1, 200001)
pdf_vals = f_task2(grid)
mu = float(np.trapezoid(grid * pdf_vals, grid))
sigma = float(np.sqrt(np.trapezoid((grid - mu) ** 2 * pdf_vals, grid)))

xs = np.linspace(-4, 4, 400)
norm_pdf = np.exp(-0.5 * xs**2) / np.sqrt(2 * np.pi)

N_fixed = 5000
ns = [1, 2, 10, 100]

fig1, axes1 = plt.subplots(2, 2, figsize=(11, 8))
for ax, n in zip(axes1.ravel(), ns):
    steps = sample_task2(n * N_fixed).reshape(N_fixed, n)
    eta = (steps.sum(axis=1) - n * mu) / (sigma * np.sqrt(n))
    ax.hist(eta, bins=40, range=(-4, 4), density=True, alpha=0.6, edgecolor="black")
    ax.plot(xs, norm_pdf, "r-", lw=2)
    ax.set_xlim(-4, 4)
    ax.set_ylim(0, 0.55)
    ax.set_title(f"Задача 2: n = {n}, N = {N_fixed}")
fig1.tight_layout()

fig2, (ax_small, ax_large, ax_norm) = plt.subplots(1, 3, figsize=(14, 4.5))
for ax, N_var in [(ax_small, 400), (ax_large, 50000)]:
    steps = sample_task2(10 * N_var).reshape(N_var, 10)
    eta = (steps.sum(axis=1) - 10 * mu) / (sigma * np.sqrt(10))
    ax.hist(eta, bins=40, range=(-4, 4), density=True, alpha=0.6, edgecolor="black")
    ax.plot(xs, norm_pdf, "r-", lw=2)
    ax.set_xlim(-4, 4)
    ax.set_ylim(0, 0.55)
    ax.set_title(f"n = 10, N = {N_var}")

eta_norm = sample_normal(N_fixed)
ax_norm.hist(
    eta_norm, bins=40, range=(-4, 4), density=True, alpha=0.6, edgecolor="black"
)
ax_norm.plot(xs, norm_pdf, "r-", lw=2)
ax_norm.set_xlim(-4, 4)
ax_norm.set_ylim(0, 0.55)
ax_norm.set_title(f"Нормальные шаги: n = 1, N = {N_fixed}")
fig2.tight_layout()

plt.show()
