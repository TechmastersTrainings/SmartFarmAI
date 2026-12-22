import torch
import csv
import shutil
from pathlib import Path
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODEL_ID = "openai/clip-vit-base-patch32"
BATCH_SIZE = 16

device = "mps" if torch.backends.mps.is_available() else "cpu"

print("Processing device:", device)

processor = CLIPProcessor.from_pretrained(
    MODEL_ID, local_files_only=True
)

model = CLIPModel.from_pretrained(
    MODEL_ID, local_files_only=True
).to(device)

model.eval()

prompts = [
    "a photograph of a real living elephant",
    "a statue or sculpture of an elephant",
    "a toy or artificial elephant",
    "a painting or cartoon of an elephant",
    "a photograph of farmland or agricultural crops",
    "a photograph of cattle or other farm animals",
    "a photograph of trees or natural vegetation",
    "a photograph of an indoor room",
    "a photograph of an urban street or building",
    "a photograph of people without elephants"
]

review_dir = Path("dataset_review")
review_dir.mkdir(exist_ok=True)

results = []
total_flagged = 0

for category in ["elephant", "non_elephant"]:

    files = sorted(Path("dataset", category).glob("*.jpg"))

    flagged_dir = review_dir / category
    flagged_dir.mkdir(exist_ok=True)

    flagged_count = 0

    print(f"\nScanning {category}: {len(files)} images")

    for start in range(0, len(files), BATCH_SIZE):

        batch = files[start:start + BATCH_SIZE]

        images = []

        for path in batch:
            with Image.open(path) as img:
                images.append(img.convert("RGB"))

        inputs = processor(
            text=prompts,
            images=images,
            return_tensors="pt",
            padding=True
        )

        inputs = {
            key: value.to(device)
            for key, value in inputs.items()
        }

        with torch.inference_mode():
            outputs = model(**inputs)
            probabilities = (
                outputs.logits_per_image
                .softmax(dim=1)
                .cpu()
                .numpy()
            )

        for path, scores in zip(batch, probabilities):

            best = int(scores.argmax())
            confidence = float(scores[best])

            flagged = False
            reason = ""

            if category == "elephant":
                if best != 0 or scores[0] < 0.60:
                    flagged = True
                    reason = "Verify real elephant"

            else:
                if best in [0, 1, 2, 3]:
                    flagged = True
                    reason = "Possible elephant content"

                elif best in [7, 8]:
                    flagged = True
                    reason = "Indoor or urban scene"

            if flagged:
                shutil.copy2(
                    path, flagged_dir / path.name
                )
                flagged_count += 1
                total_flagged += 1

            results.append([
                category,
                path.name,
                prompts[best],
                round(confidence * 100, 2),
                "REVIEW" if flagged else "NOT FLAGGED",
                reason
            ])

        print(
            f"Processed {min(start + BATCH_SIZE, len(files))}"
            f"/{len(files)}",
            flush=True
        )

    print("Images flagged for review:", flagged_count)

with open(
    "dataset_review/review_report.csv",
    "w",
    newline=""
) as file:

    writer = csv.writer(file)

    writer.writerow([
        "Category",
        "Filename",
        "Predicted Description",
        "CLIP Score (%)",
        "Status",
        "Reason"
    ])

    writer.writerows(results)

print("\n========== DATASET REVIEW ==========")
print("Total images scanned:", len(results))
print("Images not flagged:", len(results) - total_flagged)
print("Images flagged:", total_flagged)
print("Original images: UNCHANGED")
print("Report: dataset_review/review_report.csv")
print("STATUS: SCAN COMPLETED")
print("====================================")
