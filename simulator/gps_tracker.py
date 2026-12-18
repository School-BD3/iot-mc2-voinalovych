import json
import os
import time
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
if MQTT_HOST == "mosquitto":
    MQTT_HOST = "localhost"
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "warehouse_user")
MQTT_PASS = os.getenv("MQTT_PASS", "")

TELEMETRY_TOPIC = "warehouse/reefer/telemetry"
ONLINE_TOPIC = "warehouse/reefer/online"
PUBLISH_INTERVAL = 5

# Simulated warehouse location: Kyiv, 50.4501 N, 30.5234 E.
# The route approaches the warehouse, enters its 500 m geofence,
# then leaves it again.
ROUTE = [
    (50.4621, 30.5114),
    (50.4581, 30.5154),
    (50.4541, 30.5194),
    (50.4521, 30.5214),
    (50.4501, 30.5234),
    (50.4481, 30.5254),
    (50.4461, 30.5274),
    (50.4421, 30.5314),
    (50.4381, 30.5354),
    (50.4341, 30.5394),
]


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print(f"[MQTT] Connected to {MQTT_HOST}:{MQTT_PORT}")
    else:
        print(f"[MQTT] Connection failed: {reason_code}")


def main():
    if not MQTT_PASS:
        raise SystemExit(
            "MQTT_PASS is empty. Set MQTT_USER and MQTT_PASS in the project .env file."
        )

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="reefer-gps-tracker",
        protocol=mqtt.MQTTv311,
    )
    client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.reconnect_delay_set(min_delay=1, max_delay=15)

    # The broker publishes OFFLINE if this client disappears unexpectedly.
    client.will_set(ONLINE_TOPIC, payload="OFFLINE", qos=1, retain=True)

    print(f"[MQTT] Connecting to {MQTT_HOST}:{MQTT_PORT} ...")
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
    client.loop_start()

    try:
        client.publish(ONLINE_TOPIC, "ONLINE", qos=1, retain=True)
        print("[GPS] Tracker started. Route repeats automatically.")

        index = 0
        while True:
            lat, lon = ROUTE[index]
            payload = {
                "lat": lat,
                "lon": lon,
                "temp": round(-17.5 + ((index % 3) - 1) * 0.1, 1),
                "status": "moving",
            }
            client.publish(
                TELEMETRY_TOPIC,
                json.dumps(payload, ensure_ascii=False),
                qos=1,
            )
            print(
                f"[GPS] Point {index + 1}/{len(ROUTE)}: "
                f"lat={lat}, lon={lon}, temp={payload['temp']} °C"
            )

            index = (index + 1) % len(ROUTE)
            time.sleep(PUBLISH_INTERVAL)

    except KeyboardInterrupt:
        print("\n[GPS] Stopping normally...")
        # LWT is for unexpected disconnects; publish OFFLINE explicitly on Ctrl+C.
        client.publish(ONLINE_TOPIC, "OFFLINE", qos=1, retain=True).wait_for_publish()
    finally:
        client.loop_stop()
        client.disconnect()
        print("[GPS] Tracker stopped.")


if __name__ == "__main__":
    main()
