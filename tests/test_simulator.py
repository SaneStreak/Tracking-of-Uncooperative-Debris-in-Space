import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

import numpy as np
from simulators.mj_runner import SatelliteSimulator

def test_momentum_conservation():
    sim = SatelliteSimulator()
    p0 = np.array([0.0, 0.0, 0.0])
    v0 = np.array([0.2, -0.1, 0.5])
    q0 = np.array([1.0, 0.0, 0.0, 0.0])
    w0 = np.array([0.1, 0.5, -0.2])
    
    sim.set_initial_state(p0, v0, q0, w0)
    
    # Run 500 steps
    for _ in range(500):
        state = sim.step()
        
    # In zero-g, linear velocity vector must remain constant
    np.testing.assert_allclose(state.v, v0, atol=1e-5)
    print("✓ Physics Sanity Check Passed: Linear momentum strictly conserved.")

if __name__ == "__main__":
    test_momentum_conservation()