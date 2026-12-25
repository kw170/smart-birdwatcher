import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

import mediapipe as mp
import numpy as np
from PIL import Image, ImageDraw, ImageOps

MODEL_WEIGHTS_DIR = Path(__file__).resolve().parents[1] / "data" / "models"
DEFAULT_MODEL = MODEL_WEIGHTS_DIR / "efficientdet_lite0_int8.tflite"
DEFAULT_THRESHOLD = 0.35


@dataclass(frozen=True)
class BirdDetection:
    score: float
    box_xyxy: tuple[int, int, int, int]


def open_detector(model_path: Path, threshold: float) -> mp.tasks.vision.ObjectDetector:
    options = mp.tasks.vision.ObjectDetectorOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
        score_threshold=threshold,
        category_allowlist=["bird"],
    )
    return mp.tasks.vision.ObjectDetector.create_from_options(options)


def detect_birds(
    image: Image.Image, detector: mp.tasks.vision.ObjectDetector
) -> tuple[list[BirdDetection], float]:
    frame = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(image.convert("RGB")))
    started = perf_counter()
    result = detector.detect(frame)
    elapsed_ms = (perf_counter() - started) * 1000

    detections = []
    for detection in result.detections:
        box = detection.bounding_box
        left = max(0, box.origin_x)
        top = max(0, box.origin_y)
        right = min(image.width, box.origin_x + box.width)
        bottom = min(image.height, box.origin_y + box.height)
        if right > left and bottom > top:
            detections.append(
                BirdDetection(detection.categories[0].score, (left, top, right, bottom))
            )
    return detections, elapsed_ms


def write_preview(image: Image.Image, detections: Sequence[BirdDetection], path: Path) -> None:
    preview = image.convert("RGB")
    preview.info.clear()
    draw = ImageDraw.Draw(preview)
    line_width = max(2, min(preview.size) // 150)
    for detection in detections:
        left, top, right, bottom = detection.box_xyxy
        box = (left, top, right - 1, bottom - 1)
        draw.rectangle(box, outline="#102219", width=line_width * 2)
        draw.rectangle(box, outline="#cff764", width=line_width)

    with path.open("xb") as output:
        preview.save(output, format="JPEG", quality=92)


def main() -> None:
    parser = argparse.ArgumentParser(description="Find birds in a local photo with EfficientDet-Lite0.")
    parser.add_argument("photo", type=Path)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--preview", type=Path, help="Save a new JPEG with the detected boxes.")
    args = parser.parse_args()

    if not 0 <= args.threshold <= 1:
        parser.error("--threshold must be between 0 and 1")
    if not args.model.is_file():
        parser.error(f"Model file not found: {args.model}. See the setup in README.md.")
    if args.preview and args.preview.suffix.lower() not in (".jpg", ".jpeg"):
        parser.error("--preview must end in .jpg or .jpeg")

    try:
        with Image.open(args.photo) as source:
            image = ImageOps.exif_transpose(source)
        with open_detector(args.model, args.threshold) as detector:
            detections, elapsed_ms = detect_birds(image, detector)
        if args.preview:
            write_preview(image, detections, args.preview)
    except (OSError, ValueError, RuntimeError, Image.DecompressionBombError) as error:
        parser.exit(1, f"Bird detection failed: {error}\n")

    report = {
        "image_size_px": [image.width, image.height],
        "score_threshold": args.threshold,
        "inference_ms": round(elapsed_ms, 1),
        "birds": [asdict(detection) for detection in detections],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
