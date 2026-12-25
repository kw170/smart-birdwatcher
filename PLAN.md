# Smart Birdwatcher project plan

A DIY solar-powered cedar bird feeder for Grandma in Anaheim Hills. The Raspberry Pi 5 runs capture, inference, the website, and storage. The phone opens the website over Wi-Fi. Sightings and media stay on the feeder, with no paid APIs, cloud compute, or subscriptions.

Work through the numbered iterations in order and check the completion criteria before buying parts for the next one. The laptop-only starter below can run alongside Iteration 1 because it needs no feeder hardware. Keep test results next to the checklist so you can repeat them after changes.

## Start today on the Windows laptop

**First milestone:** Open the journal and see one sighting created from a photo you already have.

- [x] Confirm Git and Python are available with `git --version` and `py --version`.
- [x] Create a virtual environment with `py -m venv .venv`. Use `.\.venv\Scripts\python.exe` to run Python and install project dependencies.
- [x] Add a `.gitignore` before committing code. Exclude virtual environments, local databases, captured media, secrets, and generated build files.
- [x] Start a small FastAPI app and record its dependencies so you can install them on Raspberry Pi OS later.
- [x] Add a file-based photo source and save one photo in a configurable media directory. Keep the source behind an interface that can also accept a Pi camera later.
- [x] Save a sighting in SQLite with a UTC timestamp, a manually entered species label, and a relative photo path. Keep database and media paths configurable.
- [x] Add an endpoint to list sightings and show the entry on a mobile-width journal page with the photo, species, and local time.
- [x] Restart the app and verify that the sighting still appears. Write down the exact commands needed to run it from a fresh clone.
- [x] Commit and push the working slice.

The upload, saved image, journal, and SQLite record were verified across a server restart with a generated test image. See the [README](README.md#run-the-journal-on-windows) to run the app and try your own photo.

## Iteration 1 — Build the gravity-fed feeder

**Goal:** A cleanable cedar feeder that dispenses seed and has room for the camera.

### Build and verify

- [ ] Finalize the dimensioned sketch and cut list. Use the draft 14 × 10 × 12 in body, 22 × 18 in roof, 25–35° roof slope, and roughly 4 in overhang as starting dimensions. Check those measurements together before cutting.
- [ ] Mark the hopper slot, tray, drainage, removable side shields, hinged refill lid, and camera mounting area on the drawing. Leave room for future wiring and easy access for cleaning.
- [ ] Price and buy the cedar, transparent reservoir panels, removable polycarbonate shields, stainless fasteners and hinges, drainage mesh, exterior finish, roof covering, and seed.
- [ ] Dry-fit the hopper and tray. Check that you can reach all seed-contact surfaces and adjust the slot before assembling the body.
- [ ] Assemble the feeder, smooth exposed edges, install the refill lid and roof, and apply and cure the finish per its instructions.
- [ ] Install the tray edges, drainage, and wind shields. Check that the open front gives birds clear entry and exit.
- [ ] Use a phone camera at the proposed camera position to check how much of the tray fits in frame. Record the distance and angle for Iteration 2.

### Before moving on

- [ ] Fill the hopper and confirm the chosen seed feeds into the tray as it empties without bridging or overflowing.
- [ ] Test rain runoff, tray drainage, and how well the roof and shields keep the seed dry. Correct any pooling or leaks.
- [ ] Empty, clean, reassemble, and refill the feeder without taking apart the main body.

## Iteration 2 — Add the smart camera on wall power

**Goal:** A Pi that shows live video on the local network and records visits automatically.

### Set up the Pi and capture pipeline

- [ ] Inventory the parts already on hand: Raspberry Pi 5 (4 GB), 27 W USB-C supply, cooler, and RTC battery.
- [ ] Get one 128 GB high-endurance microSD card, a Camera Module 3 Standard, and a 300 mm Pi 5-compatible camera ribbon cable. Confirm you can write the card from the laptop.
- [ ] Install the cooler and RTC battery with power disconnected. Use Raspberry Pi Imager to flash Raspberry Pi OS Lite (64-bit) and set the hostname, Wi-Fi, and SSH.
- [ ] Boot on wall power, connect over SSH, apply updates, and verify the clock and time zone. Check that the RTC retains time after a powered-off interval.
- [ ] Connect the camera with the board powered off. Verify that Raspberry Pi OS sees it and that you can capture a focused image at the tray distance.
- [ ] Clone the repo on the Pi, install dependencies in a fresh environment, and verify that the laptop-built journal opens and records a sighting.
- [ ] Add a Picamera2 source. Confirm that live streaming and event capture can share the camera without competing for access.
- [ ] Add camera-based motion detection with a tray region and a cooldown. Save a photo and short video with each confirmed motion event and link both to its SQLite record.
- [ ] Serve the live feed and journal on the local network. Require authentication for the feed and stored media.
- [ ] Set a limit for retained media and handle a full disk without losing the journal. Set up the app as a service that starts on boot and logs capture errors.

### Before moving on

- [ ] On a phone on the same Wi-Fi, open the live feed and play a saved clip.
- [ ] Simulate several visits and confirm timestamps, readable photos, playable clips, and no rapid duplicate recordings.
- [ ] Restart the Pi and check that the service comes back and the journal still works. Disconnect the internet while keeping local Wi-Fi and verify that captures still save.
- [ ] Record baseline capture settings, clip sizes, and daily storage estimates on the Pi.

## Iteration 3 — Identify birds and finish the journal

**Goal:** Identify birds locally by photo and song and make the results easy for Grandma to use.

The [laptop bird detection experiment](README.md#try-bird-detection-on-a-photo) gives you a baseline to try on bird photos and empty feeder scenes before the camera is available.

### Inference and data

- [ ] Get a USB microphone and PIR motion sensor. Check microphone placement, then compare PIR triggers with camera motion detection before choosing how to use them.
- [ ] Collect and label representative clear feeder photos of local species, plus empty frames and false triggers. Keep a separate evaluation set.
- [ ] Benchmark lightweight bird detection and species classification candidates using TensorFlow Lite or ONNX Runtime. Confirm the model licenses and Raspberry Pi OS ARM64 support.
- [ ] Connect the Pi camera capture pipeline to the Lite0 detector and AIY classifier in the standalone bird_inference package.
- [ ] On the Pi, measure accuracy, end-to-end latency, CPU and memory use, and power with and without inference. Select models based on the measured results.
- [ ] Add confidence thresholds and an unknown result. Store the model version, confidence, and whether the identification came from image or audio.
- [ ] Run BirdNET locally. Test with known calls and background recordings, and check microphone gain and wind noise. Link audio detections to visits only when the timing supports the match.

### Phone experience and reporting

- [ ] Build the React and TypeScript interface for the live feed, journal, sighting details, and species information.
- [ ] Add visit counts, species trends, and a weekly summary generated from SQLite. Use clear date ranges and display times in the feeder's local time zone.
- [ ] Add a new-species alert that fires once per confidently identified species. Test Web Push on Grandma's phone and record any HTTPS or internet dependency. Keep an in-app alert history accessible on the local network.
- [ ] Decide whether seed-level sensing is simple enough to include. If adopted, calibrate it for the hopper and test the low-seed alert. Record the decision either way.
- [ ] Test large text, high contrast, and simple navigation. Have Grandma try opening the live feed and finding the latest sighting if she's available.

### Before moving on

- [ ] Run the held-out clear-image evaluation and verify the 90% top-1 species identification target. Count unknown predictions as misses and record the sample size, species coverage, and results.
- [ ] Measure time from capture to saved species result on the Pi, with the normal app workload running. Verify the five-second target and record the measurement method.
- [ ] Verify offline capture, classification, journaling, and summary generation. Check that unauthorized clients cannot access the live feed or saved media.
- [ ] Verify new-species alert behavior, summary totals, uncertain identifications, and the main phone flows.

## Iteration 4 — Weatherproof the electronics

**Goal:** Protect electronics and maintain useful video and audio outdoors.

- [ ] Lay out the white IP65 electronics enclosure, outdoor battery enclosure, camera housing, cable glands, pressure vents, microphone membrane and windscreen, sealant, and UV-resistant conduit before cutting openings.
- [ ] Bench-fit the Pi and all connectors. Measure cooler clearance, plan cable bends and strain relief, and confirm you can remove the Pi and access its microSD card.
- [ ] Position the camera behind a clear window and the microphone behind its acoustic membrane. Check for reflections, autofocus problems, and muffled audio.
- [ ] Fit glands, drip loops, and pressure vents. Plan for condensation and confirm that enclosure layout allows the system to be serviced.
- [ ] Test the assembled enclosure for water entry with the electronics removed. Inspect the seals and the interior after testing.
- [ ] Run the installed Pi under normal capture and inference load, monitor temperatures and throttling, and check for condensation across outdoor temperature changes.

### Before moving on

- [ ] Confirm there is no visible water entry or condensation at the electronics after the planned tests.
- [ ] Confirm stable temperatures, readable images, usable microphone recordings, and access for maintenance.

## Iteration 5 — Install the feeder at Grandma's house

**Goal:** A stable, serviceable installation with Wi-Fi coverage at the final location.

- [ ] Choose the location after checking camera framing, refill and cleaning access, Wi-Fi strength, winter shade, and space for the future independently mounted solar panel.
- [ ] Verify the post, footing, mounting hardware, and future panel mount for site conditions and Santa Ana wind exposure. Confirm applicable site requirements and utility locating before digging.
- [ ] Get the ground-contact 4 × 4 post, footing materials, mounting plates, structural hardware, enclosure brackets and straps, battery shelf and retention hardware, camera bracket, cable ties, and finish from the verified measurements.
- [ ] Set the post and install the feeder at roughly five feet or the final reachable height. Mount the camera and electronics enclosure, fit the squirrel baffle, and secure the cables out of the way.
- [ ] Prepare the lower battery mounting location and verify that the shelf, enclosure and strap fit the planned battery.
- [ ] Check phone access to the feed and journal at the house. Use a suitable temporary power setup if needed for the outdoor test and inspect the installation after a windy day.

### Before moving on

- [ ] Verify secure mounting, unobstructed bird access, and clear framing throughout the tray.
- [ ] Refill and clean the feeder in place. Verify consistent Wi-Fi, live viewing, and saved visits from the final location.
- [ ] Confirm the panel location and seasonal sun exposure before ordering the solar parts.

## Iteration 6 — Add solar power and daylight scheduling

**Goal:** Run on solar and battery through daylight hours, including two daylight operating days without solar input.

### Design and bench test

- [ ] Measure Pi power during boot, idle, streaming, recording, and inference. Measure standby draw and estimate daily watt-hours using a real workload and day length.
- [ ] Compare measured energy needs, conversion losses, winter exposure, and usable battery energy against the planned 50 W panel and 12.8 V 20 Ah LiFePO4 battery.
- [ ] Verify the proposed MPPT, panel, battery BMS, and 5.1 V / 5 A Pi-compatible converter against manufacturer limits, including battery charge temperature and converter behavior during Pi startup.
- [ ] Draw and review the wiring and fuse layout before assembly. Verify conductor sizing, fuse placement and ratings, connectors, polarity, low-voltage protection, and enclosure fit.
- [ ] Confirm which low-voltage features the controller and BMS provide. Choose how to measure battery state of charge and how the power controller will coordinate a safe Pi shutdown and subsequent restart.
- [ ] Get the verified panel, battery, charge controller, adjustable bracket, converter, monitoring sensor, programmable power controller, low-voltage protection, and wiring and fusing parts.
- [ ] Bench-test the assembled power system. Verify stable Pi startup and capture under load and read battery level and charging status in the app.

### Schedule and field-test

- [ ] Implement sunrise startup and sunset shutdown using the feeder's location and time zone. Confirm the hardware can wake or reapply power after a shutdown, including when internet time is unavailable.
- [ ] Add low-battery behavior that saves active captures, reduces load, and shuts down cleanly before the battery reaches its cutoff. Verify restart after recovery.
- [ ] Test power interruption during recording, next-day startup, and Wi-Fi reconnection. Verify the journal database and completed clips remain readable.
- [ ] Mount the panel independently, route and secure cables, and verify solar charging and the full daily start and stop cycle at the installation site.
- [ ] Run a controlled two-day no-solar-input test with the normal daylight workload and overnight standby. Log battery state and energy use and verify that the feeder completes both daylight periods.

### Before calling the feeder complete

- [ ] Verify unattended sunrise startup, sunset shutdown, low-battery recovery, and two full daylight operating days without solar input.
- [ ] Review a week of field logs for missed visits, capture errors, storage growth, charging, shutdowns, and network recovery.
- [ ] Give Grandma the phone access link and short instructions for viewing sightings, refilling, and cleaning. Record how to recover the service and back up the journal and media locally.
