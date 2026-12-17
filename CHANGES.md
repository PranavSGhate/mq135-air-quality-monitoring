# Changes to the original project

The original files are preserved byte-for-byte in the first git commit (`Import original dashboard and hardware images (unmodified)`). To see every line that changed, run `git diff HEAD~1 -- dashboard/index.html`.

## File moves

| Original upload | New location | Change |
|---|---|---|
| `index.html` | `dashboard/index.html` | moved, then modified (see below). Kept as HTML; **not** converted to `app.py`, because the project has no Python backend |
| `Connections.png` (Fritzing diagram) | `hardware/circuit_diagram.png` | renamed only |
| `Circuit_Diagram.png` (photo of the build) | `hardware/hardware_setup.jpg` | renamed and converted from PNG to JPEG (quality 90) to cut the file size from 2.9 MB to 0.36 MB |

The two images were uploaded with their names swapped: the file called "Circuit_Diagram" was the photo. Each image was placed by what it actually shows.

## New files

| File | Why |
|---|---|
| `README.md` | project documentation |
| `CHANGES.md` | this file |
| `docs/working_principle.md` | how the sensor works, and why the readings aren't PPM/AQI |
| `firmware/README.md` | your sketch wasn't provided; this file records the serial format the dashboard expects. No `main.ino` was invented |
| `tests/test_dashboard.py`, `tests/requirements.txt` | automated browser tests (mock serial port), so the dashboard can be checked without hardware |
| `screenshots/dashboard.png` | real capture of the dashboard in its no-device state. Replace it with a capture from a live session |
| `.gitignore` | Python test caches |

**Not created:** `dashboard/app.py` and `dashboard/requirements.txt`. The dashboard is a static page that talks to the Arduino directly through Web Serial, so adding a Python server would duplicate what already works.

## Modifications to `dashboard/index.html`

Every bug listed as *reproduced* was confirmed by running the original file in headless Chrome against the same mock serial port that the tests use.

### A. Data honesty

| # | Change | Reason |
|---|---|---|
| A1 | **Removed demo mode**: `demoTick`, `startDemo`, `stopDemo`, `toggleDemo`, the demo button and the "DEMO MODE" badge | It started automatically on page load and fed random values (80–500) into the gauge, history, alerts **and CSV export**, mixed in with any real data. *Reproduced:* readings appeared with no device connected. |
| A2 | Removed the hard-coded initial `143` (gauge, raw-value card, 14% bar, "GOOD" label). The page now starts as `—` / NO DATA | The page showed a reading before any sensor data existed. |
| A3 | Relabelled "AQI" as **raw ADC (0–1023)** in the gauge, charts, stats, table and tooltips. Added an "Uncalibrated sensor" notice and a note on the threshold panel | `analogRead()` counts aren't an Air Quality Index or PPM. |
| A4 | Category descriptions now state the threshold rule (e.g. "At or above the project's Poor threshold (350)") instead of health claims ("Minimal health risk", "Unhealthy air. Avoid prolonged outdoor exposure") | Uncalibrated readings can't support health statements. |
| A5 | "TIME IN GOOD/POOR" → "SHARE IN GOOD/POOR" | The value is a percentage of readings, not a measure of time. |
| A6 | Added a "VIEWING IMPORTED LOG — NOT LIVE" badge, and the gauge title switches to "Last Logged Reading" for imported data. The table's Notes column became **Source** (live serial / imported) | Live and historical data can't be confused. |

### B. Bug fixes

| # | Bug | Fix |
|---|---|---|
| B1 | **Disconnect didn't close the port**: `port.close()` failed because the stream was still locked, and the error was swallowed. Reconnecting then failed with "The port is already open." *Reproduced.* | The `pipeTo()` promise is now stored. On disconnect, the code cancels the reader, waits for the pipe to finish, then closes the port. |
| B2 | **Unplugging the USB cable wasn't detected**: the status stayed "Arduino Connected". *Reproduced.* | Listens for `navigator.serial` `disconnect` events and for stream errors, and cleans up through one guarded `closePort()`. |
| B3 | The baud rate chosen on the **Arduino Setup** page was ignored, because the code always read the dashboard selector. *Reproduced: chose 115200, port opened at 9600.* | Both selectors stay in sync. The setup page's Connect button is also disabled while connected. |
| B4 | The parser took the first number in **any** line, so a banner like `MQ135 warming up` was recorded as a reading of 135. *Reproduced.* | A number after `AQI` is preferred. Otherwise only numbers not joined to letters are accepted. Non-data lines appear in the serial monitor as `[RX]`, and out-of-range values as `[IGNORED]`. `\r\n` line endings are handled. |
| B5 | If the Chart.js CDN failed, the whole script crashed (`Chart is not defined`), including the serial connection. *Reproduced.* | Charts are only created when Chart.js has loaded. Otherwise a notice replaces them and everything else works. |
| B6 | The gauge arc used a dash length of 440 against a real circumference of ~503, so the dial covered a lopsided 236°. At zero, the round line caps drew stray dots. | The dial is now a symmetric 270° arc (length 377). The fill is hidden when there's no data. Tick marks show the 300 and 350 thresholds. |
| B7 | The mini chart was titled "Last 60 Readings" but showed 120. | Title corrected. |
| B8 | **Clear Log** didn't reset the min value, max time/bar, stats panel, alerts or gauge. | All of them are reset by one `resetData()`. |
| B9 | Line colour changes were applied after `chart.update()`, so they appeared one reading late. | Each segment is coloured by its own category (Chart.js `segment` option). |
| B10 | The full timeline shared its data arrays with the mini chart, so it only ever showed 120 points. | It now shows the whole session. Over 1,500 points it averages into buckets and says so below the chart. |
| B11 | A global variable named `history` shadowed `window.history`. | Renamed to `readings`. |

### C. New features (all built on the existing Web Serial architecture)

| # | Feature |
|---|---|
| C1 | **Load CSV Log**: reopen a session exported earlier. It reads both the new export format and the original one (`#,Time,AQI Value,…`), and skips invalid rows with a count. |
| C2 | **Export CSV** now includes `timestamp_iso` (full date and time; the original export had time of day only) and a `source` column. Fields are quoted correctly, and the file name includes the time. |
| C3 | Connection freshness: the status shows "waiting for data" or "no data for Ns", and the card shows "Last reading: Ns ago". After a disconnect, the last value is labelled as stale. |
| C4 | The raw-value card shows the estimated A0 voltage, with the 5 V reference assumption stated. |
| C5 | **Responsive layout**: breakpoints at 1280, 900 and 600 px. Below 900 px the sidebar becomes a horizontally scrolling tab bar and the page scrolls normally. The original layout had `overflow: hidden` with fixed columns. |
| C6 | Keyboard access: nav items can be focused and activated with Enter/Space, and focus outlines are visible. |
| C7 | A memory cap of 200,000 readings, with the oldest dropped first. |
| C8 | Thresholds, ADC range and reference voltage are now named constants at the top of the script, so they're easy to match to the firmware. |
| C9 | The Setup page notes the OLED VCC discrepancy (3.3 V in the original page vs 5 V in the diagram), states that the example sketch isn't the full firmware, and lists the valid range. |

### Unchanged

The visual design (colours, fonts, panels, sidebar), every page and its purpose, the accepted serial formats, the 9600-baud default, the Web Serial approach, the CSV export button, the serial monitor, the alerts panel and the project/hardware details on the About page are all the same.
