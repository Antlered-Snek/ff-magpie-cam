import json
import socket
import threading

class TelemetrySender:
	"""Send JSON telemetry to the computer's reachable IP and listener port."""

	def __init__(self, host: str, port: int) -> None:
		# The host is the receiving computer, not this camera's own IP.
		self.destination = (host, port)
		self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		self._last_error = None
		self._sent_once = False
		print(f"Telemetry destination: {host}:{port}")

	def send(self, payload: dict) -> bool:
		try:
			message = json.dumps(payload, separators=(",", ":")).encode("utf-8")
			self.socket.sendto(message, self.destination)
			if not self._sent_once:
				print(f"Telemetry UDP packet sent to {self.destination[0]}:{self.destination[1]}")
				self._sent_once = True
			return True
		except (OSError, TypeError, ValueError) as error:
			error_text = str(error)
			if error_text != self._last_error:
				print(f"Telemetry send failed: {error_text}")
				self._last_error = error_text
			return False

	def close(self) -> None:
		self.socket.close()


class CameraCommandReceiver:
	"""Receive JSON settings, calibration, and streaming commands from the computer."""

	def __init__(self, port: int) -> None:
		self.port = port
		self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
		self.socket.bind(("0.0.0.0", port))
		self.socket.settimeout(0.05)
		self.lock = threading.Lock()
		self.stop_event = threading.Event()
		self.height_m:	float | None = None
		self.angle_deg:	float | None = None
		self.is_streaming:		bool = False
		self.start_calibration: bool = False
		self.thread = threading.Thread(target=self._receive_loop, daemon=True)
		self.thread.start()
		print(f"Camera command listener started on UDP 0.0.0.0:{port}")

	def _receive_loop(self) -> None:
		while not self.stop_event.is_set():
			try:
				data, _ = self.socket.recvfrom(65535)
				payload = json.loads(data.decode("utf-8"))
			except socket.timeout:
				continue
			except (OSError, UnicodeDecodeError, json.JSONDecodeError):
				continue

			if not isinstance(payload, dict):
				continue

			with self.lock:
				if payload.get("type") == "camera_settings":
					height_m = payload.get("height_m")
					if isinstance(height_m, (int, float)) and not isinstance(height_m, bool):
						if height_m > 0:
							self.height_m = float(height_m)
					angle_deg = payload.get("angle_deg")
					if isinstance(angle_deg, (int, float)) and not isinstance(angle_deg, bool):
						self.angle_deg = float(angle_deg)
				elif payload.get("type") == "start_calibration":
					if payload.get("start_calibration") is True:
						self.start_calibration = True
				elif payload.get("type") == "streaming":
					streaming = payload.get("streaming")
					if isinstance(streaming, bool):
						self.is_streaming = streaming

	def poll(self) -> tuple[bool, dict]:
		with self.lock:
			settings = {
				"height_m": self.height_m,
				"angle_deg": self.angle_deg,
				"is_streaming": self.is_streaming,
			}
			start_calibration = self.start_calibration
			self.start_calibration = False
		return start_calibration, settings

	def close(self) -> None:
		self.stop_event.set()
		self.socket.close()
