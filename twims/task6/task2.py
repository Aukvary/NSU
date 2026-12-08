from utils import load_data
import argparse
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class RegressionResult:
    coefficients: pd.Series
    residuals: pd.Series
    sigma_squared: float
    covariance: pd.DataFrame


def fit_regression(
    X: pd.DataFrame, y: pd.Series, features: list[str]
) -> RegressionResult:
    names = ["intercept", *features]
    design = np.column_stack((np.ones(len(X)), X[features].to_numpy(dtype=float)))
    target = y.to_numpy(dtype=float)
    degrees_of_freedom = len(X) - len(names)
    if degrees_of_freedom <= 0:
        raise ValueError("The model needs more observations than coefficients.")

    if np.linalg.matrix_rank(design) != len(names):
        raise ValueError("The design matrix is rank deficient.")

    t = design.T
    coefficients = np.linalg.inv(t @ design) @ t @ target

    residuals = target - design @ coefficients
    sigma_squared = float(residuals @ residuals / degrees_of_freedom)

    _, triangular = np.linalg.qr(design, mode="reduced")
    inverse = np.linalg.solve(triangular, np.eye(len(names)))
    covariance = sigma_squared * (inverse @ inverse.T)
    return RegressionResult(
        coefficients=pd.Series(coefficients, index=names, name="coefficient"),
        residuals=pd.Series(residuals, index=y.index, name="residual"),
        sigma_squared=sigma_squared,
        covariance=pd.DataFrame(covariance, index=names, columns=names),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fit OLS to the house price data.")
    parser.add_argument("features", nargs="*", help="Preprocessed feature names")
    args = parser.parse_args()
    X, y, numeric, categorical = load_data()
    model = fit_regression(X, y, args.features or numeric + categorical)
    print(model.coefficients.to_string())
    print("\nFirst five residuals:")
    print(model.residuals.head().to_string())
    print(f"Residual variance: {model.sigma_squared:.6f}")
