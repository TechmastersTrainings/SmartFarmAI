"""Dataset validation, duplicate detection, contact sheet generation, and leakage-free splitting."""

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from sklearn.model_selection import StratifiedGroupKFold, StratifiedShuffleSplit


DATASET_DIR = Path("dataset")
REVIEW_DIR = Path("dataset_review")
REPORTS_DIR = Path("reports")
CONTACT_SHEETS_DIR = REVIEW_DIR / "contact_sheets"

CLASSES = ["elephant", "non_elephant"]
EXPECTED_SIZE = (256, 256)
EXPECTED_MODE = "RGB"
RANDOM_SEED = 42


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_dhash(img: Image.Image, hash_size: int = 8) -> int:
    """Compute 64-bit difference hash (dHash) for near-duplicate detection."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = 0
    for val in diff.flatten():
        bits = (bits << 1) | int(bool(val))
    return bits


def hamming_distance(a: int, b: int) -> int:
    """Return Hamming distance between two integer hashes."""
    return (a ^ b).bit_count()


def generate_contact_sheets(
    flagged_rows: list[dict],
    output_dir: Path,
    cols: int = 5,
    rows: int = 5,
    thumb_size: int = 160,
    max_sheets_per_class: int = 5,
) -> int:
    """Generate thumbnail contact sheets for human review of CLIP-flagged images."""
    output_dir.mkdir(parents=True, exist_ok=True)
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for row in flagged_rows:
        if row.get("Status") == "REVIEW":
            by_cat[row["Category"]].append(row)

    sheets_created = 0
    per_sheet = cols * rows

    for category, items in by_cat.items():
        num_sheets = min(math.ceil(len(items) / per_sheet), max_sheets_per_class)
        for s in range(num_sheets):
            chunk = items[s * per_sheet : (s + 1) * per_sheet]
            canvas = Image.new(
                "RGB",
                (cols * thumb_size, rows * (thumb_size + 28)),
                color=(24, 24, 24),
            )
            draw = ImageDraw.Draw(canvas)
            for idx, item in enumerate(chunk):
                r, c = divmod(idx, cols)
                x0 = c * thumb_size
                y0 = r * (thumb_size + 28)
                img_path = DATASET_DIR / category / item["Filename"]
                if img_path.exists():
                    with Image.open(img_path) as im:
                        thumb = im.convert("RGB").resize((thumb_size, thumb_size))
                    canvas.paste(thumb, (x0, y0))
                label = f"{item['Filename'][:18]} ({item['CLIP Score (%)']}%)"
                draw.text((x0 + 4, y0 + thumb_size + 4), label, fill=(230, 230, 230))

            out_path = output_dir / f"{category}_review_sheet_{s + 1}.jpg"
            canvas.save(out_path, quality=90)
            sheets_created += 1

    return sheets_created


def build_duplicate_groups(records: list[dict], dhash_threshold: int = 4) -> list[dict]:
    """Cluster exact and near-duplicate images using union-find on SHA-256 and dHash."""
    n = len(records)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    sha_map: dict[str, int] = {}
    exact_pairs = []
    near_pairs = []

    for i, rec in enumerate(records):
        sha = rec["sha256"]
        if sha in sha_map:
            union(sha_map[sha], i)
            exact_pairs.append((records[sha_map[sha]]["rel_path"], rec["rel_path"], 0, "exact_sha256"))
        else:
            sha_map[sha] = i

    hashes = [r["dhash"] for r in records]
    for i in range(n):
        for j in range(i + 1, n):
            if find(i) == find(j):
                continue
            dist = hamming_distance(hashes[i], hashes[j])
            if dist <= dhash_threshold:
                union(i, j)
                near_pairs.append((records[i]["rel_path"], records[j]["rel_path"], dist, "near_dhash"))

    for idx, rec in enumerate(records):
        rec["group_id"] = find(idx)

    return exact_pairs + near_pairs


def assign_splits(records: list[dict]) -> None:
    """Assign leakage-free 70/15/15 train/val/test splits respecting duplicate groups."""
    y = np.array([1 if r["category"] == "elephant" else 0 for r in records])
    groups = np.array([r["group_id"] for r in records])
    indices = np.arange(len(records))

    # Check if any group spans multiple classes; if not, group-aware split works cleanly
    # Use StratifiedGroupKFold or group-level stratified split
    unique_groups = {}
    for idx, g in enumerate(groups):
        unique_groups.setdefault(g, []).append(idx)

    group_ids = np.array(list(unique_groups.keys()))
    group_labels = np.array([y[unique_groups[g][0]] for g in group_ids])

    sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.30, random_state=RANDOM_SEED)
    train_g_idx, temp_g_idx = next(sss1.split(group_ids, group_labels))

    temp_groups = group_ids[temp_g_idx]
    temp_labels = group_labels[temp_g_idx]

    sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.50, random_state=RANDOM_SEED)
    val_sub_idx, test_sub_idx = next(sss2.split(temp_groups, temp_labels))

    val_groups = set(temp_groups[val_sub_idx])
    test_groups = set(temp_groups[test_sub_idx])
    train_groups = set(group_ids[train_g_idx])

    for idx, rec in enumerate(records):
        g = rec["group_id"]
        if g in train_groups:
            rec["split"] = "train"
        elif g in val_groups:
            rec["split"] = "val"
        elif g in test_groups:
            rec["split"] = "test"
        else:
            rec["split"] = "train"


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    records = []
    invalid_files = []

    for category in CLASSES:
        cat_dir = DATASET_DIR / category
        files = sorted(cat_dir.glob("*.jpg"))
        for path in files:
            try:
                with Image.open(path) as img:
                    size_ok = img.size == EXPECTED_SIZE
                    mode_ok = img.mode == EXPECTED_MODE
                    dhash = compute_dhash(img)
                if not (size_ok and mode_ok):
                    invalid_files.append((str(path), img.size, img.mode))
                records.append({
                    "category": category,
                    "filename": path.name,
                    "rel_path": f"{category}/{path.name}",
                    "sha256": compute_sha256(path),
                    "dhash": dhash,
                    "width": img.size[0],
                    "height": img.size[1],
                    "mode": img.mode,
                })
            except Exception as exc:
                invalid_files.append((str(path), "ERROR", str(exc)))

    dup_pairs = build_duplicate_groups(records, dhash_threshold=4)
    assign_splits(records)

    # Save duplicate report
    dup_path = REPORTS_DIR / "duplicate_report.csv"
    with open(dup_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Image A", "Image B", "Hamming Distance", "Match Type"])
        writer.writerows(dup_pairs)

    # Save dataset split manifest
    split_path = REPORTS_DIR / "dataset_split.csv"
    with open(split_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["rel_path", "category", "label", "split", "group_id", "sha256"])
        for r in records:
            label = 1 if r["category"] == "elephant" else 0
            writer.writerow([r["rel_path"], r["category"], label, r["split"], r["group_id"], r["sha256"]])

    # Generate contact sheets from existing CLIP review report if present
    sheets_created = 0
    review_csv = REVIEW_DIR / "review_report.csv"
    if review_csv.exists():
        with open(review_csv, newline="") as f:
            flagged_rows = list(csv.DictReader(f))
        sheets_created = generate_contact_sheets(flagged_rows, CONTACT_SHEETS_DIR)

    # Summarize counts
    split_counts: dict[tuple[str, str], int] = defaultdict(int)
    for r in records:
        split_counts[(r["split"], r["category"])] += 1

    summary = {
        "total_images": len(records),
        "invalid_files": invalid_files,
        "exact_or_near_duplicate_pairs": len(dup_pairs),
        "contact_sheets_created": sheets_created,
        "split_counts": {f"{s}_{c}": n for (s, c), n in sorted(split_counts.items())},
        "random_seed": RANDOM_SEED,
    }

    with open(REPORTS_DIR / "dataset_validation_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
