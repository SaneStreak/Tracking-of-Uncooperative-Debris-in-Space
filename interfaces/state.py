from dataclasses import dataclass
import numpy as np

@dataclass
class GroundTruthState:
    time: float
    p: np.ndarray  # Position [x, y, z] (meters)
    v: np.ndarray  # Linear Velocity [vx, vy, vz] (m/s)
    q: np.ndarray  # Quaternion [w, x, y, z]
    w: np.ndarray  # Angular Velocity [wx, wy, wz] (rad/s)

    def to_vector(self) -> np.ndarray:
        """Flattens state into a single 13-element array: [p(3), v(3), q(4), w(3)]"""
        return np.concatenate([self.p, self.v, self.q, self.w])