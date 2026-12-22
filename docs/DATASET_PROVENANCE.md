# Dataset Provenance & Cleaning Notes

## Source Dataset
The original dataset referenced in the project report is unavailable. A replacement dataset of **1,251** images was collected from **Google Open Images V7** via FiftyOne:
- `dataset/elephant/`: 650 images
- `dataset/non_elephant/`: 601 images
- Format: `256 × 256` RGB JPEG

## Licensing & Redistribution
Images from Google Open Images V7 are subject to their individual Creative Commons licenses (predominantly CC BY 2.0 / CC BY 4.0) as recorded in Open Images V7 metadata. Raw dataset images are excluded from this Git repository (`.gitignore`) to respect redistribution and repository size limits.

## Automated Screening Disclaimer
`clean_dataset.py` uses `openai/clip-vit-base-patch32` strictly as an automated **screening aid** to flag potential statues, paintings, toys, cartoons, or indoor/urban scenes into `dataset_review/` and `dataset_review/review_report.csv`, with thumbnail contact sheets in `dataset_review/contact_sheets/`.
- Original images are preserved unchanged.
- Automated CLIP screening **does not guarantee correct labels**; human visual confirmation is required for ambiguous flagged items.

## Duplicate & Leakage Prevention
`training/validate_dataset.py` verifies image readability, format (`256×256 RGB`), exact duplicates (SHA-256), and near-duplicates (64-bit dHash, Hamming distance `<= 4`), and assigns a deterministic `70/15/15` (`train`/`val`/`test`) split (`random_seed=42`) grouped by duplicate clusters so no duplicate or near-duplicate image appears across splits.
