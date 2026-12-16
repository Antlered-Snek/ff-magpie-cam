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
		print("Connected to MQTT Broker.")
		# Increase speed by disabling Nagle's algorithm
		sock = client.socket()
		if sock is not None:
			sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
			sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8192)
	else:
		print(f"MQTT Broker rejected the connection: {reason_code}")

def on_disconnect(client, userdata, disconnect_flags, reason_code, properties) -> None:
	if reason_code != 0:
		print(f"Disconnected from MQTT Broker: {reason_code}")

def try_connection(client: mqtt.Client, hivemq_host: str, hivemq_port: int):
	try:
		print("Connecting to MQTT Broker...")
		client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
		client.loop_start()
	except (OSError, socket.gaierror):
		print('No internet connection')



def initialize_mqtt(client_id: str, on_connect_func=on_connect, on_disconnect_func=on_disconnect) -> mqtt.Client:
	client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=True)
	# client.max_queued_messages_set(1)	# Optimize speed for QoS 1 and above
	client.tls_set(ca_certs=certifi.where(), tls_version=ssl.PROTOCOL_TLS_CLIENT)
	client.username_pw_set(USERNAME, PASSWORD)
	client.on_connect	 = on_connect_func
	client.on_disconnect = on_disconnect_func
	
	# Connect to the HiveMQ broker
	try_connection(client, MQTT_HOST, MQTT_PORT)
	return client

ENCODE_PARAM = [int(cv2.IMWRITE_JPEG_QUALITY), 40]					# Adjust JPEG quality (0-100) to balance bandwidth vs. clarity
_last_time: float = time.perf_counter()
_last_msg: mqtt.MQTTMessageInfo | None = None
def publish_frame_through_mqtt(client: mqtt.Client, frame: cv2.typing.MatLike, is_streaming: bool) -> None:
	if (not client.is_connected()) or (not is_streaming): return
	global _last_msg, _last_time
	current_time: float = time.perf_counter()

	not_too_fast:	bool	= (current_time - _last_time) > MQTT_INTERVAL
	last_msg_sent:	bool	= (_last_msg is None) or _last_msg.is_published()
	if not_too_fast and last_msg_sent:
		# Turn MatLik to JPEG
		# gray_scale				= cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
		small_frame				= cv2.resize(frame, (240, 180), interpolation=cv2.INTER_NEAREST)
		success, encoded_img	= cv2.imencode(".jpg", small_frame, ENCODE_PARAM)

		# Send MQTT Payload if conversion is successful
		if success:
			payload = encoded_img.tobytes()
			_last_msg = client.publish(TOPIC, payload=payload, qos=0, retain=False)
			_last_time = current_time
		