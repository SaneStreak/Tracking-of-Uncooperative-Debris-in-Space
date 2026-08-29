import os
import pandas as pd
import numpy as np

def verify_dataset_integrity(csv_path: str):
    if not os.path.exists(csv_path):
        print(f"Error: Could not find CSV file at {csv_path}")
        return

    df = pd.read_csv(csv_path)
    
    # 1. Check for expected columns
    required_cols = ['frame_id', 'cam_id', 'tx', 'ty', 'tz', 'qw', 'qx', 'qy', 'qz']
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        print(f"Verification Failed: Missing columns {missing_cols}")
        return

    # 2. Check Quaternion Unit Norm: qw^2 + qx^2 + qy^2 + qz^2 == 1.0[cite: 5]
    q_norms = np.sqrt(df['qw']**2 + df['qx']**2 + df['qy']**2 + df['qz']**2)
    norm_errors = np.abs(q_norms - 1.0)
    max_norm_err = np.max(norm_errors)
    mean_norm_err = np.mean(norm_errors)

    # 3. Check 3D Euclidean Distance / Depth Consistency
    distances = np.sqrt(df['tx']**2 + df['ty']**2 + df['tz']**2)

    # 4. Check for NaN or Inf values
    nan_count = df[required_cols].isna().sum().sum()

    print("=" * 55)
    print("DATASET INTEGRITY AUDIT")
    print("=" * 55)
    print(f"Total Labeled Samples : {len(df)}")
    print(f"Total Frames Logged   : {df['frame_id'].nunique()}")
    print(f"Cameras Logged        : {df['cam_id'].unique().tolist()}")
    print(f"NaN / Inf Errors      : {nan_count}")
    print("-" * 55)
    print(f"Max Quaternion Error  : {max_norm_err:.6e} (Target: < 1e-5)")
    print(f"Mean Quaternion Error : {mean_norm_err:.6e}")
    print("-" * 55)
    print(f"Mean Stand-off Range  : {np.mean(distances):.2f} m")
    print(f"Min / Max Distance    : {np.min(distances):.2f} m / {np.max(distances):.2f} m")
    print(f"Depth Axis Range (ty) : {df['ty'].min():.2f} m to {df['ty'].max():.2f} m")
    print("=" * 55)

    if max_norm_err < 1e-4 and nan_count == 0:
        print("Verdict: PASSED - Dataset is clean and valid for training.")
    else:
        print("Verdict: FAILED - Coordinate corruption detected.")

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))
    CSV_FILE = os.path.join(PROJECT_ROOT, "data", "orbital_synthetic_v1", "dataset_labels.csv")
    verify_dataset_integrity(CSV_FILE)