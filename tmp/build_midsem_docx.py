from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE

ROOT = Path(r'C:\Users\sanch\Desktop\BITS\Programming\Space Project')
TEMPLATE = Path(r'C:\Users\sanch\Downloads\Final_report_Format.docx')
OUT = ROOT / 'output' / 'docx' / 'Midsem_Progress_Report_Certificate_Fixed.docx'
OUT.parent.mkdir(parents=True, exist_ok=True)
doc = Document(str(TEMPLATE))

# Keep the designed cover as-is while replacing its editable placeholders.
def replace_text(paragraph, text):
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ''
    else:
        paragraph.add_run(text)

p = doc.paragraphs
replace_text(p[2], 'Computer Vision for Space Debris Capture')
replace_text(p[4], 'Sanchit Dhamanaskar')
replace_text(p[5], '2024A7PS0166H')
replace_text(p[8], 'Joyjit Mukherjee')
replace_text(p[11], 'SUBMITTED IN PARTIAL FULFILMENT OF THE REQUIREMENTS OF')
replace_text(p[12], 'EEE/ECE/INSTR F376/377: DESIGN PROJECT')
replace_text(p[18], 'October 2026')

# Replace all template body content after the cover; the original BITS cover mark remains embedded.
body = doc._element.body
kept = set(id(x._p) for x in doc.paragraphs[:19])
for child in list(body):
    if child.tag == qn('w:sectPr') or id(child) in kept:
        continue
    body.remove(child)

# Normalize the retained cover text to the template's established serif face.
for para in doc.paragraphs[:19]:
    for run in para.runs:
        run.font.name = 'Times New Roman'

# Create semantic heading styles because the blank template contains only Normal paragraphs.
for style_name, size in [('Heading 1', 14), ('Heading 2', 12)]:
    try:
        st = doc.styles[style_name]
    except KeyError:
        st = doc.styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
    st.font.name = 'Times New Roman'
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = __import__('docx').shared.RGBColor(0, 0, 0)
    st.paragraph_format.keep_with_next = True

# Paragraph helpers: the report follows the supplied template's serif, single-column report style.
def set_font(run, size=11, bold=False, italic=False):
    run.font.name = 'Times New Roman'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic

def add_body(text, first_bold=None):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    para.paragraph_format.space_after = Pt(6)
    para.paragraph_format.line_spacing = 1.15
    if first_bold and text.startswith(first_bold):
        set_font(para.add_run(first_bold), bold=True)
        set_font(para.add_run(text[len(first_bold):]))
    else:
        set_font(para.add_run('•  ' + text))
    return para

def add_heading(text, level=1):
    para = doc.add_paragraph(style='Heading 1' if level == 1 else 'Heading 2')
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.space_before = Pt(10 if level == 1 else 7)
    para.paragraph_format.space_after = Pt(5)
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER if level == 1 else WD_ALIGN_PARAGRAPH.LEFT
    set_font(para.add_run(text), size=14 if level == 1 else 12, bold=True)
    return para

def add_bullet(text):
    para = doc.add_paragraph()
    para.paragraph_format.left_indent = Inches(0.25)
    para.paragraph_format.first_line_indent = Inches(-0.18)
    para.paragraph_format.space_after = Pt(3)
    set_font(para.add_run('•  ' + text))
    return para

def page():
    doc.add_page_break()

def add_caption(text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(8)
    set_font(para.add_run(text), size=9, italic=True)
    return para

# Front matter
page()
add_heading('ACKNOWLEDGMENTS', 1)
add_body('I would like to thank my project supervisor, Joyjit Mukherjee, for guiding the project toward a practical first milestone: building a controlled optical dataset before attempting perception or control. That direction helped turn a broad study of spacecraft vision and rendezvous into a sequence of experiments that could be implemented and checked.')
add_body('I am grateful to the faculty and staff of BITS Pilani, Hyderabad Campus, for providing the academic setting for this work. I also acknowledge the open research literature, public spacecraft geometry resources, and the Blender and Unreal Engine communities that informed the simulation work.')
add_body('The work described here records an evolving project. The model, camera geometry, distance range, and output format changed as the mission question became clearer. I have distinguished those stages so that early prototype results are not mistaken for results from the current setup.')
add_body('Sanchit Dhamanaskar')

page()
# Rebuild the certificate page to match the supplied reference: institutional mark,
# centered campus identity and title, justified certification text, signature block.
from docx.enum.text import WD_TAB_ALIGNMENT
logo_para = doc.add_paragraph()
logo_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
logo_para.paragraph_format.space_after = Pt(12)
logo_para.add_run().add_picture(str(ROOT / 'tmp' / 'template_review' / 'image1.jpeg'), width=Inches(0.78))
for text in ['Birla Institute of Technology and Science-Pilani,', 'Hyderabad Campus']:
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(16 if text.startswith('Birla') else 48)
    set_font(para.add_run(text), size=12, bold=True)
add_heading('Certificate', 1)
cert = doc.add_paragraph()
cert.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
cert.paragraph_format.left_indent = Inches(0.55)
cert.paragraph_format.right_indent = Inches(0.25)
cert.paragraph_format.space_before = Pt(44)
cert.paragraph_format.space_after = Pt(0)
cert.paragraph_format.line_spacing = 1.35
set_font(cert.add_run('This is to certify that the project report entitled “Computer Vision for Space Debris Capture,” submitted by Sanchit Dhamanaskar (ID No. 2024A7PS0166H) in partial fulfilment of the requirements of EEE/ECE/INSTR F376/377: Design Project, describes work carried out under my supervision and guidance.'), size=12, bold=True)
sign = doc.add_paragraph()
sign.paragraph_format.space_before = Pt(106)
sign.paragraph_format.space_after = Pt(14)
sign.paragraph_format.tab_stops.add_tab_stop(Inches(6.45), WD_TAB_ALIGNMENT.RIGHT)
set_font(sign.add_run('Date: [Date]'), size=12, bold=True)
set_font(sign.add_run('\tJoyjit Mukherjee'), size=12, bold=True)
affil = doc.add_paragraph()
affil.alignment = WD_ALIGN_PARAGRAPH.RIGHT
affil.paragraph_format.right_indent = Inches(0.25)
set_font(affil.add_run('BITS Pilani, Hyderabad Campus'), size=12, bold=True)

page()
add_heading('ABSTRACT', 1)
add_body('This project studies the computer-vision component of a space-debris-capture probe. The longer-term aim is to use onboard imagery to find and follow an uncooperative target, estimate its relative position and orientation, and provide useful state information to the probe’s approach and capture functions. This report documents the early development of that capability, beginning with optical scene studies and synthetic data generation so later vision algorithms can be trained and evaluated with known geometry. The work began with a literature survey on spacecraft pose estimation, stereo vision, target tracking, and visual control. An early Blender pipeline used a textured imported satellite model to produce randomized stereo still images with varied target attitudes, camera viewpoints, lighting directions, and backgrounds. The images were paired with geometric labels, and a sample export was checked for valid pose values and stereo-camera organization.')
add_body('The project requirements later shifted toward a roughly 15 cm CubeSat whose orbital path is known but whose exact location may need to be reacquired. A brief Unreal Engine 5 prototype explored an animated approach and wide/long-focal-length camera views; it remained a feasibility prototype rather than a completed dataset pipeline. The work then returned to Blender for more controlled scripted sweeps. The current setup separates a still-image range study from a later approach-video study, and varies distance, optics, target tumble, Sun direction, and Earth placement. Four scene conditions and three focal lengths are configured for short clips. Diagnostic renders also compare plain output with generic glow settings across all scene conditions. These effects remain experimental and are not presented as calibrated camera flare.')
add_body('At this mid-semester stage, the completed work is the foundation for the vision study: controllable scene generation, geometric labels, an early label-validation pass, and later optical diagnostics. Detection, target tracking, relative-pose estimation, and delivery of estimates to approach guidance remain future work. The project has not established real-camera detection thresholds, trained a vision model, validated orbital dynamics, or completed a calibrated full-resolution run matrix. The next step is to finish and audit the optical cases, then use those images to define and evaluate a first computer-vision baseline.')
add_body('Keywords: spacecraft rendezvous, synthetic imagery, stereo vision, optical feasibility, Blender, CubeSat')

page()
add_heading('CONTENTS', 1)
for title in [
    '1. Introduction',
    '2. Early Blender Stereo Dataset Prototype',
    '3. Mission Requirement Change and Unreal Engine Prototype',
    '4. Return to Blender and Current Generation Studies',
    '5. Lighting, Brightness, and Visual Effect Diagnostics',
    '6. Current Status, Limitations, and Next Steps',
    '7. Conclusion',
    'References',
    'Appendix A. Four-Mode Glow Comparison Renders',
]:
    para = doc.add_paragraph()
    para.paragraph_format.left_indent = Inches(0.15)
    para.paragraph_format.space_after = Pt(5)
    set_font(para.add_run(title))

# Main report
page()
add_heading('1. INTRODUCTION', 1)
add_heading('1.1 Project context', 2)
add_body('A space-debris-capture probe needs to perceive a non-cooperative target before it can approach and capture it. The project’s main technical direction is computer vision: use camera images to detect the target, maintain its identity across frames, estimate relative position and orientation, and track changes in that estimate as the target and probe move. These outputs can inform the approach and capture system; the design of the complete guidance and capture controller is beyond the work completed so far. Optical cues include bearing, apparent size, shape, and—when the target is sufficiently resolved—features that support pose estimation. They become difficult to use when the target is small in the image, tumbling, shadowed, or viewed against the bright Earth limb or a bright source. A further vision question is whether stars or unrelated spacecraft could be mistaken for the intended target or disturb tracking; the current scenes do not contain a representative population of competing orbital objects, so this remains an open validation case.')
add_body('The project therefore treats synthetic image generation as an enabling step. A renderer can vary the target pose and scene geometry while retaining exact simulated camera-to-target transforms. This makes it possible to study whether a particular range and lens produce useful pixels before developing a vision model. The rendered labels are simulation ground truth; they are not measurements from a flight camera.')
add_heading('1.2 Objectives and scope', 2)
add_body('The overall project objective is to develop and assess the vision capability needed by a space-debris-capture probe. The current phase builds the controlled imagery and geometric ground truth needed to study that capability. The intended vision sequence is target detection, frame-to-frame association and tracking, relative-pose estimation, and delivery of state estimates for approach decisions. The specific algorithms, sensor configuration, and interfaces to guidance will be refined with the supervisor; they have not yet been implemented or evaluated.')
for item in [
    'Generate target imagery with known camera and target geometry.',
    'Compare optical views across a range envelope relevant to reacquisition and close approach.',
    'Represent Earth and deep-space backgrounds and vary Sun-target-camera geometry.',
    'Preserve per-frame or per-image pose labels so image observations can be measured quantitatively.',
    'Use diagnostic comparisons to decide which rendering effects need calibration before inclusion.',
]: add_bullet(item)
add_heading('1.3 Literature review and project direction', 2)
add_body('At the beginning of the semester, work focused on surveying spacecraft pose-estimation datasets and methods, stereo correspondence, silhouette-based pose recovery, tumbling-target tracking, and visual-servoing pipelines. SPEED and SPEED+ provided examples of labeled synthetic and hardware-in-the-loop data [1, 2], while stereo pose-estimation work informed the original interest in paired views [3]. This survey established the possible downstream work, but those methods were not implemented in the stages described here. The supervisor redirected the first milestone toward data generation because later algorithms require representative images and reliable labels.')

page()
add_heading('2. EARLY BLENDER STEREO DATASET PROTOTYPE', 1)
add_heading('2.1 Why Blender was selected', 2)
add_body('Blender was chosen for the first image pipeline because its Python interface can control imported geometry, camera rigs, lighting, pose, and rendering in one scene. That allowed the same scripted scene to produce both an image and the transform metadata needed to interpret it. The practical split was to use Blender’s bundled Python for scene operations and a separate Python environment for general analysis and model tooling.')
add_heading('2.2 Target model and scene construction', 2)
add_body('The initial target was a detailed imported satellite mesh rather than a primitive cube. The satellite geometry arrived as an OBJ model with a companion material file and texture assets. Correctly restoring the separate material assignments mattered: early imports could place one image texture across multiple parts, making the spacecraft look unlike the intended model. The model was subsequently checked so that panels, body surfaces, and other components retained their own material appearance. Separated components were attached to a common root so the complete spacecraft could be rotated as one rigid target.')
add_body('An irregular asteroid mesh was also considered as an alternative target geometry. That option reflected the broader initial interest in known spacecraft and irregular debris, but the sample stereo run centered on the satellite target. This early asset strategy is distinct from the later procedural 15 cm CubeSat used for optical range studies.')
add_heading('2.3 Randomized stereo still-image experiment', 2)
add_body('The first dataset experiment produced stereo still images rather than continuous approach video. It used a fixed left/right camera arrangement with an approximately 2 m baseline, square 1024 × 1024 renders, target ranges sampled across roughly 6–16 m, varied target orientations, small camera-position perturbations, and sampled solar directions. Scene backgrounds included deep space and Earth views. The planned scale was a small pilot of stereo pairs, not the later four-mode video matrix.')
add_body('The export associated the two camera views with a shared capture identifier and recorded camera identity, target-to-camera translation and orientation, and relevant scene information such as model/background and Sun direction. This made the data useful for checking geometric consistency even before a perception model existed. The dataset generation and label-validation code were developed together so that image production could be audited rather than judged only by appearance.')
add_heading('2.4 Sample validation and lessons', 2)
add_body('A documented sample export contained 400 camera images associated with 200 stereo capture identifiers. The validation report recorded both left and right camera entries, no NaN or infinite values in the checked numeric fields, and a maximum unit-quaternion norm error of approximately 8.31 × 10⁻⁸. These figures describe that early sample and its label audit only; they do not describe the current video generator or its eventual output.')
add_body('The early work exposed several practical issues: imported materials need explicit checking; stereo camera placement must be validated from paired images; scene assets can disappear or render incorrectly when an environment is not configured; and image realism claims require visual inspection across conditions. These lessons motivated later changes in target model, range, scene design, and output organization.')

page()
add_heading('3. MISSION REQUIREMENT CHANGE AND UNREAL ENGINE PROTOTYPE', 1)
add_heading('3.1 Shift from generic data generation to an optical mission study', 2)
add_body('A later discussion with the supervisor narrowed the use case to a small, approximately 15 × 15 × 15 cm CubeSat. The servicing vehicle is assumed to know the target’s orbital path but may need to reacquire its exact position along that path. The discussion identified three operational scales: detection/reacquisition around 2 km, coarse trajectory correction around 50 m, and fine approach or capture preparation around 5 m. It also raised the need to compare a wide camera with long-focal-length optics, including a 1300 mm option.')
add_body('This was a genuine change in the experiment, not a simple extension of the original 6–16 m stereo pilot. A randomized mesh-based stereo dataset was suited to broad pose variation, while the revised question was whether a small target is detectable and sufficiently resolved at operationally meaningful distances under specific optics and backgrounds. The project consequently moved toward controlled range sweeps and continuous approach imagery.')
add_heading('3.2 Unreal Engine 5 feasibility attempt', 2)
add_body('At the supervisor’s request, the project briefly moved to Unreal Engine 5 to prototype a visual approach sequence. The scene included a simple target and servicing-vehicle camera arrangement, with wide-angle and long-focal-length camera concepts, an approach animation, and experiments with Earth and star backgrounds. This work explored whether a real-time engine could present a continuous sequence for optical feasibility review.')
add_body('The prototype highlighted workflow constraints. Camera actors and camera components had to be coordinated with the sequencer; backgrounds and star materials needed repeated adjustment; and the scene was not yet a dependable generator of per-frame ground-truth geometry. A prototype observation placed the first barely visible target near 750 m in one wide-lens view, but that was a result of that particular uncalibrated scene, not a validated sensor detection limit. The work did not complete a systematic matrix across speed, optics, lighting, and target pose.')
add_heading('3.3 Return to Blender', 2)
add_body('The project returned to Blender because the immediate requirement favored scripted sweeps and direct access to transforms and image labels. The Unreal attempt still informed the later work: it clarified that an attractive animated sequence is not enough by itself; each frame must be reproducible, its camera geometry must be known, and the backgrounds must be controlled if images are to support quantitative comparison.')

page()
add_heading('4. RETURN TO BLENDER AND CURRENT GENERATION STUDIES', 1)
add_heading('4.1 Later still-image range study', 2)
add_body('The current still-image path is a later experiment using a procedural 15 cm CubeSat-like target. It samples six checkpoint ranges from 2,000 m down to 5 m and compares 35 mm and 1300 mm optics. It is separate from the early textured-satellite stereo pilot: it uses a different target representation, different distance envelope, and a different optical question. The generator can produce Earth and deep-space image environments and stores image labels for the simulated target and camera geometry.')
add_body('The configured test mode uses reduced image resolution and a bounded render-sample count to make iteration practical. The Earth environment depends on a local scene asset, which currently limits portability. The still-image experiment is useful for inspecting apparent target scale at selected ranges, but it does not by itself establish a real camera’s detection or pose-estimation threshold.')
add_heading('4.2 Approach-video study', 2)
add_body('A later video generator extends the optical study to short sequences. It is configured for four starting distances—5, 50, 500, and 2,000 m—and three optics: 35 mm, 550 mm, and 1300 mm. Each configured clip is 3 seconds at 10 frames per second, with a camera that closes toward the target and a tumbling target. The planned scene settings cover four Earth/Sun arrangements: full target illumination with Earth near the field edge; Earth behind the target with the Sun on the camera side; the Sun behind the target with Earth near the field edge; and Earth behind the target with side illumination.')
add_body('The configured sweep runs all combinations sequentially and writes per-frame labels including camera-relative target position and orientation and a projected bounding box. The code settings imply 4 × 3 × 4 = 48 clips and 1,440 frames if the complete sweep finishes. This is a configuration-derived expected count, not a claim that an overnight production run has completed. Current test settings reduce image resolution, render one camera, and leave the sensor-noise model disabled; stereo performance is therefore not evaluated by this video pass.')
add_heading('4.3 What the labels mean', 2)
add_body('Transforms and bounding boxes are computed from the simulated scene. They provide exact labels relative to the synthetic camera and target at the time of rendering. They do not include real camera calibration error, timing uncertainty, lens distortion, exposure response, or uncertainty in orbital state. Those effects must be modeled or measured before using the labels as a complete proxy for flight imagery.')

page()
add_heading('5. LIGHTING, BRIGHTNESS, AND VISUAL EFFECT DIAGNOSTICS', 1)
add_heading('5.1 Brightness variation during target tumble', 2)
add_body('The target’s apparent brightness changes because the target rotates relative to the directional Sun and the camera. Rotation changes which faces point toward the light, which are shadowed, and whether a reflective surface sends more energy toward the camera. The effect is strongest when facets or reflective materials have direction-dependent appearance. Changes in frame exposure or clipped highlight values can also make the variation look more abrupt, so the trajectory alone cannot distinguish physical tumbling from a rendering artifact.')
add_body('A diagnostic comparison was requested with three otherwise-matched tumble rates: frozen at 0°/s, slow at 2–5°/s, and the current 5–15°/s range, holding distance, lens, solar aspect, frame rate, and clip length fixed. The user reported that the brightness flicker was no longer present after the clipping-related change and considered clipping the likely cause. The report treats this as a successful troubleshooting observation, not a calibrated photometric validation.')
add_heading('5.2 Generic glow comparison', 2)
add_body('To assess whether post-processing made the scenes more legible, plain renders were compared with two levels of a generic glow effect for each of the four scene modes and three optics. The contact sheets in Appendix A preserve this comparison. The effect can produce a visible halo in some views, but it does not behave consistently across modes and can look artificial. When the bright source is outside the view, a screen-space glow does not reproduce a physically complete optical flare response. The glow was therefore retained as a diagnostic comparison rather than adopted as the baseline rendering.')
add_heading('5.3 Optical interpretation', 2)
add_body('A target should not automatically appear to glow simply because it is illuminated. A sharp glint depends on the surface material, source direction, viewing direction, and the sensor’s point-spread and saturation behavior. Earth background, Sun-in-field, Sun-behind-target, and Sun-side-light cases should be inspected separately because one generic effect cannot represent all of them. The next realism step is calibration against camera and lens characteristics, including exposure, saturation/bloom, and flare response, rather than increasing glow until it is visually prominent.')

page()
add_heading('6. CURRENT STATUS, LIMITATIONS, AND NEXT STEPS', 1)
add_heading('6.1 Current status', 2)
add_body('The project has moved through three distinct simulation stages: an imported-mesh stereo still-image pilot; an Unreal Engine approach-sequence prototype after the mission question changed; and a return to Blender for scripted range and scene-condition studies with a procedural small target. These are enabling steps toward the larger computer-vision objective for a debris-capture probe. The work has established controllable scene generation and label export, plus diagnostic comparisons for selected lighting effects. It has not yet implemented or evaluated the target detector, tracker, pose estimator, guidance interface, or a flight-qualified optical model.')
add_heading('6.2 Limitations', 2)
for item in [
    'The current small target is a simplified procedural model and does not reproduce a complete spacecraft’s detailed material and geometry response.',
    'The camera motion is a controlled line-of-sight closure, not a validated orbital rendezvous trajectory.',
    'The video pass renders only one camera and therefore does not quantify stereo depth performance.',
    'The current test renders use reduced resolution; high-resolution completion and output audits remain necessary.',
    'The Earth, starfield, atmosphere, glare, and material response are scene approximations rather than calibrated measurements of on-orbit imagery.',
    'The local Earth scene dependency must be made portable so another machine can reproduce the run.',
    'No trained detector, pose estimator, filter, or robotic controller has yet been evaluated on these images. The current scenes also do not establish how a tracker behaves around other spacecraft or target-like background objects.',
]: add_bullet(item)
add_heading('6.3 Next steps', 2)
for item in [
    'Package scene assets and configuration so each environment can be regenerated on another machine.',
    'Run one short validation clip for each of the four scene modes and inspect image output alongside pose and bounding-box labels.',
    'Complete the configured four-distance, three-optic, four-mode run and record failed or incomplete combinations.',
    'Measure pixel footprint, visibility, and feature resolution by distance; distinguish simple detection from shape resolution and pose usability.',
    'Repeat matched frozen, slow, and current-tumble tests to confirm brightness stability after the clipping fix.',
    'Calibrate exposure, saturation, sensor noise, and lens flare before enabling those effects in baseline data.',
    'Use the validated images to select an initial detection and tracking baseline with the supervisor; design tests for false associations from stars and other spacecraft; keep stereo evaluation as a separately designed experiment.',
]: add_bullet(item)

page()
add_heading('7. CONCLUSION', 1)
add_body('The project’s overarching purpose is to develop the computer-vision capability needed by a space-debris-capture probe. It began with broad research into spacecraft vision and rendezvous, then prioritized optical feasibility and synthetic data generation as the first enabling task. Its early Blender pipeline used an imported textured satellite model and randomized stereo still images at short ranges. Later requirements focused on reacquiring a small CubeSat over a much larger distance envelope, prompting a short Unreal Engine feasibility prototype and then a return to Blender for more direct scripted control.')
add_body('The current work separates selected-range still images from approach videos and varies optics, distance, target tumble, Sun direction, and Earth placement. Early sample-label validation and later scene diagnostics provide useful checks, while also showing why historical results and current settings must remain clearly distinguished. The immediate milestone is a portable, completed optical run with audited labels and quantitative pixel-scale analysis. The subsequent computer-vision phase can use those images to benchmark detection and tracking, then estimate relative pose and assess how reliably those outputs can support approach decisions.')

page()
add_heading('REFERENCES', 1)
add_body('The initial literature review covered published work on spacecraft six-degree-of-freedom pose estimation, synthetic spacecraft datasets including SPEED/SPEED+, stereo correspondence under challenging illumination, silhouette-based pose estimation, tumbling-target tracking, and visual-servoing methods. The survey guided the project scope but did not supply implemented algorithms in the work reported here.')
add_body('The literature survey established the project context; these papers are cited as representative sources reviewed during that stage, not as methods implemented in this project:')
for item in [
    'Sharma, S. and D’Amico, S. (2019). Pose Estimation for Non-Cooperative Spacecraft Rendezvous Using Neural Networks. arXiv:1906.09868.',
    'Park, T. H., Märtens, M., Lecuyer, G., Izzo, D., and D’Amico, S. (2021). SPEED+: Next-Generation Dataset for Spacecraft Pose Estimation across Domain Gap. arXiv:2110.03101.',
    'Zhang, L., Zhu, F., Hao, Y., and Pan, W. (2017). Optimization-based non-cooperative spacecraft pose estimation using stereo cameras during proximity operations. Applied Optics, 56(15), 4522–4531. https://doi.org/10.1364/AO.56.004522.',
    'Blender Foundation. Blender Manual and Python API documentation. https://docs.blender.org/.',
    'Epic Games. Unreal Engine 5 Documentation. https://dev.epicgames.com/documentation/en-us/unreal-engine/.',
]: add_body(item)
# Appendix comparison sheets from the diagnostic run already produced for all four modes.
page()
add_heading('APPENDIX A. FOUR-MODE GLOW COMPARISON RENDERS', 1)
add_body('Each contact sheet compares three optics (rows: 35 mm, 550 mm, 1300 mm) and three render variants (columns: plain, lower generic glow, higher generic glow) for the named scene mode. These are diagnostic test renders. The glow settings are not claimed to represent a calibrated camera lens or flight sensor.')
figdir = ROOT / 'data' / 'all_mode_effect_diagnostics' / 'run_01'
for mode in range(1, 5):
    img = figdir / f'mode_{mode}' / f'mode_{mode}_contact_sheet.png'
    if img.exists():
        if mode > 1:
            page()
        add_heading(f'Mode {mode}', 2)
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(4)
        para.add_run().add_picture(str(img), width=Inches(6.45))
        labels = {
            1: 'Full target illumination, Sun on the camera side, Earth near the field edge.',
            2: 'Earth behind the target, Sun on the camera side.',
            3: 'Sun behind the target, Earth near the field edge.',
            4: 'Earth behind the target, side illumination.',
        }
        add_caption(labels[mode] + ' Rows are optics; columns are plain and two generic glow levels.')
    else:
        add_body(f'Mode {mode} contact sheet was not found in the workspace at authoring time.')

# Footer page number, with a blank first-page footer to preserve the template cover.
sec = doc.sections[0]
sec.different_first_page_header_footer = True
footer = sec.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
run = footer.add_run()
set_font(run, size=9)
fld = OxmlElement('w:fldSimple')
fld.set(qn('w:instr'), 'PAGE')
run._r.addnext(fld)

doc.core_properties.title = 'Computer Vision for Space Debris Capture'
doc.core_properties.subject = 'Mid-semester design project progress report'
doc.core_properties.author = 'Sanchit Dhamanaskar'
doc.save(str(OUT))
print(OUT)


