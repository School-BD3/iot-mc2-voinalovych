import json
import os
import random
import threading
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

CAM1_TOPIC = "warehouse/cam1/temp"
CAM2_TOPIC = "warehouse/cam2/temp"
CHILLER_SET_TOPIC = "warehouse/receiving/chiller/set"
CHILLER_STATE_TOPIC = "warehouse/receiving/chiller/state"

mode = "normal"
running = True
tick = 0
cam1_anomaly_temp = -17.0
chiller_state = "OFF"
client = None


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print(f"[MQTT] Connected to {MQTT_HOST}:{MQTT_PORT}")
        client.subscribe(CHILLER_SET_TOPIC, qos=1)
        client.publish(CHILLER_STATE_TOPIC, chiller_state, qos=1, retain=True)
    else:
        print(f"[MQTT] Connection failed: {reason_code}")


def on_message(client, userdata, message):
    global chiller_state
    command = message.payload.decode("utf-8", errors="replace").strip().upper()

    if command not in ("ON", "OFF"):
        print(f"[ACTUATOR] Ignored unknown command: {command!r}")
        return

    chiller_state = command
    client.publish(CHILLER_STATE_TOPIC, chiller_state, qos=1, retain=True)
    print(f"[ACTUATOR] Receiving chiller -> {chiller_state}")


def publish_temperature(topic, value):
    payload = "" if value is None else str(round(value, 2))
    result = client.publish(topic, payload, qos=1)
    if result.rc != mqtt.MQTT_ERR_SUCCESS:
        print(f"[MQTT] Publish failed for {topic}: {result.rc}")
    return payload


def command_loop():
    global mode, running, cam1_anomaly_temp

    print("\nCommands: normal | bad_data | anomaly | status | quit")
    while running:
        try:
            command = input("mode> ").strip().lower()
        except EOFError:
            break

        if command in ("normal", "bad_data", "anomaly"):
            mode = command
            if mode == "anomaly":
                cam1_anomaly_temp = -17.0
            print(f"[MODE] Switched to: {mode}")
        elif command == "status":
            print(f"[STATUS] mode={mode}, chiller={chiller_state}")
        elif command in ("quit", "exit"):
            running = False
            break
        elif command:
            print("Unknown command. Use: normal, bad_data, anomaly, status, quit")


def main():
    global client, tick, cam1_anomaly_temp, running

    if not MQTT_PASS:
        raise SystemExit(
            "MQTT_PASS is empty. Set MQTT_USER and MQTT_PASS in the project .env file."
        )

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="warehouse-sensors",
        protocol=mqtt.MQTTv311,
    )
    client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=15)

    print(f"[MQTT] Connecting to {MQTT_HOST}:{MQTT_PORT} ...")
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
    client.loop_start()

    input_thread = threading.Thread(target=command_loop, daemon=True)
    input_thread.start()

    print("[SENSORS] Started. Publishing every 3 seconds.")
    try:
        while running:
            tick += 1

            if mode == "anomaly":
                cam1_anomaly_temp = min(cam1_anomaly_temp + 0.3, 5.0)
                cam1 = cam1_anomaly_temp
                cam2 = 3.0 + random.uniform(-0.15, 0.15)
            else:
                cam1 = -17.0 + random.uniform(-0.2, 0.2)
                cam2 = 3.0 + random.uniform(-0.2, 0.2)

            if mode == "bad_data" and tick % 5 == 0:
                bad_value = {-99.0, 85.0}
                selected = random.choice(tuple(bad_value))
                cam1_payload = publish_temperature(CAM1_TOPIC, selected)
                publish_temperature(CAM2_TOPIC, None)
                print(
                    f"[BAD DATA] cam1={cam1_payload!r}, cam2=<empty> "
                    f"(message {tick})"
                )
            else:
                cam1_payload = publish_temperature(CAM1_TOPIC, cam1)
                cam2_payload = publish_temperature(CAM2_TOPIC, cam2)
                print(
                    f"[{mode.upper()}] cam1={cam1_payload} °C | "
                    f"cam2={cam2_payload} °C | chiller={chiller_state}"
                )

            time.sleep(3)

    except KeyboardInterrupt:
        print("\n[SENSORS] Stopping...")
    finally:
        running = False
        if client is not None:
            client.loop_stop()
            client.disconnect()
        print("[SENSORS] Stopped.")


if __name__ == "__main__":
    main()
