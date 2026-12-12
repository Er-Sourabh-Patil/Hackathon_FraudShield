
import random
import time
import uuid
import sys

from pathlib import Path
from datetime import datetime, timezone

from faker import Faker
import h3

# Import Kafka producer from project root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kafka.kafka_producer import (
    publish_transaction,
    flush_producer,
    get_delivery_stats
)

fake = Faker("en_IN")


# ---------------- CONFIGURATION ----------------

# Start with 10 events/sec for Confluent Basic testing.
# Increase only after verifying cluster capacity.
EVENTS_PER_SECOND = 10

CITIES = {
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
    "Delhi": (28.6139, 77.2090),
    "Bengaluru": (12.9716, 77.5946),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707)
}

CHANNELS = ["app", "QR", "collect"]


# Generate identities once
PAYER_VPAS = [
    f"{fake.user_name().lower()}@upi"
    for _ in range(1000)
]

PAYEE_VPAS = [
    f"{fake.user_name().lower()}@upi"
    for _ in range(1000)
]

CUSTOMER_DEVICES = {
    payer: f"DEV-{uuid.uuid4().hex[:8]}"
    for payer in PAYER_VPAS
}


# ---------------- TRANSACTION GENERATOR ----------------

def generate_transaction():

    payer = random.choice(PAYER_VPAS)
    payee = random.choice(PAYEE_VPAS)

    city = random.choice(list(CITIES.keys()))
    lat, lon = CITIES[city]

    transaction = {
        "txn_id": str(uuid.uuid4()),
        "payer_vpa": payer,
        "payee_vpa": payee,
        "amount": round(random.uniform(10, 50000), 2),
        "device_id": CUSTOMER_DEVICES[payer],
        "ip_city": city,
        "lat": lat,
        "lon": lon,
        "h3_index": h3.latlng_to_cell(lat, lon, 8),
        "channel": random.choice(CHANNELS),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "is_fraud_ground_truth": int(random.random() < 0.015)
    }

    return transaction


# ---------------- CONTINUOUS KAFKA GENERATOR ----------------

def start_generator():

    total_generated = 0
    previous_total = 0

    start_time = time.perf_counter()
    next_report = start_time + 1

    print("======================================")
    print("       FRAUDSHIELD SIMULATOR")
    print("======================================")
    print(f"Target throughput: {EVENTS_PER_SECOND} events/sec")
    print("Kafka topic: upi_txn")
    print("Generating and publishing transactions...")
    print("Press CTRL + C to stop.\n")

    try:

        while True:

            elapsed = time.perf_counter() - start_time

            target_total = int(elapsed * EVENTS_PER_SECOND)

            while total_generated < target_total:

                transaction = generate_transaction()

                publish_transaction(transaction)

                total_generated += 1

            now = time.perf_counter()

            if now >= next_report:

                current_rate = total_generated - previous_total

                print(
                    f"Generated: {total_generated:,} | "
                    f"Current rate: {current_rate:,} events/sec"
                )

                previous_total = total_generated
                next_report += 1

    except KeyboardInterrupt:

        print("\nStopping FraudShield generator...")

    finally:

        elapsed = time.perf_counter() - start_time

        print("\nWaiting for Kafka message deliveries...")

        remaining = flush_producer()

        delivered, failed = get_delivery_stats()

        print("\n========== FINAL REPORT ==========")
        print(f"Total generated: {total_generated:,}")
        print(f"Generation average: {total_generated / elapsed:,.2f} events/sec")
        print(f"Successfully delivered: {delivered:,}")
        print(f"Failed deliveries: {failed:,}")
        print(f"Undelivered at flush timeout: {remaining:,}")
        print("==================================")


if __name__ == "__main__":
    start_generator()
