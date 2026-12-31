"""Local storage and USB acquisition for a single NucLife test bench."""
import json
import math
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from pathlib import Path

import serial
from serial.tools import list_ports

FIELDS = ("AirTemp", "SolutionTemp", "RelativeHumidity", "pH", "Conductivity")
DATA = Path(__file__).resolve().parent / "data"


@contextmanager
def database(demo=False):
    DATA.mkdir(exist_ok=True)
    name = "simulation.sqlite3" if demo else "nuclife.sqlite3"
    with closing(sqlite3.connect(DATA / name, timeout=10)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS environment (
                recorded REAL PRIMARY KEY, port TEXT NOT NULL,
                AirTemp REAL, SolutionTemp REAL, RelativeHumidity REAL,
                pH REAL, Conductivity REAL
            );
            CREATE TABLE IF NOT EXISTS thickness (
                sheet TEXT, point TEXT, recorded REAL, mm REAL CHECK (mm > 0),
                PRIMARY KEY (sheet, point, recorded)
            );
        """)
        yield db


def parse_reading(line):
    packet = json.loads(line)
    if not isinstance(packet, dict):
        raise ValueError("Expected a JSON object")
    values = []
    for field in FIELDS:
        value = packet.get(field)
        if value is not None:
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"Invalid {field}")
            if field == "RelativeHumidity" and not 0 <= value <= 100:
                raise ValueError("Humidity outside 0–100%")
            if field == "Conductivity" and value < 0:
                raise ValueError("Negative conductivity")
        values.append(value)
    if all(value is None for value in values):
        raise ValueError("No sensor values")
    return values


def ports():
    return {p.device: f"{p.device} · {p.description}" for p in list_ports.comports()
            if "bluetooth" not in p.description.lower()}


class Receiver:
    """One reader per app process, independent of browser refreshes."""

    def __init__(self):
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.worker = None
        self.port = None
        self.status = "Disconnected"
        self.last = None
        self.count = 0
        self.rejected = 0

    def connect(self, port):
        with self.lock:
            if self.worker and self.worker.is_alive():
                return
            self.stop.clear()
            self.port = port
            self.status = "Waiting for sensor data"
            self.last = None
            self.count = self.rejected = 0
            self.worker = threading.Thread(target=self.read, daemon=True)
            self.worker.start()

    def disconnect(self):
        with self.lock:
            self.stop.set()
            if self.worker:
                self.worker.join(timeout=2)

    def read(self):
        try:
            with serial.Serial(self.port, 115200, timeout=0.5) as board:
                buffer = bytearray()
                while not self.stop.is_set():
                    buffer.extend(board.read_until(b"\n", 1024))
                    if len(buffer) > 1024:
                        buffer.clear()
                        self.rejected += 1
                    elif buffer.endswith(b"\n"):
                        try:
                            values = parse_reading(buffer)
                        except (ValueError, OverflowError, RecursionError):
                            self.rejected += 1
                        else:
                            received = time.time()
                            with database() as db:
                                db.execute("INSERT INTO environment VALUES (?,?,?,?,?,?,?)",
                                           (received, self.port, *values))
                            self.last = received
                            self.count += 1
                            self.status = "Receiving"
                        buffer.clear()
            self.status = "Disconnected"
        except (OSError, sqlite3.Error, ValueError) as error:
            self.status = f"Connection stopped · {error}"
        finally:
            self.port = None


def simulated_history(now):
    """Synthetic readings, one per minute, with a faster recent sample."""
    rows = []
    for age in range(15 * 86400, 600, -60):
        rows.append(simulated_packet(now - age))
    rows.extend(simulated_packet(now - age) for age in range(600, -1, -5))
    return rows


def simulated_packet(timestamp):
    day = timestamp / 86400
    cycle = math.sin(day * 2 * math.pi)
    variation = math.sin(timestamp / 85) + 0.6 * math.cos(timestamp / 19)
    return (timestamp, "Simulation", 22 + 2 * cycle + 0.3 * variation,
            25 + cycle + 0.2 * variation, 54 - 5 * cycle + variation,
            7.2 + 0.15 * math.sin(day) + 0.025 * variation,
            48 + math.cos(day * 2) + 0.3 * variation)


def history(demo, now):
    if demo:
        return simulated_history(now)
    with database() as db:
        return db.execute("SELECT * FROM environment WHERE recorded >= ? ORDER BY recorded",
                          (now - 15 * 86400,)).fetchall()


def thickness_history(demo):
    with database(demo) as db:
        if demo:
            db.executemany("INSERT OR IGNORE INTO thickness VALUES ('Demo sheet','A1',?,?)",
                           [(time.time() // 86400 * 86400 - (14 - day) * 86400, mm)
                            for day, mm in enumerate([3, 2.99, 2.98, 2.96, 2.95, 2.93, 2.92,
                                                      2.90, 2.88, 2.87, 2.86, 2.84, 2.83, 2.81, 2.80])])
        return db.execute("SELECT * FROM thickness ORDER BY recorded").fetchall()

