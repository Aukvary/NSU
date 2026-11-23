import numpy as np

rng = np.random.default_rng()


def uniform_open(size):
    u = rng.random(size)
    mask = u == 0.0
    while np.any(mask):
        u[mask] = rng.random(np.sum(mask))
        mask = u == 0.0
    return u


def sample_rademacher(size, p=0.5):
    u = rng.random(size)
    return np.where(u < p, 1.0, -1.0)


def sample_exponential(size, lam=1.0):
    u = uniform_open(size)
    return -np.log(u) / lam


def sample_normal(size):
    m = (size + 1) // 2
    u = uniform_open(m)
    v = rng.random(m)
    r = np.sqrt(-2.0 * np.log(u))
    z1 = r * np.cos(2.0 * np.pi * v)
    z2 = r * np.sin(2.0 * np.pi * v)
    return np.concatenate([z1, z2])[:size]


def sample_pareto(size):
    u = uniform_open(size)
    return u ** (-2.0 / 3.0)


def sample_cauchy(size):
    u = uniform_open(size)
    return np.tan(np.pi * (u - 0.5))


def f_task2(x):
    x = np.asarray(x, dtype=float)
    res = np.zeros_like(x)
    mask = (x > 0.0) & (x < 1.0)
    xm = x[mask]
    res[mask] = (1.0 + xm + np.sin(3.0 * np.pi * xm) ** 2) / 2.0
    return res


def sample_task2(size, return_trials=False):
    accepted = []
    all_u, all_v, all_ok = [], [], []
    total = 0
    while total < size:
        batch = max(size - total, 1000)
        u = uniform_open(batch)
        v = 1.5 * rng.random(batch)
        ok = v <= f_task2(u)
        accepted.append(u[ok])
        total += int(np.sum(ok))
        if return_trials:
            all_u.append(u)
            all_v.append(v)
            all_ok.append(ok)
    sample = np.concatenate(accepted)[:size]
    if return_trials:
        return (
            sample,
            np.concatenate(all_u),
            np.concatenate(all_v),
            np.concatenate(all_ok),
        )
    return sample


if __name__ == "__main__":
    print(uniform_open(10))
