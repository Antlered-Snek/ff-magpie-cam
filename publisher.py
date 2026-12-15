#!/usr/bin/env python3

# Modules
	# MQTT
import time
import ssl
import paho.mqtt.client as mqtt
import certifi

	# Modules (Internal)
from config.config 		import *


# Functions
def on_connect(client, userdata, connect_flags, reason_code, properties) -> None:
	if reason_code == 0:
		print("Connected to HiveMQ.")
	else:
		print(f"HiveMQ rejected the connection: {reason_code}")

def on_disconnect(client, userdata, disconnect_flags, reason_code, properties) -> None:
	if reason_code != 0:
		print(f"Disconnected from HiveMQ: {reason_code}")

def try_connection(client: mqtt.Client, hivemq_host: str, hivemq_port: int):
	try:
		print("Connecting to HiveMQ...")
		client.connect(HIVEMQ_HOST, HIVEMQ_PORT, keepalive=60)
		client.loop_start()
	except (OSError, socket.gaierror):
		print('No internet connection')



def initialize_mqtt(client_id: str, on_connect_func=on_connect, on_disconnect_func=on_disconnect) -> mqtt.Client:
	client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
	client.tls_set(ca_certs=certifi.where(), tls_version=ssl.PROTOCOL_TLS_CLIENT)
	client.username_pw_set(USERNAME, PASSWORD)
	client.on_connect	 = on_connect_func
	client.on_disconnect = on_disconnect_func
	
	# Connect to the HiveMQ broker
	try_connection(client, HIVEMQ_HOST, HIVEMQ_PORT)
	return client

_last_time: float = time.perf_counter()
def publish_frame_through_mqtt(client: mqtt.Client, frame: cv2.typing.MatLike) -> None:
	if not client.is_connected(): return
	global _last_time
	current_time: float = time.perf_counter()

	is_time_to_publish: bool = (current_time - _last_time) >= MQTT_INTERVAL 
	if (is_time_to_publish):
		# Turn MatLik to JPEG
		encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 70]					# Adjust JPEG quality (0-100) to balance bandwidth vs. clarity
		success, encoded_img = cv2.imencode(".jpg", frame, encode_param)

		# Send MQTT Payload if conversion is successful
		if success:
			payload = encoded_img.tobytes()
			client.publish(TOPIC, payload=payload, qos=0)

		#  Update Timer
		_last_time = current_time
		