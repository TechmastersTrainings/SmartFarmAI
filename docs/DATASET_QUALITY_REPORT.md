# Dataset Quality Report (V1 vs V2)

## Summary
The original `dataset/` (`1,251` images) is preserved untouched. A cleaned, versioned dataset (`dataset_v2/`) was built using Open Images V7 ground-truth annotations (`smartfarm_elephants`, `smartfarm_negative_candidates`, plus newly downloaded validation/train candidate pools) combined with `openai/clip-vit-base-patch32` screening.

## Key Findings in V1 Candidate Pools
- **Negative class contamination**: `301` candidate negative images contained `Elephant` in Open Images ground-truth detections, and `228` additional candidates were flagged by CLIP for elephant content.
- **Non-real elephant content**: `88` `Sculpture` and `40` `Toy` detections were found in `smartfarm_elephants` ground-truth, and `776` elephant candidates across the combined pool were removed by CLIP (`statue/sculpture`, `toy/artificial`, `painting/cartoon` > 0.35).
- **Duplicate & format filtering**: `191` duplicate source IDs or near-duplicates (`dHash <= 4`) were skipped across both classes.

## Final V2 Dataset Counts (`dataset_v2/`)
- **Elephant (real living elephants)**: `650` (`256×256` RGB JPEG)
- **Non-elephant (farm, cattle, horses, sheep, goats, trees, people, scenes)**: `601` (`256×256` RGB JPEG)
- **Total**: `1,251` (matches original report requirement)
- **Leakage-free stratified split (`seed=42`)**: `875` train / `188` validation / `188` test (`reports/dataset_v2_split.csv`)
- **Ambiguous review queue**: Lowest-confidence `25` borderline elephant images exported to `dataset_review/v2_contact_sheets/elephant_borderline_25.jpg` for optional human visual confirmation.
- **Cleaning log**: `reports/dataset_v2_cleaning_log.csv`
