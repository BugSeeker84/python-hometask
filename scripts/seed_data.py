#!/usr/bin/env python3

import csv
import math
import os
import random

random.seed(42)

# Absoloute path, run in devcontainer
OUTPUT_FILE = '/app/data/telemetry_10k.csv'
TOTAL_ROWS = 10000


def generate_telemetry():
    """Generates synthetic bioreactor telemetry data."""
    data = []

    # Headers: timestamp (seconds), temperature (Celsius), dissolved oxygen (%)
    data.append(['timestamp', 'temp', 'do'])

    # Simulate an ongoing continuous process over 10,000 time steps (e.g., 5-second intervals)
    for i in range(TOTAL_ROWS):
        timestamp = i * 5.0

        # Temperature: oscillating around 37.0C with minor sensor noise
        temp = 37.0 + (0.5 * math.sin(i / 100.0)) + random.uniform(-0.1, 0.1)

        # Dissolved Oxygen: Sine wave to simulate dynamic gassing out and consumption
        # Base oscillates between 30 and 90. Clamped strictly to avoid exceeding 100
        # (which would break the log(C* - C_t) calculation).
        do_base = 60.0 + (30.0 * math.cos(i / 150.0)) + random.uniform(-1.0, 1.0)
        do = max(10.0, min(95.0, do_base))

        # Inject NaNs (nulls) 5% of the time
        if random.random() < 0.05:
            do_str = 'NaN'
        else:
            do_str = f"{do:.4f}"

        data.append([f"{timestamp:.1f}", f"{temp:.4f}", do_str])

    return data


def main():
    print(f"Generating synthetic telemetry dataset ({TOTAL_ROWS} rows)...")

    # Ensure data directory exists
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    data = generate_telemetry()

    with open(OUTPUT_FILE, 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerows(data)

    print(f"Success! Data written to: {OUTPUT_FILE}")

if __name__ == '__main__':
    main()