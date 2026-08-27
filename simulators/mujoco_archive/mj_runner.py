import sys
from pathlib import Path

# Enable relative root imports across the repository
sys.path.append(str(Path(__file__).resolve().parent.parent))

import mujoco
import numpy as np
from interfaces.state import GroundTruthState

class SatelliteSimulator:
    def __init__(self, xml_path: str = None):
        if xml_path is None:
            xml_path = str(Path(__file__).parent / "satellite.xml")
            
        self.model = mujoco.MjModel.from_xml_path(xml_path)
        self.data = mujoco.MjData(self.model)

    def set_initial_state(self, p0: np.ndarray, v0: np.ndarray, q0: np.ndarray, w0: np.ndarray):
        """
        Sets initial linear and angular motion conditions.
        qpos mapping for free joint: [px, py, pz, qw, qx, qy, qz]
        qvel mapping for free joint: [vx, vy, vz, wx, wy, wz]
        """
        self.data.qpos[0:3] = p0
        self.data.qpos[3:7] = q0
        self.data.qvel[0:3] = v0
        self.data.qvel[3:6] = w0
        
        # Forward kinematics to refresh internal caches
        mujoco.mj_forward(self.model, self.data)

    def step(self) -> GroundTruthState:
        """Steps simulation forward by dt and returns the Ground Truth state."""
        mujoco.mj_step(self.model, self.data)
        
        return GroundTruthState(
            time=self.data.time,
            p=self.data.qpos[0:3].copy(),
            q=self.data.qpos[3:7].copy(),
            v=self.data.qvel[0:3].copy(),
            w=self.data.qvel[3:6].copy()
        )

    # Add this inside SatelliteSimulator class in simulators/mj_runner.py

    def render_frame(self, width: int = 640, height: int = 480) -> np.ndarray:
        """Renders offscreen RGB frame from chaser_cam."""
        renderer = mujoco.Renderer(self.model, height=height, width=width)
        renderer.update_scene(self.data, camera="chaser_cam")
        return renderer.render()

if __name__ == "__main__":
    # Test Sandbox Execution
    sim = SatelliteSimulator()

    # Initial states
    p0 = np.array([0.0, 0.0, 0.0])
    v0 = np.array([0.1, -0.05, 0.02])
    q0 = np.array([1.0, 0.0, 0.0, 0.0])  # [w, x, y, z]
    w0 = np.array([0.5, 1.2, -0.3])       # Tumbling angular velocity

    sim.set_initial_state(p0=p0, v0=v0, q0=q0, w0=w0)

    # Run for 5 seconds
    dt = sim.model.opt.timestep
    total_steps = int(5.0 / dt)
    history = []

    print(f"Running simulation loop for {total_steps} steps...")
    for _ in range(total_steps):
        state = sim.step()
        history.append(state)

    print(f"Simulation Complete. Logged {len(history)} state frames.")
    print(f"Final Position (p): {history[-1].p}")
    print(f"Final Angular Vel (w): {history[-1].w}")