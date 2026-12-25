# Smart Birdwatcher

A DIY solar-powered bird feeder built around a Raspberry Pi 5. It will capture bird visits, identify species on the Pi, and make sightings available in a phone-friendly journal.

## Run the journal on Windows

From the repository folder in PowerShell, run the following commands. Use Python 3.11 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app
```

Open [the local journal](http://127.0.0.1:8000). Enter a species name, choose a JPEG, PNG, or WebP, and select **Save sighting**. The photo appears under **Recent sightings**. The journal displays times in the browser's time zone and stores them in UTC.

The SQLite database and photos are saved in the ignored `data/` directory. Set `BIRDWATCHER_DATA_DIR` before starting the app if you want a different data directory. This starter is for use on your own laptop. Keep Uvicorn on its default loopback address.

See [PLAN.md](PLAN.md) for the Windows laptop starter checklist and the completion criteria for each of the six build iterations.
