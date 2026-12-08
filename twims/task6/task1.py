from utils import load_data

if __name__ == "__main__":
    X_processed, y_target, num_features, cat_features = load_data()
    print("Shape:", X_processed.shape)
    print("Numeric features:", num_features)
    print("Categorical dummy features:", cat_features)
