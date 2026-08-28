# perception/dataset.py
import torch
from torch.utils.data import Dataset
import pandas as pd
import cv2
import os

class OrbitalPoseDataset(Dataset):
    def __init__(self, csv_file, images_dir, transform=None):
        self.df = pd.read_csv(csv_file)
        self.images_dir = images_dir
        self.transform = transform

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        row = self.df.iloc[idx]
        img_name = f"frame_{int(row['frame_id']):04d}_{row['cam_id']}.png"
        img_path = os.path.join(self.images_dir, img_name)

        image = cv2.imread(img_path)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        translation = torch.tensor([row['tx'], row['ty'], row['tz']], dtype=torch.float32)
        quaternion = torch.tensor([row['qw'], row['qx'], row['qy'], row['qz']], dtype=torch.float32)

        if self.transform:
            image = self.transform(image)
        else:
            image = torch.from_numpy(image).permute(2, 0, 1).float() / 255.0

        return {
            "image": image,
            "translation": translation,
            "quaternion": quaternion,
            "bg_type": row['background_type']
        }