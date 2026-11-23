import numpy as np
import matplotlib.pyplot as plt
from generators import (
    f_task2,
    sample_rademacher,
    sample_exponential,
    sample_normal,
    sample_task2,
)


def simulate_walk(step_fn, n, N):
    steps = step_fn(n * N).reshape(N, n)
    walks = np.zeros((N, n + 1))
    walks[:, 1:] = np.cumsum(steps, axis=1)
    return walks, steps


grid = np.linspace(0, 1, 200001)
pdf_vals = f_task2(grid)
mu_t2 = float(np.trapezoid(grid * pdf_vals, grid))
var_t2 = float(np.trapezoid((grid - mu_t2) ** 2 * pdf_vals, grid))

cases = [
    ("±1 (p=0.5)", lambda m: sample_rademacher(m, 0.5), 0.0, 1.0),
    ("±1 (p=0.55)", lambda m: sample_rademacher(m, 0.55), 0.1, 0.99),
    ("Показательное (λ=1)", lambda m: sample_exponential(m, 1.0), 1.0, 1.0),
    ("Нормальное N(0,1)", sample_normal, 0.0, 1.0),
    ("Задача 2", sample_task2, mu_t2, var_t2),
]

N = 2000
n = 10000
ks = np.arange(n + 1)

fig1, axes1 = plt.subplots(2, 3, figsize=(15, 8))
fig2, axes2 = plt.subplots(2, 3, figsize=(15, 8))
axes1 = axes1.ravel()
axes2 = axes2.ravel()

exp_steps = None

for idx, (name, fn, mu, var) in enumerate(cases):
    walks, steps = simulate_walk(fn, n, N)
    if "Показательное" in name:
        exp_steps = steps

    for i in range(12):
        axes1[idx].plot(ks, walks[i], lw=0.7, alpha=0.6)
    axes1[idx].plot(ks, ks * mu, "k--", lw=2, label="Теор. kμ")
    axes1[idx].plot(ks, walks.mean(axis=0), "r-", lw=1.5, label="Выб. среднее")
    axes1[idx].set_title(name)
    axes1[idx].legend(fontsize=8)

    sample_std = walks.std(axis=0, ddof=1)
    axes2[idx].plot(ks, sample_std, label="Выб. std")
    axes2[idx].plot(ks, np.sqrt(var * ks), "r--", lw=2, label="Теор. σ√k")
    axes2[idx].set_title(f"{name}: разброс")
    axes2[idx].legend(fontsize=8)

axes1[-1].axis("off")
axes2[-1].axis("off")
fig1.tight_layout()
fig2.tight_layout()

walks_exp = np.zeros((N, n + 1))
walks_exp[:, 1:] = np.cumsum(exp_steps, axis=1)
walks_centered = np.zeros((N, n + 1))
walks_centered[:, 1:] = np.cumsum(exp_steps - 1.0, axis=1)

fig3, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12, 4.5))
for i in range(12):
    ax_l.plot(ks, walks_exp[i], lw=0.7, alpha=0.6)
    ax_r.plot(ks, walks_centered[i], lw=0.7, alpha=0.6)
ax_l.plot(ks, ks, "k--", lw=2)
ax_r.plot(ks, np.zeros_like(ks), "k--", lw=2)
ax_l.set_title("Шаги ξ_k (E = k, std = √k)")
ax_r.set_title("Шаги ξ_k - 1 (E = 0, std = √k)")
fig3.tight_layout()

print(
    f"{'Распределение':<22} | {'n':>5} | {'Теор. E':>9} | {'Выб. E':>9} | {'Теор. std':>9} | {'Выб. std':>9}"
)
print("-" * 78)
for name, fn, mu, var in cases:
    for n_check in (100, 10000):
        w, _ = simulate_walk(fn, n_check, N)
        end = w[:, -1]
        print(
            f"{name:<22} | {n_check:>5} | {n_check * mu:>9.3f} | {end.mean():>9.3f} | "
            f"{np.sqrt(n_check * var):>9.3f} | {end.std(ddof=1):>9.3f}"
        )

plt.show()
