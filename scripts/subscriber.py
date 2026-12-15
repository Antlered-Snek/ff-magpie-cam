# Modules
# import io
# import os
import paho.mqtt.client as mqtt
# import time

# Internal Modules
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))			# Sees relative to project root
from config.config		import *
from publisher			import *



def on_connect(client, userdata, flags, reason_code, properties):
	# Increase speed by disabling Nagle's algorithm
	sock = client.socket()
	if sock is not None:
		sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

	# Subscribe to TOPIC
	print(f"Connected with result code: {reason_code}")
	client.subscribe(TOPIC, qos=0)
	print(f"Subscribed to topic: {TOPIC}")


_latest_payload: bytes | None = None
def on_message(client, userdata, msg):
	global _latest_payload
	_latest_payload = msg.payload
	# print("rx", end=" ", flush=True)
	

def main() -> None:
	global _latest_payload
	try:
		# CV2 Window Settings
		cv2.namedWindow("MQTT Camera Stream", cv2.WINDOW_NORMAL)
		cv2.resizeWindow("MQTT Camera Stream", 640, 480)
		
		# Only run if is connected to MQTT Broker
		client = initialize_mqtt("test-reader", on_connect)
		client.on_message = on_message
		
		while True:

			# Only runs when received payload
			if _latest_payload is not None:

				# Get Payload into a Local Varible and reset
				payload = _latest_payload
				_latest_payload = None

				# Decode image
				np_arr = np.frombuffer(payload, dtype=np.uint8)
				frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
				if frame is not None:	cv2.imshow("MQTT Camera Stream", frame)		# Display Image

				# print(f"{(time.perf_counter() - t0)*1000:.0f}ms")
			
			# Input to quit
			if cv2.waitKey(1) & 0xFF == ord("q"):
				return
	except KeyboardInterrupt:
		pass
	finally:
		if client is not None:
			client.disconnect()
			client.loop_stop()
		cv2.destroyAllWindows()

if __name__ == "__main__":
	main()