# Modules
import argparse
import json
import socket
import threading
from prompt_toolkit import prompt
from prompt_toolkit.patch_stdout import patch_stdout

# Internal Modules
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[1]))			# Sees relative to project root
from config.config import TELEMETRY_HOST, TELEMETRY_PORT, COMMAND_PORT

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))
# Available commands
	# height 0.35
	# angle 5
	# calibration start
	# streaming start/stop
	# target 10.96.240.1
	# quit




def parse_args() -> argparse.Namespace:
	# Create command-line options so the network ports can be changed if needed.
	parser = argparse.ArgumentParser(description="Receive ff-magpie-cam UDP telemetry and send camera settings.")
	parser.add_argument("--listen-host",				default=TELEMETRY_HOST)
	parser.add_argument("--listen-port",	type=int,	default=TELEMETRY_PORT)
	parser.add_argument("--command-port",	type=int,	default=COMMAND_PORT)
	return parser.parse_args()


def format_telemetry(payload: dict) -> str:
	"""Turn one telemetry packet into readable terminal text."""

	detections = payload.get("detections", [])
	fps = payload.get("fps")
	sequence = payload.get("sequence")
	summary = f"seq={sequence} fps={fps}"

	# A packet is still useful when no fasteners are currently detected.
	if not detections:
		return f"{summary} detections=none"

	lines = [summary]
	for detection in detections:
		center = detection.get("center", {})
		lines.append(
			"  "
			f"id={detection.get('id')} "
			f"class={detection.get('class_name')} "
			f"conf={detection.get('confidence')} "
			f"distance={detection.get('distance_m')}m "
			f"angle=({detection.get('angle_x_deg')},{detection.get('angle_y_deg')})deg "
			f"center=({center.get('x')},{center.get('y')})"
		)
	return "\n".join(lines)


def receive_telemetry(host: str, port: int, command_port: int, stop_event: threading.Event, camera_address_holder: dict) -> None:
	"""Listen for UDP telemetry in a background thread."""

	with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receive_socket:
		# Try Connection
		# Bind locally. the camera's TelemetrySender must target this computer's LAN IP.
		receive_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
		receive_socket.settimeout(0.5)

		bound = False
		while not stop_event.is_set() and not bound:
			try:
				receive_socket.bind((host, port))
				bound = True
			except OSError as error:
				print(f"\n[telemetry] Cannot bind UDP {host}:{port} ({error}). Retrying in 2s...")
				stop_event.wait(2.0)

		if not bound:
			return

		# After Successful Connection
		print(f"Listening for telemetry on UDP {host}:{port}")
		while not stop_event.is_set():
			try:
				data, address = receive_socket.recvfrom(65535)
			except socket.timeout:
				# Timeout lets the loop check stop_event instead of blocking forever.
				continue
			except OSError as error:
				print(f"Receive error: {error}")
				continue

			try:
				payload = json.loads(data.decode("utf-8"))
			except (UnicodeDecodeError, json.JSONDecodeError) as error:
				print(f"Invalid telemetry from {address[0]}:{address[1]}: {error}")
				continue

			if not isinstance(payload, dict):
				print(
					f"Invalid telemetry from {address[0]}:{address[1]}:"
					" expected a JSON object"
				)
				continue

			# Use the sender's IP as the default command target.
			camera_address_holder["address"] = (address[0], command_port)
			print(f"\n[{address[0]}:{address[1]}] {format_telemetry(payload)}")


def main() -> None:
	args = parse_args()

	# The receiver runs separately so it can print packets while the user types.
	stop_event = threading.Event()
	camera_address_holder = {"address": None}
	listen_host = args.listen_host					# This is a local bind address, not the camera's IP or telemetry destination
	receive_thread = threading.Thread(
		target=receive_telemetry,
		args=(
			listen_host,
			args.listen_port,
			args.command_port,
			stop_event,
			camera_address_holder,
		),
		daemon=True,
	)
	receive_thread.start()

	# This socket sends JSON command packets to ff-magpie-cam.
	command_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
	camera_address = None

	print(
		"Commands:\n"
		"  height <meters>\n"
		"  angle <degrees>\n"
		"  calibration <on|off|start>\n"
		"  streaming <start|stop>\n"
		"  target <camera-ip>\n"
		"  quit"
	)

	try:
		with patch_stdout():
			while True:
				try:
					line = prompt("> ").strip()
				except EOFError:
					line = "quit"

				if not line:
					continue

				# Split once so the command and its value are easy to process.
				parts = line.split(maxsplit=1)
				command = parts[0].lower()
				value = parts[1].strip() if len(parts) == 2 else ""

				if command in ("quit", "exit"):
					break

				if command == "target":
					if not value:
						print("Usage: target <camera-ip>")
						continue
					camera_address = (value, args.command_port)
					print(f"Command target set to {value}:{args.command_port}")
					continue

				# If no target was entered, use the IP from the latest telemetry packet.
				if camera_address is None:
					camera_address = camera_address_holder["address"]
				if camera_address is None:
					print("Set a target first with: target <camera-ip>")
					continue

				payload = None
				if command == "height":
					try:
						payload = {
							"type": "camera_settings",
							"height_m": float(value),
						}
					except ValueError:
						print("Usage: height <meters>")
						continue
				elif command == "angle":
					try:
						payload = {
							"type": "camera_settings",
							"angle_deg": float(value),
						}
					except ValueError:
						print("Usage: angle <degrees>")
						continue
				elif command in ("calibration", "start_calibration"):
					# All these values mean the same thing: start calibration.
					if value.lower() not in ("on", "off", "start", "true", "false"):
						print("Usage: calibration <on|off|start>")
						continue
					payload = {
						"type": "start_calibration",
						"start_calibration": value.lower() in ("on", "start", "true"),
					}
				elif command == "streaming":
					if value.lower() not in ("start", "stop"):
						print("Usage: streaming <start|stop>")
						continue
					payload = {
						"type": "streaming",
						"streaming": value.lower() == "start",
					}
				else:
					print("Unknown command")
					continue

				try:
					# Convert the Python dictionary to JSON bytes and send one UDP packet.
					command_socket.sendto(
						json.dumps(payload, separators=(",", ":")).encode("utf-8"),
						camera_address,
					)
					print(f"Sent {payload} to {camera_address[0]}:{camera_address[1]}")
				except OSError as error:
					print(f"Send error: {error}")
	finally:
		# Stop the receiving thread and close the command socket cleanly.
		stop_event.set()
		command_socket.close()


if __name__ == "__main__":
	main()
