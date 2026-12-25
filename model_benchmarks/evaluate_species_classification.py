import json
import re
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from model_benchmarks.evaluate_bird_detection import (
    BENCHMARK_DATA_DIR,
    IOU_THRESHOLD,
    intersection_over_union,
)
from bird_inference.bird_detector import DEFAULT_MODEL, DEFAULT_THRESHOLD, detect_birds, open_detector
from bird_inference.species_classifier import MODEL_DIR, lite_classifier, open_aiy_classifier

MANIFEST = BENCHMARK_DATA_DIR / "spot-a-test" / "species-labels.json"
ALIASES = {"picoides pubescens": "dryobates pubescens"}


def key(label):
    return re.sub(r"[^a-z0-9 ]", "", label.lower().replace("-", " ")).strip()


def species_key(label, names):
    label = key(label)
    if label in names:
        return names[label]
    # Some AIY classes distinguish subspecies. Score at species level.
    binomial = " ".join(label.split()[:2])
    return ALIASES.get(binomial, binomial)


def efficientnet_classifier():
    path = MODEL_DIR / "efficientnet_model.onnx"
    labels_by_id = json.loads((MODEL_DIR / "efficientnet_config.json").read_text())["id2label"]
    labels = [labels_by_id[str(index)] for index in range(len(labels_by_id))]
    cfg = json.loads((MODEL_DIR / "efficientnet_preprocessor_config.json").read_text())
    dimensions = (cfg["size"]["width"], cfg["size"]["height"])
    mean = np.array(cfg["image_mean"], dtype=np.float32)
    std = np.array(cfg["image_std"], dtype=np.float32)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name

    def predict(image):
        resized = image.resize(dimensions, Image.Resampling(cfg["resample"]))
        values = np.asarray(resized, dtype=np.float32) * cfg["rescale_factor"]
        values = (values - mean) / std
        if cfg["include_top"]:
            values /= std
        batch = np.ascontiguousarray(values.transpose(2, 0, 1)[None])
        return session.run(None, {input_name: batch})[0][0]

    return path, labels, predict


def detect_crops(samples):
    frames = []
    with open_detector(DEFAULT_MODEL, DEFAULT_THRESHOLD) as detector:
        with Image.open(MANIFEST.parent / samples[0]["file"]) as first:
            warmup = ImageOps.exif_transpose(first).convert("RGB")
        detect_birds(warmup, detector)
        for sample in samples:
            with Image.open(MANIFEST.parent / sample["file"]) as raw:
                image = ImageOps.exif_transpose(raw).convert("RGB")
            started = perf_counter()
            detections, _ = detect_birds(image, detector)
            crops = [(detection, image.crop(detection.box_xyxy)) for detection in detections]
            detection_ms = (perf_counter() - started) * 1000
            scale = image.size * 2
            remaining = {
                index: tuple(value * extent for value, extent in zip(box, scale))
                for index, box in enumerate(sample["bird_boxes_xyxy_normalized"])
            }
            matched_crops = []
            for detection, crop in sorted(crops, key=lambda pair: pair[0].score, reverse=True):
                best = max(
                    remaining, default=None,
                    key=lambda index: intersection_over_union(detection.box_xyxy, remaining[index]),
                )
                expected = None
                if best is not None and intersection_over_union(detection.box_xyxy, remaining[best]) >= IOU_THRESHOLD:
                    expected = sample["species"][best]
                    remaining.pop(best)
                matched_crops.append((detection, crop, expected))
            frames.append((sample, detection_ms, matched_crops))
    return frames


def benchmark(frames, classifier, names):
    path, labels, predict = classifier
    mapped_labels = [species_key(label, names) for label in labels]
    labeled_birds = sum(len(sample["species"]) for sample, _, _ in frames)
    predict(next(crop for _, _, crops in frames for _, crop, _ in crops))
    top1 = top3 = matched = unknown = unsupported = 0
    crop_times, frame_times, details = [], [], []
    for sample, detector_ms, crops in frames:
        frame_ms = detector_ms
        unsupported += sum(species["scientific"].lower() not in mapped_labels for species in sample["species"])
        for detection, crop, expected in crops:
            started = perf_counter()
            scores = predict(crop)
            order = np.argsort(-scores.astype(np.float32), kind="stable")
            ranked = list(dict.fromkeys(mapped_labels[i] for i in order))[:3]
            classify_ms = (perf_counter() - started) * 1000
            crop_times.append(classify_ms)
            frame_ms += classify_ms
            if expected:
                target = expected["scientific"].lower()
                matched += 1
                top1 += ranked[0] == target
                top3 += target in ranked
                unknown += ranked[0] in {"none", "background"}
            details.append({
                "photo": sample["id"],
                "box_xyxy": detection.box_xyxy,
                "expected": expected,
                "predicted_labels": [labels[i] for i in order[:5]],
                "top_3_species_keys": ranked,
            })
        frame_times.append(frame_ms)
    return {
        "model_file": path.name,
        "model_mb": round(path.stat().st_size / 1_000_000, 2),
        "classes": len(labels),
        "birds": labeled_birds,
        "covered": labeled_birds - unsupported,
        "matched_crops": matched,
        "top1_correct": top1,
        "top3_correct": top3,
        "unknown_predictions_on_matched_birds": unknown,
        "median_classifier_ms_per_crop": round(median(crop_times), 2),
        "median_pipeline_ms_per_bird_photo": round(median(
            duration for duration, (sample, _, _) in zip(frame_times, frames) if sample["species"]
        ), 2),
        "predictions": details,
    }


def main():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    samples = data["images"]
    names = {key(bird["common"]): bird["scientific"].lower() for row in samples for bird in row["species"]}
    frames = detect_crops(samples)
    coop_labels = re.findall(r'"([^"]+)"', (MODEL_DIR / "coopcam_labels.h").read_text())
    results = {
        "dataset": data["dataset"],
        "photos": len(samples),
        "detector_threshold": DEFAULT_THRESHOLD,
        "median_detection_and_crop_ms_per_bird_photo": round(median(
            ms for sample, ms, _ in frames if sample["species"]
        ), 2),
        "squirrel_photos_with_detections": sum(not sample["species"] and bool(crops) for sample, _, crops in frames),
        "models": {},
    }
    for name, make_classifier in (
        ("Google AIY Birds V1", open_aiy_classifier),
        ("Coop Cam Tiny MobileNetV2", lambda: lite_classifier(
            MODEL_DIR / "coopcam_birds.tflite", coop_labels, grayscale=True
        )),
        ("Chriamue EfficientNet-B2", efficientnet_classifier),
    ):
        report = benchmark(frames, make_classifier(), names)
        results["models"][name] = report
        print(name, {key: value for key, value in report.items() if key != "predictions"}, flush=True)
    (MANIFEST.parent / "species-results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
