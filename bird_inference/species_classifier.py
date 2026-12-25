from pathlib import Path
from threading import Lock
from zipfile import ZipFile

import numpy as np
from ai_edge_litert.interpreter import Interpreter
from PIL import Image

from bird_inference.bird_detector import DEFAULT_MODEL, DEFAULT_THRESHOLD, detect_birds, open_detector

MODEL_DIR = DEFAULT_MODEL.parent / "species"
AIY_MODEL = MODEL_DIR / "aiy_birds_v1.tflite"
MIN_SPECIES_SCORE = 0.35


def lite_classifier(path: Path, labels: list[str], grayscale: bool = False):
    runtime = Interpreter(model_path=str(path), num_threads=1)
    runtime.allocate_tensors()
    input_spec = runtime.get_input_details()[0]
    output_spec = runtime.get_output_details()[0]
    _, height, width, channels = input_spec["shape"]
    if channels != (1 if grayscale else 3) or len(labels) != output_spec["shape"][-1]:
        raise ValueError(f"Unexpected input or labels for {path.name}")

    def predict(image: Image.Image) -> np.ndarray:
        resized = image.convert("L" if grayscale else "RGB").resize(
            (int(width), int(height)), Image.Resampling.BILINEAR
        )
        pixels = np.asarray(resized)
        if grayscale:
            # Coop Cam expects [0, 1] grayscale quantized with zero point -128.
            pixels = (pixels.astype(np.int16) - 128).astype(np.int8)[..., None]
        runtime.set_tensor(input_spec["index"], pixels[None])
        runtime.invoke()
        return runtime.get_tensor(output_spec["index"])[0]

    return path, labels, predict


def open_aiy_classifier():
    with ZipFile(AIY_MODEL) as archive:
        labels = archive.read("probability-labels-en.txt").decode().splitlines()
    return lite_classifier(AIY_MODEL, labels)


class SpeciesSuggester:
    def __init__(self):
        _, self.labels, self.predict = open_aiy_classifier()
        # Map by scientific name because different model builds can have different label orders.
        self.common_names = {}
        label_file = MODEL_DIR / "coral_labels.txt"
        if label_file.is_file():
            for line in label_file.read_text(encoding="utf-8").splitlines():
                scientific_name, separator, common_name = line.partition(" (")
                if separator:
                    self.common_names[scientific_name] = common_name.removesuffix(")")
        self.detector = open_detector(DEFAULT_MODEL, DEFAULT_THRESHOLD)
        self.lock = Lock()

    def close(self) -> None:
        self.detector.close()

    def suggest(self, image: Image.Image) -> list[str]:
        candidates: dict[str, float] = {}
        with self.lock:
            detections, _ = detect_birds(image, self.detector)
            for detection in detections:
                with image.crop(detection.box_xyxy) as crop:
                    scores = self.predict(crop)
                index = int(np.argmax(scores))
                # AIY outputs uint8 probabilities with a scale of 1/256.
                score = float(scores[index]) / 256
                label = self.labels[index]
                if score >= MIN_SPECIES_SCORE and label not in {"None", "background"}:
                    species = " ".join(label.split()[:2])
                    name = self.common_names.get(species, species)
                    candidates[name] = max(score, candidates.get(name, 0))
        return sorted(candidates, key=candidates.__getitem__, reverse=True)[:3]
