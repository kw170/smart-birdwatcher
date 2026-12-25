# Smart Birdwatcher

A DIY solar-powered bird feeder built around a Raspberry Pi 5. It will capture bird visits, identify species on the Pi, and make sightings available in a phone-friendly journal.

## Project layout

| Path | Purpose |
| --- | --- |
| `journal_web/web_server.py` | FastAPI journal, photo uploads, and species suggestion endpoint |
| `journal_web/sighting_storage.py` | SQLite sightings and original photo storage |
| `journal_web/templates/` and `journal_web/static/` | Journal page, styles, and browser interactions |
| `bird_inference/bird_detector.py` | EfficientDet Lite0 bird detection and a standalone photo command |
| `bird_inference/species_classifier.py` | Google AIY species identification from bird crops |
| `model_benchmarks/` | Offline evaluation of detection and species identification |
| `requirements/` | Separate dependency lists for the journal, inference, and benchmarks |
| `data/` | Local database, photos, model weights, and benchmark datasets |

The inference package can be used independently of FastAPI. The laptop journal calls it when the optional dependencies and models are installed. The Pi capture pipeline can import the same inference code when it is added.

Run the modules from the repository root using the commands below.

## Run the journal on Windows

From the repository folder in PowerShell, run the following commands. Use Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/journal.txt
.\.venv\Scripts\python.exe -m uvicorn journal_web.web_server:app
```

Open [the local journal](http://127.0.0.1:8000). Choose a JPEG, PNG, or WebP, select a suggested species or enter one yourself, and select **Save sighting**. The preview and journal show the full original photo. Select a saved photo to open it at full resolution. The journal displays times in the browser's time zone and stores them in UTC.

The SQLite database and photos are saved in the ignored `data/` directory. Set `BIRDWATCHER_DATA_DIR` before starting the app if you want a different data directory. This starter is for use on your own laptop. Keep Uvicorn on its default loopback address.

### Enable species suggestions

From the repository folder, install the optional runtime and download the models once. Restart Uvicorn afterward if it is already running.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements/bird-inference.txt
New-Item -ItemType Directory -Force .\data\models\species | Out-Null
Invoke-WebRequest -Uri 'https://huggingface.co/litert-community/MediaPipe-ObjectDetector-EfficientDet-Lite0/resolve/main/efficientdet_lite0_int8.tflite' -OutFile '.\data\models\efficientdet_lite0_int8.tflite'
Invoke-WebRequest -Uri 'https://www.kaggle.com/api/v1/models/google/aiy/tfLite/vision-classifier-birds-v1/3/download' -OutFile '.\data\models\species\aiy-birds.tar.gz'
tar -xf .\data\models\species\aiy-birds.tar.gz -C .\data\models\species 3.tflite
Move-Item -LiteralPath '.\data\models\species\3.tflite' -Destination '.\data\models\species\aiy_birds_v1.tflite'
Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/google-coral/test_data/master/inat_bird_labels.txt' -OutFile '.\data\models\species\coral_labels.txt'
```

Lite0 detects birds and AIY identifies them locally from the crops. Those crops are used during inference. New journal uploads are stored in their original file format and include any metadata in the file. The optional label list supplies common names. The 0.35 species score cutoff is provisional. You can still enter a label or use **Unknown** if there is no suggestion.

## Try bird detection on a photo

This laptop experiment runs the quantized EfficientDet-Lite0 object detector. It finds birds and returns their bounding boxes and scores. Species identification is a later step. The packages and model download once, then inference runs locally.

From PowerShell in the repository folder with the virtual environment created above:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements/bird-detection.txt
New-Item -ItemType Directory -Force .\data\models | Out-Null
Invoke-WebRequest -Uri 'https://huggingface.co/litert-community/MediaPipe-ObjectDetector-EfficientDet-Lite0/resolve/main/efficientdet_lite0_int8.tflite' -OutFile '.\data\models\efficientdet_lite0_int8.tflite'
.\.venv\Scripts\python.exe -m bird_inference.bird_detector 'C:\path\to\your-photo.jpg' --preview '.\data\bird-detection.jpg'
```

Use a new preview filename for each run. The detector prints boxes in pixel coordinates as left, top, right, bottom, with right and bottom exclusive. The reported time measures the detector call after the model loads. Try an empty feeder photo as well as a bird photo. Lowering `--threshold` from its default of `0.35` can pick up weaker detections and may also increase false positives.

The experiment runs independently from the journal. See the [MediaPipe Object Detector documentation](https://developers.google.com/edge/mediapipe/solutions/vision/object_detector#efficientdet-lite0-model-recommended) for the model details.

### Score a detector

The local benchmark lives in `data/bird-benchmark/`. It contains 160 images from Open Images validation, with 80 bird images, 80 human-verified no-bird images, and 110 labeled bird boxes. The manifest records the fixed image IDs, normalized boxes, image credits, and license links. Keep this subset for evaluation when tuning later models.

```powershell
.\.venv\Scripts\python.exe -m model_benchmarks.evaluate_bird_detection
```

Use `--model PATH` to compare another MediaPipe-compatible detector with a `bird` label. The report includes AP50 from the returned detections, precision and recall at the chosen score threshold, and the number of no-bird images with a false alert. A prediction needs at least 50% intersection over union with an unmatched labeled box to count as a hit. For the default score threshold, use `0.35`.

These scores measure bird detection on a balanced sample of general photos. Species identification and performance on real feeder footage need their own evaluations. See the [Open Images annotations and image sources](https://storage.googleapis.com/openimages/web/download.html).

### Score species identification on Spot A

The species benchmark uses source-checked Spot A images in `data/spot-a-test/species-labels.json` and the classifier files under `data/models/species/`. It detects birds with Lite0 before passing the same crops to each classifier.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements/model-benchmarks.txt
.\.venv\Scripts\python.exe -m model_benchmarks.evaluate_species_classification
```

The benchmark writes per-bird predictions and timing to `data/spot-a-test/species-results.json`. See the local comparison document for model sources and file names.

See [PLAN.md](PLAN.md) for the Windows laptop starter checklist and the completion criteria for each of the six build iterations.
