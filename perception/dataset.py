import os
import cv2
import torch
import pandas as pd
from torch.utils.data import Dataset, DataLoader

class OrbitalPoseDataset(Dataset):
    def __init__(self, csv_file, images_dir):
        self.df = pd.read_csv(csv_file)
        self.images_dir = images_dir

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        row = self.df.iloc[idx]
        img_filename = f"frame_{int(row['frame_id']):04d}_{row['cam_id']}.png"
        img_path = os.path.join(self.images_dir, img_filename)

        image = cv2.imread(img_path)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        image_tensor = torch.from_numpy(image).permute(2, 0, 1).float() / 255.0
        translation = torch.tensor([row['tx'], row['ty'], row['tz']], dtype=torch.float32)
        quaternion = torch.tensor([row['qw'], row['qx'], row['qy'], row['qz']], dtype=torch.float32)

        return {
            "image": image_tensor,
            "translation": translation,
            "quaternion": quaternion,
            "bg_type": row['background_type']
        }

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, "..", "data", "orbital_synthetic_v1")
    csv_file = os.path.join(DATA_DIR, "dataset_labels.csv")
    images_dir = os.path.join(DATA_DIR, "images")

    dataset = OrbitalPoseDataset(csv_file, images_dir)
    loader = DataLoader(dataset, batch_size=8, shuffle=True)

    sample_batch = next(iter(loader))
    print("=" * 50)
    print(f"Dataset Verified Successfully!")
    print(f"Total labeled frames: {len(dataset)}")
    print(f"Batch Tensor Shape:  {sample_batch['image'].shape}")
    print(f"Translation Batch:   {sample_batch['translation'].shape}")
    print(f"Quaternion Batch:    {sample_batch['quaternion'].shape}")
    print("=" * 50)