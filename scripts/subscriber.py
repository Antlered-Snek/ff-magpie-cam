# Modules
import io
import os
import paho.mqtt.client as mqtt
from time import sleep

# Internal Modules
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))			# Sees relative to project root
from config.config		import *
from publisher			import *



def on_connect(client, userdata, flags, reason_code, properties):
	print(f"Connected with result code: {reason_code}")
	client.subscribe(TOPIC, qos=0)
	print(f"Subscribed to topic: {TOPIC}")


_latest_payload: cv2.typing.MatLike | None = None
def on_message(client, userdata, msg):
	global _latest_payload
	_latest_payload = msg.payload
	

def main() -> None:
	global _latest_payload
	try:
		# Only run if is connected to MQTT Broker
		client = initialize_mqtt("test-reader", on_connect)
		client.on_message = on_message
		
		while True:

			# Only runs when received payload
			if _latest_payload is not None:
				# Decode image
				np_arr = np.frombuffer(_latest_payload, dtype=np.uint8)
				frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
				if frame is not None:	cv2.imshow("MQTT Camera Stream", frame)		# Display Image
				_latest_payload = None												# Reset
			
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