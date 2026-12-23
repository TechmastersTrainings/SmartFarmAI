"""Build versioned cleaned dataset (dataset_v2) using Open Images GT + CLIP screening."""

import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import fiftyone as fo
import fiftyone.zoo as foz
import numpy as np
import torch
from PIL import Image, ImageDraw
from sklearn.model_selection import StratifiedShuffleSplit
from transformers import CLIPModel, CLIPProcessor


DATASET_V2_DIR = Path("dataset_v2")
REPORTS_DIR = Path("reports")
REVIEW_V2_DIR = Path("dataset_review/v2_contact_sheets")

TARGET_ELEPHANT = 650
TARGET_NON_ELEPHANT = 601
IMG_SIZE = (256, 256)
RANDOM_SEED = 42

BAD_ELEPHANT_GT = {
    "Sculpture", "Toy", "Bronze sculpture", "Bust", "Doll",
    "Stuffed toy", "Art", "Poster", "Drawing", "Picture frame",
}
FARM_PRIORITY_GT = {
    "Cattle", "Bull", "Cow", "Horse", "Sheep", "Goat", "Pig",
    "Tree", "Plant", "Flower", "Person", "Man", "Woman",
    "Land vehicle", "Tractor", "Building", "House", "Fence",
}

CLIP_MODEL_ID = "openai/clip-vit-base-patch32"
CLIP_PROMPTS = [
    "a photograph of a real living elephant",
    "a statue or sculpture of an elephant",
    "a toy or artificial elephant",
    "a painting or cartoon of an elephant",
    "a photograph of farmland or agricultural crops",
    "a photograph of cattle or other farm animals",
    "a photograph of trees or natural vegetation",
    "a photograph of an indoor room",
    "a photograph of an urban street or building",
    "a photograph of people without elephants",
]


def compute_dhash(img: Image.Image, hash_size: int = 8) -> int:
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = 0
    for val in diff.flatten():
        bits = (bits << 1) | int(bool(val))
    return bits


def hamming_distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def load_or_download_pool():
    existing = set(fo.list_datasets())
    if "smartfarm_v2_extra_elephants" not in existing:
        print("Downloading extra Elephant candidate pool from Open Images V7 (validation)...")
        foz.load_zoo_dataset(
            "open-images-v7",
            split="validation",
            label_types=["detections"],
            classes=["Elephant"],
            max_samples=300,
            dataset_name="smartfarm_v2_extra_elephants",
        )
    if "smartfarm_v2_train_elephants" not in existing:
        print("Downloading additional Elephant candidate pool from Open Images V7 (train)...")
        foz.load_zoo_dataset(
            "open-images-v7",
            split="train",
            label_types=["detections"],
            classes=["Elephant"],
            max_samples=1200,
            dataset_name="smartfarm_v2_train_elephants",
        )
    if "smartfarm_v2_extra_negatives" not in existing:
        print("Downloading extra Farm Negative candidate pool from Open Images V7...")
        foz.load_zoo_dataset(
            "open-images-v7",
            split="validation",
            label_types=["detections"],
            classes=["Cattle", "Horse", "Sheep", "Goat", "Tree"],
            max_samples=300,
            dataset_name="smartfarm_v2_extra_negatives",
        )
    return (
        [
            fo.load_dataset("smartfarm_elephants"),
            fo.load_dataset("smartfarm_v2_extra_elephants"),
            fo.load_dataset("smartfarm_v2_train_elephants"),
        ],
        [fo.load_dataset("smartfarm_negative_candidates"), fo.load_dataset("smartfarm_v2_extra_negatives")],
    )


def score_with_clip(samples: list, model, processor, device: str, batch_size: int = 16) -> list[np.ndarray]:
    all_probs = []
    for i in range(0, len(samples), batch_size):
        batch = samples[i : i + batch_size]
        imgs = []
        valid_idx = []
        for idx, s in enumerate(batch):
            try:
                with Image.open(s.filepath) as im:
                    imgs.append(im.convert("RGB").resize(IMG_SIZE))
                    valid_idx.append(idx)
            except Exception:
                pass
        if not imgs:
            all_probs.extend([np.zeros(len(CLIP_PROMPTS))] * len(batch))
            continue
        inputs = processor(text=CLIP_PROMPTS, images=imgs, return_tensors="pt", padding=True)
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.inference_mode():
            probs = model(**inputs).logits_per_image.softmax(dim=1).cpu().numpy()
        p_iter = iter(probs)
        for idx in range(len(batch)):
            if idx in valid_idx:
                all_probs.append(next(p_iter))
            else:
                all_probs.append(np.zeros(len(CLIP_PROMPTS)))
    return all_probs


def export_unique_images(
    candidates: list[dict],
    out_dir: Path,
    prefix: str,
    target_count: int,
    seen_hashes: list[int],
    seen_source_ids: set[str],
) -> tuple[list[dict], list[dict]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    kept = []
    skipped = []
    for item in candidates:
        if len(kept) >= target_count:
            break
        src_path = Path(item["filepath"])
        src_id = src_path.stem
        if src_id in seen_source_ids:
            skipped.append({**item, "reason": "duplicate_source_id"})
            continue
        try:
            with Image.open(src_path) as im:
                rgb = im.convert("RGB").resize(IMG_SIZE, Image.Resampling.LANCZOS)
                dhash = compute_dhash(rgb)
        except Exception:
            skipped.append({**item, "reason": "corrupted_image"})
            continue

        if any(hamming_distance(dhash, h) <= 4 for h in seen_hashes):
            skipped.append({**item, "reason": "near_duplicate_dhash"})
            continue

        seen_hashes.append(dhash)
        seen_source_ids.add(src_id)
        out_name = f"{prefix}_{len(kept) + 1:04d}.jpg"
        out_path = out_dir / out_name
        rgb.save(out_path, format="JPEG", quality=92)
        sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
        kept.append({
            **item,
            "out_name": out_name,
            "rel_path": f"{prefix}/{out_name}",
            "sha256": sha,
            "dhash": dhash,
        })
    return kept, skipped


def generate_contact_sheet(items: list[dict], out_path: Path, max_items: int = 25) -> None:
    if not items:
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subset = items[:max_items]
    cols = 5
    rows = math.ceil(len(subset) / cols)
    thumb = 160
    canvas = Image.new("RGB", (cols * thumb, rows * (thumb + 24)), (24, 24, 24))
    draw = ImageDraw.Draw(canvas)
    for idx, it in enumerate(subset):
        r, c = divmod(idx, cols)
        x0, y0 = c * thumb, r * (thumb + 24)
        with Image.open(DATASET_V2_DIR / it["rel_path"]) as im:
            canvas.paste(im.convert("RGB").resize((thumb, thumb)), (x0, y0))
        draw.text((x0 + 4, y0 + thumb + 4), f"{it['out_name']} ({it['clip_p0']:.2f})", fill=(230, 230, 230))
    canvas.save(out_path, quality=90)


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print("CLIP device:", device)
    processor = CLIPProcessor.from_pretrained(CLIP_MODEL_ID, local_files_only=True)
    model = CLIPModel.from_pretrained(CLIP_MODEL_ID, local_files_only=True).to(device)
    model.eval()

    ele_datasets, neg_datasets = load_or_download_pool()

    # 1. Gather & filter elephant candidates
    ele_raw = []
    for ds in ele_datasets:
        for s in ds:
            lbls = {d.label for d in (s.ground_truth.detections if s.ground_truth else [])}
            if "Elephant" in lbls and not (lbls & BAD_ELEPHANT_GT):
                ele_raw.append(s)
    print(f"Elephant pool after Open Images GT filter: {len(ele_raw)}")
    ele_probs = score_with_clip(ele_raw, model, processor, device)

    ele_candidates = []
    cleaning_log = []
    for s, probs in zip(ele_raw, ele_probs):
        best = int(probs.argmax())
        # Reject if CLIP top prediction is statue, toy, or painting/cartoon
        if best in (1, 2, 3) and probs[best] > 0.35:
            cleaning_log.append(["elephant", Path(s.filepath).name, "REMOVED_CLIP_NONREAL", f"prompt={best}:{probs[best]:.3f}"])
            continue
        ele_candidates.append({
            "filepath": s.filepath,
            "gt_labels": sorted({d.label for d in s.ground_truth.detections}),
            "clip_best": best,
            "clip_p0": float(probs[0]),
            "score": float(probs[0]) - float(probs[1] + probs[2] + probs[3]),
        })

    # Prioritize highest real-elephant confidence
    ele_candidates.sort(key=lambda x: x["score"], reverse=True)

    # 2. Gather & filter negative candidates
    neg_raw = []
    for ds in neg_datasets:
        for s in ds:
            lbls = {d.label for d in (s.ground_truth.detections if s.ground_truth else [])}
            if "Elephant" in lbls or "Mammoth" in lbls:
                cleaning_log.append(["non_elephant", Path(s.filepath).name, "REMOVED_GT_ELEPHANT", ",".join(sorted(lbls))])
                continue
            neg_raw.append(s)
    print(f"Negative pool after Open Images GT filter: {len(neg_raw)}")
    neg_probs = score_with_clip(neg_raw, model, processor, device)

    neg_candidates = []
    for s, probs in zip(neg_raw, neg_probs):
        best = int(probs.argmax())
        ele_sum = float(probs[0] + probs[1] + probs[2] + probs[3])
        if best in (0, 1, 2, 3) or float(probs[0]) > 0.20:
            cleaning_log.append(["non_elephant", Path(s.filepath).name, "REMOVED_CLIP_ELEPHANT", f"p0={probs[0]:.3f}"])
            continue
        lbls = {d.label for d in (s.ground_truth.detections if s.ground_truth else [])}
        farm_bonus = 1.0 if (lbls & FARM_PRIORITY_GT) else 0.0
        neg_candidates.append({
            "filepath": s.filepath,
            "gt_labels": sorted(lbls),
            "clip_best": best,
            "clip_p0": float(probs[0]),
            "score": farm_bonus + float(probs[4] + probs[5] + probs[6]) - ele_sum,
        })

    neg_candidates.sort(key=lambda x: x["score"], reverse=True)

    # 3. Export deduplicated dataset_v2
    seen_hashes: list[int] = []
    seen_source_ids: set[str] = set()

    kept_ele, skipped_ele = export_unique_images(
        ele_candidates, DATASET_V2_DIR / "elephant", "elephant", TARGET_ELEPHANT, seen_hashes, seen_source_ids
    )
    kept_neg, skipped_neg = export_unique_images(
        neg_candidates, DATASET_V2_DIR / "non_elephant", "non_elephant", TARGET_NON_ELEPHANT, seen_hashes, seen_source_ids
    )

    print(f"Exported dataset_v2 -> elephant: {len(kept_ele)}, non_elephant: {len(kept_neg)}")

    # Generate contact sheets for lowest-confidence borderline elephant samples
    borderline_ele = sorted(kept_ele, key=lambda x: x["clip_p0"])[:25]
    generate_contact_sheet(borderline_ele, REVIEW_V2_DIR / "elephant_borderline_25.jpg")

    # Save cleaning log
    with open(REPORTS_DIR / "dataset_v2_cleaning_log.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["category", "source_file", "action", "detail"])
        w.writerows(cleaning_log)

    # Create stratified 70/15/15 split
    all_items = [(1, x) for x in kept_ele] + [(0, x) for x in kept_neg]
    y = np.array([lbl for lbl, _ in all_items])
    idx = np.arange(len(all_items))

    sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.30, random_state=RANDOM_SEED)
    train_idx, temp_idx = next(sss1.split(idx, y))
    sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.50, random_state=RANDOM_SEED)
    val_sub, test_sub = next(sss2.split(temp_idx, y[temp_idx]))
    val_idx = temp_idx[val_sub]
    test_idx = temp_idx[test_sub]

    split_map = {}
    for i in train_idx:
        split_map[i] = "train"
    for i in val_idx:
        split_map[i] = "val"
    for i in test_idx:
        split_map[i] = "test"

    with open(REPORTS_DIR / "dataset_v2_split.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rel_path", "category", "label", "split", "sha256", "source_file"])
        for i, (lbl, item) in enumerate(all_items):
            cat = "elephant" if lbl == 1 else "non_elephant"
            w.writerow([item["rel_path"], cat, lbl, split_map[i], item["sha256"], Path(item["filepath"]).name])

    summary = {
        "total_images": len(all_items),
        "elephant_count": len(kept_ele),
        "non_elephant_count": len(kept_neg),
        "train_count": len(train_idx),
        "val_count": len(val_idx),
        "test_count": len(test_idx),
        "removed_gt_or_clip": len(cleaning_log),
        "skipped_duplicates_or_corrupt": len(skipped_ele) + len(skipped_neg),
        "random_seed": RANDOM_SEED,
    }
    with open(REPORTS_DIR / "dataset_v2_validation_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
