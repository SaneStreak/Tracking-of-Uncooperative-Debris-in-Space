# Autonomous Vision & Dynamics Pipeline for Space Debris Capture

An end-to-end perception and dynamic state estimation framework for autonomous rendezvous, tracking, and robotic capture of non-cooperative, tumbling space targets (decommissioned satellites and irregular debris fragments).

---

## 1. Project Architecture

The software is structured as a multi-stage pipeline interfacing the computer vision front-end with dynamic motion filtering and robotic manipulation back-ends:

1. **Perception Layer (The Eyes):**
* **Scenario A (Known CAD Model):** High-speed 6-DoF pose direct regression using **FastPose-ViT** on single-frame crops.
* **Scenario B (Unknown / Irregular Debris):** Feature matching and depth recovery under harsh stray light via **Binocular Vision Transformers (Shi et al. / Sun et al.)** coupled with 3D contour tracking (**Tang et al.**).


2. **Dynamics & Estimation Layer (The Brain):**
* Translates noisy pose sequences into continuous physical trajectories using a **Neural-Network-Enhanced Extended Kalman Filter (NNEKF, Ma et al.)**.
* Identifies tumbling frequency spectra via Discrete Fourier Transform (DFT) to regress principal inertia ratios as virtual observations.


3. **Control Interface (The Handshake):**
* Publishes filtered 6-DoF state vectors $[x, y, z, q_w, q_x, q_y, q_z, v, \omega]$ for visual servoing and inverse kinematics execution on downstream robotic manipulators (Reis et al. / Vahrenkamp et al.).



---

## 2. Project Roadmap & Milestones

* **Milestone 1: Automated Orbital Dataset Generation (Completed)**
* Photorealistic synthetic stereo dataset generation using headless Blender Cycles with GPU OptiX acceleration.
* Implementation of deep-space optical characteristics: two-layer planetary Earth model with Rayleigh atmospheric limb, PSF solar bloom, diffraction starbursts, anamorphic ghost chains, and geometric raycast occlusion.
* Full mathematical validation suite for unit quaternion constraints and standoff ranges.


* **Milestone 2: Perception Model Training (Phase 1)**
* Implementation of PyTorch data loader and dual-head FastPose-ViT network.
* Pre-training and benchmarking on the ESA SPEED+ spacecraft dataset alongside synthetic domain-specific batches.
* Mixed-precision CUDA training with geodesic loss ($L_{\text{rot}} = 2 \arccos(\vert{}\langle \mathbf{q}_{\text{pred}}, \mathbf{q}_{\text{gt}} \rangle\vert{})$) and Smooth L1 translation loss to achieve $>30\text{ FPS}$ 6-DoF inference.


* **Milestone 3: Dynamic State Filtering & Inertia Estimation (Phase 2)**
* Time-series sequential rendering loop integrating Euler's rotational equations ($\mathbf{q}_{k+1} = \mathbf{q}_k \otimes \exp(\frac{1}{2} \boldsymbol{\omega}_k \Delta t)$).
* Discrete Fourier Transform (DFT) parameter compression over sliding temporal windows ($N = 100\text{--}500$ frames).
* MLP neural network training to regress principal inertia ratios ($I_{xx}/I_{zz}, I_{yy}/I_{zz}$) as virtual observations.
* Extended Kalman Filter (EKF) state estimation and forward trajectory prediction ($\Delta t = 100\text{--}500\text{ ms}$).


* **Milestone 4: Model-Free Tracking for Irregular Debris (Phase 3)**
* Integration of Binocular Stereo Transformers (Shi et al.) for stray-light robust depth disparity.
* 3D contour extraction and Smooth Constrained Kalman Filtering (SCKF, Tang et al.) for CAD-free tracking on irregular asteroid/debris geometries (e.g., `216_Kleopatra.obj`).


* **Milestone 5: Closed-Loop Physics Simulation & Robotic Capture (Phase 4)**
* Integration of the full perception and estimation stack with the **MuJoCo** continuous multi-body physics engine.
* Evaluation of latency compensation, coordinate frame bridges, and sensor-to-control handshakes.
* Execution of hybrid visual servoing, trajectory synchronization, and contact/grasping mechanics using simulated robotic manipulators.



---

## 3. Directory Structure

```text
Space Project/
├── .gitignore
├── README.md
├── requirements.txt
│
├── assets/                           # Mesh definitions and background textures
│   ├── models/
│   │   ├── Textures/
│   │   └── Satellite.obj             # Known target CAD mesh
│   └── textures/
│       └── earth_albedo.jpg          # Earth planetary albedo map
│
├── configs/                          # Experiment hyperparameter configurations
│
├── data/                             # Synthetic dataset store (Git-ignored)
│   └── orbital_synthetic_v1/
│       ├── images/
│       │   ├── frame_0000_left.png
│       │   └── frame_0000_right.png
│       └── dataset_labels.csv        # Ground-truth 6-DoF labels and sun vectors
│
├── dataset_generator/                # Milestone 1: Headless Blender generation suite
│   ├── packages/                     # Local isolated Python packages (Git-ignored)
│   ├── generate_dataset.py           # Cycles ray-tracer with optical flare & LEO atmosphere
│   ├── utils_noise.py                # Radiation, sensor noise, and glint utilities
│   └── verify_dataset.py             # Dataset mathematical validation & quaternion audit
│
├── dynamics/                         # Milestone 3: Dynamic estimation & filtering
│   ├── nnekf/                        # Ma et al. frequency extraction & EKF filter
│   └── dft_estimator/                # Inertia ratio regression neural net
│
├── interfaces/                       # Inter-module data structures & coordinate bridges
│
├── perception/                       # Milestone 2 & 4: Deep perception networks
│   ├── dataset.py                    # PyTorch dataset loader and batch generator
│   ├── model.py                      # FastPose-ViT network architecture & geodesic loss
│   └── train.py                      # Mixed-precision CUDA training loop
│
├── simulators/                       # Milestone 5: Simulation sandboxes
│   └── mujoco_archive/               # Quarantined MuJoCo dynamics & contact sandbox
│       ├── mj_runner.py
│       └── satellite.xml
│
└── tests/                            # Unit and integration test suites

```

---

## 4. Milestone 1: Automated Orbital Dataset Generation

Training perception models requires synthetic image generation reproducing deep-space optical conditions (zero-diffusion shadows, Earth albedo, atmospheric limb scattering, and specular reflections from thermal insulation blankets).

### Generation Parameters

* **Rendering Engine:** Blender Cycles (OptiX hardware acceleration).
* **Sensor Configuration:** Synchronized stereo rig ($b = 2.0\,\text{m}$, $1024 \times 1024$ resolution, $35\,\text{mm}$ focal length).
* **Atmospheric Model:** Two-layer planetary system (diffuse surface + Rayleigh scattering emission shell).
* **Optical Flare Engine:** Point Spread Function (PSF) Gaussian sensor bloom, diffraction starbursts, and anamorphic lens ghosting mapped via pinhole camera projections.
* **Variance Sweeps:**
* Randomized stand-off distances ($6.0\,\text{m}$ to $16.0\,\text{m}$).
* 3D Monte Carlo tumbling rotations ($360^\circ$ in roll, pitch, and yaw).
* $4\pi$ celestial sphere solar lighting with raycast geometric occlusion.



### Running Generation and Verification

1. **Execute Headless Generation:**

```powershell
blender -b -P dataset_generator/generate_dataset.py

```

2. **Verify Dataset Integrity:**

```powershell
python dataset_generator/verify_dataset.py

```

### Metadata Schema (`dataset_labels.csv`)

| Column Name | Type | Description |
| --- | --- | --- |
| `frame_id` | `int` | Sequential capture frame index. |
| `cam_id` | `str` | Viewpoint identifier (`left` or `right`). |
| `target_model` | `str` | Active CAD mesh identifier. |
| `background_type` | `str` | Scene background context (`earth_nadir` or `deep_space`). |
| `tx, ty, tz` | `float` | Relative translation vector ($\text{m}$) in camera optical frame. |
| `qw, qx, qy, qz` | `float` | Relative orientation unit quaternion ($\Vert{}\mathbf{q}\Vert{} = 1.0$). |
| `sun_x, sun_y, sun_z` | `float` | Normalized celestial solar source direction vector. |

---

## 5. Research References

* **FastPose-ViT:** Ancey et al., *FastPose-ViT: Direct 6-DoF Spacecraft Pose Regression with Vision Transformers on Edge Devices*, 2025.
* **NNEKF Dynamics:** Ma et al., *Robust attitude estimation of rotating space debris based on virtual observations of neural network*, Int. J. Adapt. Control Signal Process, 2022.
* **Binocular Transformer:** Sun et al. / Shi et al., *Binocular Pose Estimation of Space Non-Cooperative Targets Based on Transformer under Stray Light*, Aerospace, 2023.
* **Contour Tracker:** Tang et al., *6-DoF Pose Tracking for Irregular Asteroids Using 3D Contours and SCKF*, Frontiers in Space Technology, 2024.
* **Visual Servoing:** Reis et al. / Vahrenkamp et al., *Visual Servoing and Autonomous Manipulation for Space Robotic Systems*.