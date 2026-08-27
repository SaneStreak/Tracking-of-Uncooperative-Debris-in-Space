# Autonomous Vision & Dynamics Pipeline for Space Debris Capture

An end-to-end perception and dynamic state estimation framework for autonomous rendezvous, tracking, and robotic capture of non-cooperative, tumbling space targets (decommissioned satellites and irregular debris fragments).

---

## 1. Project Architecture

The software is structured as a 3-layer pipeline interfacing the computer vision front-end with dynamic motion filtering and robotic manipulation back-ends:

1. **Perception Layer (The Eyes):** 
   * **Scenario A (Known CAD Model):** High-speed 6-DoF pose direct regression using **FastPose-ViT** on single-frame crops.
   * **Scenario B (Unknown / Irregular Debris):** Feature matching and depth recovery under harsh stray light via **Binocular Vision Transformers (Shi et al.)** coupled with 3D contour/silhouette tracking (**Tang et al.**).
2. **Dynamics & Estimation Layer (The Brain):**
   * Translates noisy pose sequences into continuous physical trajectories using a **Neural-Network-Enhanced Extended Kalman Filter (NNEKF, Ma et al.)**.
   * Identifies tumbling frequency spectra via Discrete Fourier Transform (DFT) to regress principal inertia ratios as virtual observations.
3. **Control Interface (The Handshake):**
   * Publishes filtered 6-DoF state vectors $[x, y, z, q_w, q_x, q_y, q_z, v, \omega]$ for visual servoing and inverse kinematics execution on downstream robotic manipulators (Reis et al. / Vahrenkamp et al.).

---

## 2. Directory Structure

```text
Space-Project/
├── .gitignore
├── README.md
├── requirements.txt
│
├── assets/                           # Mesh definitions and background textures
│   ├── models/
│   │   └── satellite.obj             # Known target CAD mesh (Envisat / Tango / etc.)
│   └── textures/
│       └── earth_albedo.jpg          # Earth background & radiance maps
│
├── dataset_generator/                # Milestone 1: Headless Blender generation suite
│   ├── __init__.py
│   ├── generate_dataset.py           # Cycles ray-tracing script & sweep parameter engine
│   └── utils_geo.py                  # Quaternion math, coordinate transforms & logging
│
├── data/                             # Synthetic dataset store (Git-ignored)
│   └── orbital_synthetic_v1/
│       ├── images/
│       │   ├── frame_000000_left.png
│       │   └── frame_000000_right.png
│       └── dataset_labels.csv        # Ground-truth poses, sun vectors, and distances
│
├── perception/                       # Milestone 2 & 4: Deep perception networks
│   ├── fastpose_vit/                 # Scenario A: Real-time ViT pose regressor
│   ├── stereo_transformer/           # Scenario B: Shi et al. binocular attention model
│   └── contour_tracker/              # Scenario B: Tang et al. silhouette SCKF tracker
│
├── dynamics/                         # Milestone 3: Dynamic estimation & filtering
│   ├── nnekf/                        # Ma et al. frequency extraction & EKF filter
│   └── dft_estimator/                # Inertia ratio regression neural net
│
└── simulators/                       # Simulation sandboxes
    └── mujoco_archive/               # Quarantined MuJoCo dynamics & contact sandbox
        ├── mj_runner.py
        └── satellite.xml

```

---

## 3. Milestone 1: Automated Orbital Dataset Generation

Due to the absence of real on-orbit labeled datasets, training perception models requires high-fidelity synthetic image generation that accurately reproduces deep-space optical conditions (zero-diffusion shadows, Earth albedo, and specular reflections from thermal insulation blankets).

### Generation Parameters

* **Rendering Engine:** Blender (Cycles Ray Tracing with OptiX hardware acceleration).
* **Sensor Configuration:** Synchronized wide-baseline stereo rig (e.g., $b = 2.0\,\text{m}$, $1024 \times 1024$ resolution).
* **Variance Sweeps:**
* Viewpoint spheres with randomized stand-off distances ($10\,\text{m}$ to $35\,\text{m}$).
* Tumbling orientations across $360^\circ$ in roll, pitch, and yaw.
* Direct solar illumination phase angles ($0^\circ$ to $180^\circ$) and variable Earth albedo area radiance.



### Running Dataset Generation

1. **Bootstrap Blender Python Dependencies:**
```powershell
blender -b --python-expr "import ensurepip; ensurepip.bootstrap()"
blender -b --python-expr "import subprocess, sys; subprocess.run([sys.executable, '-m', 'pip', 'install', 'numpy', 'scipy', 'pandas'])"

```


2. **Execute Headless Generation:**
```powershell
blender -b -P dataset_generator/generate_dataset.py

```



### Metadata Format (`dataset_labels.csv`)

| Column Name | Description |
| --- | --- |
| `frame_id` | Unique identifier for the capture step. |
| `cam_id` | Camera viewpoint identifier (`left` or `right`). |
| `r_cam_obj_[x,y,z]` | Relative translation vector from camera optical frame to target frame ($\text{m}$). |
| `q_cam_obj_[w,x,y,z]` | Relative orientation quaternion from camera optical frame to target frame. |
| `r_obj_earth_[x,y,z]` | Target position vector in the Earth-Centered Inertial (ECI) frame ($\text{km}$). |
| `sun_dir_[x,y,z]` | Normalized sun incident lighting vector. |

---

## 4. Research References

* **FastPose-ViT:** Ancey et al., *FastPose-ViT: Direct 6-DoF Spacecraft Pose Regression with Vision Transformers on Edge Devices*, 2025.


* **NNEKF Dynamics:** Ma et al., *Robust attitude estimation of rotating space debris based on virtual observations of neural network*, Int. J. Adapt. Control Signal Process, 2022.


* **Binocular Transformer:** Sun et al., *Binocular Pose Estimation of Space Non-Cooperative Targets Based on Transformer under Stray Light*, Aerospace, 2023.


* **Contour Tracker:** Tang et al., *6-DoF Pose Tracking for Irregular Asteroids Using 3D Contours and SCKF*, Frontiers in Space Technology, 2024.


* **Visual Servoing:** Reis et al. / Vahrenkamp et al., *Visual Servoing and Autonomous Manipulation for Space Robotic Systems*.
