# NucLife

NucLife is a corrosion monitoring prototype for metal sheets. The Python dashboard displays five environmental readings and tracks thickness changes at marked points on each sheet.

![NucLife dashboard preview showing simulated readings](dashboard-preview.png)

**Prototype status** — The dashboard, USB parser and thickness calculations have been tested with simulated data. Physical board testing is pending.

To explore the software without hardware, launch the app in **Simulation** mode and open **Metal sheet**. The sample sheet at point A1 goes from 3.000 mm to 2.800 mm over 14 days, a 6.67% thickness loss.

## Run locally

Double-click **Start NucLife.cmd** on the configured Windows laptop. Keep the terminal open while logging. Use the local URL printed in the terminal if the browser does not open. Stop the app with Ctrl+C in that terminal.

For another computer with Python 3.12, run these commands from the repository root before launching.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## IoT monitor

Simulation generates synthetic environmental readings in memory. Live displays the last 10 minutes. The charts refresh every five seconds. Each card shows the time of its latest reading.

Arduino USB uses one physical board per test bench. Connect a USB data cable, close the Arduino Serial Monitor, select **Arduino USB**, choose the COM port and click **Connect**. Use **Rescan** if the board appeared after launch. The packet count increases as the app receives valid readings. Use **Disconnect** before uploading firmware. USB logging continues when switching dashboard views.

### USB format

Send one JSON object per line at 115200 baud. The app timestamps each packet on receipt. Temperature is in °C, relative humidity in percent, pH is unitless and conductivity is in mS/cm. Omit unavailable fields or use null. Example packet with three connected sensors:

```json
{"AirTemp":22.4,"SolutionTemp":24.1,"RelativeHumidity":51.8}
```

Copy `firmware/NucLifeSerial.h` next to the existing Arduino sketch. Include it with `#include "NucLifeSerial.h"` and use `Serial.begin(115200)` once in setup. After the sensors have updated, call `sendNucLife(AirTemp, SolutionTemp, RelativeHumidity)` every five seconds. Pass calibrated pH and conductivity as the fourth and fifth arguments if available. Use NAN for missing readings. Keep the existing cloud update loop running and avoid blocking delays. The header only formats readings. The board and sensor libraries determine how to acquire them.

## Metal sheet

Select Simulation for practice or Arduino USB for experiment records. The thickness form works with the board disconnected. Mark a repeatable point on each sheet and use the same sheet ID and point for each measurement. Enter the instrument reading in millimetres with the local measurement date and time.

The earliest reading at a point is its baseline. Loss equals baseline minus latest thickness. Percentage loss is loss divided by baseline times 100. The annualized rate equals positive loss times 365.25 divided by elapsed days. Interpret the rate alongside instrument uncertainty and repeatability. It assumes constant loss over the observed interval.

Experiment readings are stored in `data/nuclife.sqlite3`. Practice measurements use `data/simulation.sqlite3`. Keep a single writer for the experiment and back up the database after stopping the app. The project ignores the databases, local Python environment and credentials in Git.

