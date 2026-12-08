from math import sqrt

import pandas as pd
from scipy.stats import norm

from task2 import RegressionResult, fit_regression
from utils import load_data


def coefficient_test(model: RegressionResult, name: str) -> tuple[float, float, float]:
    variance = float(model.covariance.loc[name, name])
    coefficient = float(model.coefficients[name])
    if variance == 0:
        raise ValueError("The significance test requires a positive standard error.")
    z_score = coefficient / sqrt(variance)
    return variance, z_score, float(2 * norm.sf(abs(z_score)))


def backward_elimination(
    X: pd.DataFrame,
    y: pd.Series,
    numeric: list[str],
    categorical: list[str],
) -> tuple[RegressionResult, list[tuple[str, float]]]:
    remaining = numeric.copy()
    removed = []
    while True:
        model = fit_regression(X, y, remaining + categorical)
        if not remaining:
            return model, removed

        p_values = {name: coefficient_test(model, name)[2] for name in remaining}
        worst = max(p_values, key=p_values.__getitem__)
        if p_values[worst] < 0.05:
            return model, removed

        removed.append((worst, p_values[worst]))
        remaining.remove(worst)


if __name__ == "__main__":
    X, y, numeric, categorical = load_data()
    model, removed = backward_elimination(X, y, numeric, categorical)
    print("Removed numeric features:")
    for name, p_value in removed:
        print(f"  {name}: p = {p_value:.6g}")
    print("\nFinal model:")
    summary = model.coefficients.to_frame()
    summary[["variance", "z", "p_value"]] = [
        coefficient_test(model, name) for name in summary.index
    ]
    print(summary.to_string())
    print(f"Residual variance: {model.sigma_squared:.6f}")
