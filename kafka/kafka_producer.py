
import os
import json

from dotenv import load_dotenv
from confluent_kafka import Producer

# Load environment variables from project root
load_dotenv()

config = {
    "bootstrap.servers": os.getenv("BOOTSTRAP_SERVERS"),
    "security.protocol": "SASL_SSL",
    "sasl.mechanisms": "PLAIN",
    "sasl.username": os.getenv("KAFKA_API_KEY"),
    "sasl.password": os.getenv("KAFKA_API_SECRET"),
    "client.id": "fraudshield-python-producer",
    "acks": "all",
    "enable.idempotence": True,
    "compression.type": "lz4",
    "linger.ms": 10,
    "batch.size": 65536
}

required = [
    "bootstrap.servers",
    "sasl.username",
    "sasl.password"
]

if not all(config.get(key) for key in required):
    raise ValueError("Missing Kafka credentials in .env")

producer = Producer(config)

delivered_count = 0
failed_count = 0


def delivery_report(err, msg):
    global delivered_count, failed_count

    if err is not None:
        failed_count += 1
        print(f"Kafka delivery failed: {err}")
    else:
        delivered_count += 1


def publish_transaction(transaction):
    producer.produce(
        topic="upi_txn",
        key=transaction["txn_id"],
        value=json.dumps(transaction),
        callback=delivery_report
    )

    producer.poll(0)


def flush_producer():
    producer.flush(30)



def get_delivery_stats():
    return delivered_count, failed_count
