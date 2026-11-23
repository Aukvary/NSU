import numpy as np
import matplotlib.pyplot as plt
from generators import f_task2, sample_task2

_, u_demo, v_demo, ok_demo = sample_task2(400, return_trials=True)
u_demo, v_demo, ok_demo = u_demo[:500], v_demo[:500], ok_demo[:500]

sample, u_all, _, ok_all = sample_task2(20000, return_trials=True)
accept_rate = np.mean(ok_all)
print(f"Теоретическая доля принятых: {2 / 3:.4f}")
print(f"Выборочная доля принятых:    {accept_rate:.4f}")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

xs = np.linspace(0, 1, 400)
ax1.plot(xs, f_task2(xs), "k-", lw=2, label="f(x)")
ax1.scatter(u_demo[ok_demo], v_demo[ok_demo], s=14, c="tab:green", label="Принятые")
ax1.scatter(
    u_demo[~ok_demo],
    v_demo[~ok_demo],
    s=14,
    c="tab:red",
    alpha=0.6,
    label="Отброшенные",
)
ax1.set_xlim(0, 1)
ax1.set_ylim(0, 1.55)
ax1.set_title("Метод отбора (пробные точки)")
ax1.legend()

ax2.hist(sample, bins=40, range=(0, 1), density=True, alpha=0.6, edgecolor="black")
ax2.plot(xs, f_task2(xs), "r-", lw=2)
ax2.set_title("Гистограмма выборки и плотность f(x)")

plt.tight_layout()
plt.show()
