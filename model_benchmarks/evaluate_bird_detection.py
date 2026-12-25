import argparse
import json
from pathlib import Path
from statistics import median

from PIL import Image

from bird_inference.bird_detector import (
    DEFAULT_MODEL,
    DEFAULT_THRESHOLD,
    BirdDetection,
    detect_birds,
    open_detector,
)

BENCHMARK_DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATASET = BENCHMARK_DATA_DIR / "bird-benchmark" / "ground-truth.json"
IOU_THRESHOLD = 0.5


def intersection_over_union(first, second) -> float:
    width = max(0, min(first[2], second[2]) - max(first[0], second[0]))
    height = max(0, min(first[3], second[3]) - max(first[1], second[1]))
    intersection = width * height
    first_area = (first[2] - first[0]) * (first[3] - first[1])
    second_area = (second[2] - second[0]) * (second[3] - second[1])
    return intersection / (first_area + second_area - intersection)


def match_boxes(detections: list[BirdDetection], boxes) -> list[tuple[float, bool]]:
    remaining = list(boxes)
    matches = []
    for detection in sorted(detections, key=lambda item: item.score, reverse=True):
        overlaps = [intersection_over_union(detection.box_xyxy, box) for box in remaining]
        matched = bool(overlaps and max(overlaps) >= IOU_THRESHOLD)
        if matched:
            remaining.pop(overlaps.index(max(overlaps)))
        matches.append((detection.score, matched))
    return matches


def summarize(matches, ground_truth_count: int, threshold: float) -> dict:
    ranked = sorted(matches, key=lambda item: item[0], reverse=True)
    true_positives = 0
    precision_recall = []
    for count, (_, matched) in enumerate(ranked, 1):
        true_positives += matched
        precision_recall.append((true_positives / count, true_positives / ground_truth_count))

    ap50 = sum(
        max((precision for precision, recall in precision_recall if recall >= step / 100), default=0)
        for step in range(101)
    ) / 101
    operating_point = [matched for score, matched in ranked if score >= threshold]
    tp = sum(operating_point)
    return {
        "ap50": round(ap50, 4),
        "score_threshold": threshold,
        "precision": round(tp / len(operating_point), 4) if operating_point else None,
        "recall": round(tp / ground_truth_count, 4),
        "true_positives": tp,
        "false_positives": len(operating_point) - tp,
        "false_negatives": ground_truth_count - tp,
    }


def score(manifest_path: Path, model_path: Path, threshold: float) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    samples = manifest["images"]
    ground_truth_count = sum(len(sample["bird_boxes_xyxy_normalized"]) for sample in samples)
    if ground_truth_count == 0:
        raise ValueError("The benchmark needs at least one labeled bird box.")

    matches = []
    inference_times = []
    negative_images = false_alert_images = 0
    with open_detector(model_path, threshold=0.0) as detector:
        for sample in samples:
            with Image.open(manifest_path.parent / sample["file"]) as image:
                if image.size != (sample["width"], sample["height"]):
                    raise ValueError(f"Unexpected image size for {sample['file']}.")
                detections, elapsed_ms = detect_birds(image, detector)
            scale = (sample["width"], sample["height"]) * 2
            boxes = [
                tuple(coordinate * extent for coordinate, extent in zip(box, scale))
                for box in sample["bird_boxes_xyxy_normalized"]
            ]
            matches.extend(match_boxes(detections, boxes))
            inference_times.append(elapsed_ms)
            if not boxes:
                negative_images += 1
                false_alert_images += any(detection.score >= threshold for detection in detections)

    return {
        "dataset": manifest["dataset"],
        "model": model_path.name,
        "images": len(samples),
        "bird_boxes": ground_truth_count,
        "negative_images": negative_images,
        "iou_threshold": IOU_THRESHOLD,
        **summarize(matches, ground_truth_count, threshold),
        "negative_images_with_alerts": false_alert_images,
        "median_inference_ms": round(median(inference_times), 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a bird detector on the fixed Open Images subset.")
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    args = parser.parse_args()
    if not 0 <= args.threshold <= 1:
        parser.error("--threshold must be between 0 and 1")
    try:
        result = score(args.dataset, args.model, args.threshold)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Benchmark failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
