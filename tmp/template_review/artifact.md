# DOCX template execution contract

## Reference and preservation
- Reference: `C:\Users\sanch\Downloads\Final_report_Format.docx` (read-only). SHA-256: `1ac069ceb4cfaa4dd4799de177af1f1ec69639edac0eb9850e5e1313af22c8ea`; 29,619 bytes.
- Companion style reference: `C:\Users\sanch\Downloads\3_1_DOP_mid_rep_dev_reference.pdf`; structural/style reference only. It is a different project; no names, facts, or prose may be reused.
- The original DOCX remains unchanged. The final editable copy belongs under `output\docx\` in the project workspace.

## Page system and visual evidence
- One section; portrait 8.268 x 11.693 in; margins L 1.000, R 0.590, T 1.000, B 0.690 in; header/footer offset 0.490 in.
- The blank template renderer failed because packaged LibreOffice is unavailable. The matching friend's report was rendered to `tmp/template_review/friend_png/page-01.png` through `page-08.png`; inspected front pages show title page, acknowledgments, certificate, abstract, contents, then body. The template is the authority for cover, BITS identity, title and frontmatter sequence.
- Preserve the cover-page BITS mark, section geometry, page border/paragraph formatting on cover and certificate where retained, and institutional wordmark. Use Times New Roman, centered frontmatter titles, justified report prose, conventional numbered chapters, restrained figures and captions.
- The friend PDF has page numbers on the lower right; final DOCX should retain/add a simple page number field in the footer if template's empty footer allows it without disturbing the cover.

## Slot map
- Body paragraphs 0-18: cover page; replace TITLE with project-specific report title; retain `[Student Name]`, `[Student ID]`, `[Mentor Name]`, `[Month Year]` placeholders because identity details were not supplied; course title is Design Project.
- Paragraphs 26 onward: frontmatter and body placeholders. Replace acknowledgment, certificate, abstract, static contents, blank chapter body with a report covering stages in timeline order.
- Preserve original title page institutional mark at paragraph 14. Do not reproduce the friend's name or PUF project.
- Append four all-scene diagnostic contact sheets as an appendix if assets remain available; label them as generic glow comparisons, not physically calibrated lens flare.

## Content and evidence controls
- Separate early imported textured satellite-mesh randomized stereo still-image prototype (2 m baseline; 6-16 m; paired left/right images; pose/light metadata; sample validation) from later procedural 15 cm CubeSat pipeline.
- Explain requirements change from broad literature survey to dataset-first work, then formal mission distances and lens feasibility, brief Unreal Engine prototype, and return to Blender for repeatable sweeps.
- Distinguish completed early sample/validation observations from current generator settings and any expected counts. Do not imply perception models, orbital dynamics, physical camera calibration, or full-resolution matrix are complete.
- Mention prior illumination/tumble diagnostic findings and the limits of the glow comparison. Exclude private chat platform details and code filenames from the report narrative.

## Fidelity and QA gates
- Final should be one editable DOCX copied from the retained template package, with template's frontmatter order and institutional framing.
- Static contents must have real section names and avoid invented page numbers unless a rendered layout confirms them.
- Render with the packaged `render_docx.py` and inspect every page. Current renderer limitation is recorded; seek an alternate Word render path. Do not claim visual QA if rendering cannot be performed.
