import io
import os
import paho.mqtt.client as mqtt
from PIL import Image

BROKER = "7503675067f447b596abaa45d5df9c17.s1.eu.hivemq.cloud"  # Or your HiveMQ Cloud cluster URL
PORT = 8883  # Use 8883 with TLS if connecting to HiveMQ Cloud
TOPIC = "devices/+/image"  # Replace with your actual image topic
SAVE_DIR = "received_images"

os.makedirs(SAVE_DIR, exist_ok=True)


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"Connected with result code: {reason_code}")
    client.subscribe(TOPIC, qos=1)
    print(f"Subscribed to topic: {TOPIC}")


def on_message(client, userdata, msg):
    try:
        image = Image.open(io.BytesIO(msg.payload))
        image.verify()  # Confirm the payload is a valid image stream

        # Reopen after verify() because verify() leaves the stream in a checked state
        image = Image.open(io.BytesIO(msg.payload))
        filename = os.path.join(SAVE_DIR, f"frame_{msg.timestamp or 'latest'}.jpg")
        image.save(filename, format="JPEG")
        print(f"Saved {filename} ({image.size[0]}x{image.size[1]})")

        # Opens the image in your OS image viewer (best for occasional frames, not rapid video)
        image.show()
    except Exception as exc:
        print(f"Failed to decode JPEG on topic '{msg.topic}': {exc}")


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message

# Uncomment and fill in if using HiveMQ Cloud with username/password and TLS:
# client.username_pw_set("your_username", "your_password")
# client.tls_set()

client.connect(BROKER, PORT, keepalive=60)
client.loop_forever()