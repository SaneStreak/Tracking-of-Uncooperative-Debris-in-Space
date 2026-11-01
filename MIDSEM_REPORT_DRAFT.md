# Mid-Semester Progress Report

## Optical Feasibility and Synthetic Data Generation for Spacecraft Rendezvous

### 1. Project overview

This project studies how optical cameras could help a servicing spacecraft find and approach an uncooperative target in orbit. The motivating case is a small, approximately 15 cm CubeSat whose orbit is known, while its exact position along the orbit may need to be reacquired. The immediate goal is to build a simulation that can show what the target looks like at different distances, under different lighting, and through different camera lenses.

The current stage is about building and checking the image-generation pipeline. It does not yet demonstrate a trained vision model, a flight-ready navigation system, or a robotic capture controller.

### 2. Motivation and initial research

Early work involved reviewing research on spacecraft pose estimation, stereo vision, tracking tumbling objects, and connecting visual estimates to robotic motion. This helped map out the longer-term project, but the supervisor directed the first practical milestone toward dataset generation: later vision algorithms need images with known target geometry and camera pose.

The main questions for the present stage are:

- At what ranges does a 15 cm object become detectable and then visibly resolvable?
- How do a wide lens and longer focal-length lenses compare during approach?
- How do target rotation, solar direction, and Earth in the background affect the image?
- Can each generated image be paired with reliable geometric labels?

The literature review was exploratory. The reviewed algorithms have not yet been implemented or evaluated in this project.

### 3. Work timeline

#### Research and requirements

The project began with a broad study of relevant perception and control methods. Discussions with the supervisor narrowed the first goal to an automated way to generate images of a known target, vary the viewing and lighting conditions, and record the corresponding geometry for later analysis.

#### First simulation work in Blender

Blender was selected because it allows the scene, camera, lighting, and target pose to be controlled through Python. This made it possible to generate images automatically and extract labels from the same scene that produced each image.

The first generation setup introduced a procedural 15 cm CubeSat-like target, a star background, Earth, a direct solar light source, two camera positions, and a range sweep. It generated still images and recorded target visibility, image bounds, and camera-relative position and orientation. A separate validation step checked that the saved pose labels were numerically well formed, including unit-length orientation quaternions.

#### Unreal Engine exploration

At the supervisor's request, the project briefly moved to Unreal Engine 5 to explore a continuous visual approach sequence. The attempt covered a basic scene, target and camera setup, an approach animation, and experiments with the Earth background and starfield.

The work remained a prototype. Building and adjusting the camera rig, animation, and background effects took more effort than expected, and it was harder to use that workflow for repeatable parameter sweeps and per-image geometric labels. This clarified that the immediate need was controlled optical analysis rather than a real-time interactive scene. The project therefore returned to Blender, retaining the lessons from the Unreal attempt.

#### Expanded Blender approach and lighting comparisons

The Blender work was expanded into short approach videos. The current experiment covers four starting ranges (5, 50, 500, and 2000 m), three optics (35, 550, and 1300 mm), and four scene conditions:

1. Sun on the camera side, with Earth near the edge of the view.
2. Earth behind the target, with Sun on the camera side.
3. Sun behind the target, with Earth near the edge of the view.
4. Earth behind the target, with side illumination.

Each clip is configured for 3 seconds at 10 frames per second. The target tumbles during the approach, and the camera moves closer over the clip. Per-frame labels include range, lens, target pose relative to the camera, and the projected target bounding box.

The current settings are intended for test runs: the saved images are one quarter of the nominal linear resolution, only one camera is rendered, and the sensor-noise model is disabled until it can be calibrated.

### 4. Optical-effect comparison

A separate comparison was rendered for all four scene conditions. Each comparison uses three rows for the 35 mm, 550 mm, and 1300 mm lenses, and three columns for a plain image and two levels of a generic glow effect.

The comparison showed that glow can create a visible halo around bright targets, but its appearance is not consistently useful across scenes. In some views it adds an obvious artificial-looking halo; in others, especially when the bright source is outside the camera view, it contributes little. The effect was therefore kept as a diagnostic comparison rather than made part of the standard output.

The comparison figures are included in the PDF appendix. They are test renders for evaluating the effect, not final validated optical imagery.

### 5. Current pipeline and outputs

There are two complementary generation modes:

| Generation mode | Role | Current coverage | Output |
|---|---|---|---|
| Still-image sweep | Compare selected poses, ranges, lenses, and backgrounds | Six ranges from 5 to 2000 m; 35 mm and 1300 mm optics | Individual images and a metadata table |
| Approach-video sweep | Show continuous target appearance during closure | Four ranges; 35 mm, 550 mm, and 1300 mm optics; four scene conditions | Short videos and per-frame labels |

The metadata is intended to support later measurement of apparent target size, visibility, motion, and pose. It is generated from the simulated scene, so it is ground truth for the simulation rather than a real camera measurement.

The full configured video sweep corresponds to 48 clips and 1,440 labeled frames if all combinations complete successfully. This is the workload implied by the current settings; it is not presented as a verified production-resolution dataset count.

### 6. Results and present status

The project has established a controllable Blender-based framework for examining how range, lens choice, tumble, Sun position, and Earth placement change the target image. The four-mode visual comparison confirms that the scene conditions can produce substantially different backgrounds and illumination. The glow comparison also shows why visual effects need to be assessed across all scene conditions before being adopted.

The current result is a working experimental setup and a defined set of comparisons. It is not yet a calibrated statement of the distance at which a real spacecraft camera can detect or estimate the pose of the target. Such thresholds must be calculated from completed image sets and tied to realistic camera specifications.

### 7. Limitations

- The present target and its rotation are simplified; the rotation is not yet generated by a validated rigid-body dynamics model.
- The approach is a controlled line-of-sight camera motion, not a dynamically validated orbital rendezvous trajectory.
- The current video pass renders one camera, so stereo depth performance is not yet evaluated by that pass.
- Sensor noise and glare have not been calibrated to a specific flight camera and are disabled in the baseline images.
- The Earth and lighting setup provide controlled visual test conditions, but have not been validated against calibrated on-orbit imagery.
- Current video settings use reduced test resolution. Final comparisons need full-resolution runs and a repeatable visual and metadata audit.
- The Earth scene asset is referenced from a local machine-specific location in the current setup, so the project needs a portable asset configuration before another machine can reproduce the run.

### 8. Next steps

1. Make the scene assets portable and confirm that all four conditions load reliably.
2. Run a small check for every scene condition and inspect both the images and their labels.
3. Complete the four-range, three-optic, four-condition test sweep and record any incomplete combinations.
4. Measure the target's pixel footprint and visibility from the generated images, distinguishing simple detection from resolved shape and usable pose features.
5. Compare frozen, slow-tumbling, and current-tumbling cases while keeping other settings fixed.
6. Calibrate exposure and any sensor-noise or glare effects before enabling them in the baseline dataset.
7. Use the validated images to choose and implement the first perception baseline, in consultation with the supervisor.

### 9. Conclusion

The project moved from literature exploration to the practical prerequisite of synthetic data generation. Blender was used to build automated still-image and approach-video experiments with controlled range, optics, target rotation, lighting, and Earth-background conditions. An Unreal Engine prototype was also explored at the supervisor's request; the experience showed that Blender was currently the more direct tool for repeatable parameter sweeps and geometric labels.

The next milestone is to run and validate the current experiment matrix, quantify what the images show, and calibrate the optical assumptions. This will provide a defensible basis for deciding which perception methods and camera configurations should be studied next.
