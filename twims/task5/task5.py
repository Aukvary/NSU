import numpy as np
import matplotlib.pyplot as plt
from generators import sample_pareto, sample_cauchy, sample_normal


def make_walks(step_fn, n, k_traj):
    steps = step_fn(n * k_traj).reshape(k_traj, n)
    walks = np.zeros((k_traj, n + 1))
    walks[:, 1:] = np.cumsum(steps, axis=1)
    return walks


n = 10000
k_traj = 6
ks = np.arange(n + 1)

fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))

w_norm = make_walks(sample_normal, n, k_traj)
for i in range(k_traj):
    axes[0].plot(ks, w_norm[i], lw=0.9)
axes[0].set_title("Нормальные шаги (Задача 3)")

w_par = make_walks(sample_pareto, n, k_traj)
for i in range(k_traj):
    axes[1].plot(ks, w_par[i], lw=0.9)
axes[1].plot(ks, 3.0 * ks, "k--", lw=2, label="E[S_k] = 3k")
axes[1].set_title("Шаги Парето")
axes[1].legend()

w_cauchy = make_walks(sample_cauchy, n, k_traj)
for i in range(k_traj):
    axes[2].plot(ks, w_cauchy[i], lw=0.9)
axes[2].set_title("Шаги Коши")

plt.tight_layout()
plt.show()
