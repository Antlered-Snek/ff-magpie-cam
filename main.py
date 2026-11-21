# Modules
	# General
import math
import time
from pathlib import Path
from typing	 import Optional

	# Vision
import cv2
import cv2.aruco as aruco
import numpy	 as np
from maix import app, camera, display, image, nn, touchscreen, tracker


# Configs
CALIBRATION_FILE = Path(__file__).with_name("camera_calibration.npz")
MODEL_PATH		 = Path(__file__).with_name("yolo26n-fasteners04.mud")

	# Camera
CAMERA_WIDTH  = 640
CAMERA_HEIGHT = 480
CAMERA_FPS	  = 30

	# ChArUco
CHARUCO_WIDTH	= 7
CHARUCO_HEIGHT	= 5
SQUARE_LENGTH	= 0.03
MARKER_LENGTH	= 0.8 * SQUARE_LENGTH
MIN_CALIBRATION_VIEWS = 10
MAX_CALIBRATION_VIEWS = 50

	# Distance Estimation
CAMERA_TILT_DEG = 0.0
CAMERA_HEIGHT_M = 0.26
CONFIDENCE_THRESHOLD = 0.1
IOU_THRESHOLD		 = 0.45
ANNOTATION_COLOR	 = (255, 0, 0)
DISPLAY_TEXT_COLOR	 = (0, 180, 0)
FONT_SCALE = 0.7


# Functions
def estimate_ground_distance(y_bot: float, camera_matrix: np.ndarray) -> Optional[float]:
	"""Outputs the distance of the fastener from the camera."""
	
	# Getting values from the camera matrix
	fy = float(camera_matrix[1, 1])
	cy = float(camera_matrix[1, 2])
	tilt_rad = math.radians(CAMERA_TILT_DEG)
	
	# Convertions
	pixel_angle_rad = math.atan2(y_bot - cy, fy)
	ground_angle_rad = tilt_rad + pixel_angle_rad

	# Error Check and Return estimated distance
	cant_intersect_ground: bool = not (0.0 < ground_angle_rad < math.pi / 2)
	if cant_intersect_ground: return None
	distance: float = CAMERA_HEIGHT_M / math.tan(ground_angle_rad)
	return distance


def get_axis_angles(center_x: float, center_y: float, camera_matrix: np.ndarray) -> tuple[float, float]:
	"""Outputs the relative angles of the fasteners from the center of the camera"""
	
	# Read camera matrix to get constants
	fx = float(camera_matrix[0, 0])
	fy = float(camera_matrix[1, 1])
	cx = float(camera_matrix[0, 2])
	cy = float(camera_matrix[1, 2])

	# Compare the box center with the image center, then convert pixel offsets to angles.
	angle_x = math.degrees(math.atan2(center_x - cx, fx))
	angle_y = math.degrees(math.atan2(center_y - cy, fy))
	return angle_x, angle_y


def read_touch_press(touch: touchscreen.TouchScreen, was_pressed: bool) -> tuple[bool, bool]:
	
	# Error handling if the touchscreen does not exist
	if not touch.available(): return False, was_pressed

	# Return press status
	_, _, pressed = touch.read()
	pressed = bool(pressed)
	was_just_pressed = pressed and (not was_pressed)
	return was_just_pressed, pressed


def image_for_model(bgr_frame: np.ndarray, detector: nn.YOLO26) -> image.Image:
	model_format = detector.input_format()
	if model_format == image.Format.FMT_BGR888:
		return image.cv2image(bgr_frame, bgr=True)
	if model_format == image.Format.FMT_RGB888:
		rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
		return image.cv2image(rgb_frame, bgr=False)
	raise ValueError(f"Unsupported YOLO model input format: {model_format}")


def load_camera_calibration() -> tuple[np.ndarray, np.ndarray]:
	if not CALIBRATION_FILE.is_file():
		raise FileNotFoundError(f"Camera calibration file not found: {CALIBRATION_FILE}.")

	with np.load(CALIBRATION_FILE) as calibration:
		camera_matrix = calibration["camera_matrix"]
		if "distortion_coefficients" in calibration.files:
			distortion_coefficients = calibration["distortion_coefficients"]
		elif "distortion_matrix" in calibration.files:
			distortion_coefficients = calibration["distortion_matrix"]
		else:
			raise ValueError("No distortion coefficients found in calibration file.")

	if camera_matrix.shape != (3, 3):
		raise ValueError(f"Invalid camera matrix shape: {camera_matrix.shape}")
	if distortion_coefficients.size == 0:
		raise ValueError("No distortion coefficients found in calibration file.")
	return camera_matrix, distortion_coefficients


def wait_for_calibration_start(camera_device: camera.Camera, screen: display.Display, touch: touchscreen.TouchScreen) -> Optional[bool]:
	was_pressed = False
	while not app.need_exit():
		frame = camera_device.read()
		if frame is None:
			raise RuntimeError("Could not read a frame from the MaixCam2 camera.")

		frame_bgr = image.image2cv(frame)
		display_frame = frame_bgr.copy()
		cv2.putText(
			display_frame,
			"Touch screen to start calibration",
			(10, 30),
			cv2.FONT_HERSHEY_SIMPLEX,
			FONT_SCALE,
			DISPLAY_TEXT_COLOR,
			2,
		)
		screen.show(image.cv2image(display_frame, bgr=True))

		new_press, was_pressed = read_touch_press(touch, was_pressed)
		if new_press:
			return was_pressed
	return None


def calibrate_camera(camera_device: camera.Camera, screen: display.Display, touch: touchscreen.TouchScreen, was_pressed: bool) -> Optional[tuple[np.ndarray, np.ndarray]]:
	"""Process that run for calibrating camera intrinsics"""
	
	# Getting ChArUco dictionary, board, and detector objects 
	dictionary = aruco.getPredefinedDictionary(aruco.DICT_5X5_100)
	board = aruco.CharucoBoard( (CHARUCO_WIDTH, CHARUCO_HEIGHT), SQUARE_LENGTH, MARKER_LENGTH, dictionary )
	detector = aruco.CharucoDetector(board)

	# Object lists
	all_object_points = []
	all_image_points = []
	image_size = None
	finish_hold_started = None

	# Keep getting frames while frames are less than
	while (len(all_image_points) < MAX_CALIBRATION_VIEWS) and (not app.need_exit()):

		# Read frame
		frame = camera_device.read()
		if frame is None: raise RuntimeError("Could not read a frame from the MaixCam2 camera.")
		
		# Convert to grayscale
		frame_bgr = image.image2cv(frame)
		gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
		current_image_size = (gray.shape[1], gray.shape[0])
		if image_size is not None and current_image_size != image_size: raise RuntimeError("Camera frame dimensions changed during calibration.")
		image_size = current_image_size

		# Detecting ChArUco board
		charuco_corners, charuco_ids, marker_corners, marker_ids = detector.detectBoard(gray)
		display_frame = frame_bgr.copy()
		if marker_ids is not None: aruco.drawDetectedMarkers(display_frame, marker_corners, marker_ids)
		if charuco_corners is not None and charuco_ids is not None:
			for corner, corner_id in zip(charuco_corners, charuco_ids):
				x, y = (int(round(value)) for value in corner.reshape(-1))
				cv2.circle(display_frame, (x, y), 5, ANNOTATION_COLOR, -1)
				cv2.putText(
					display_frame,
					str(int(corner_id.item())),
					(x + 5, y - 5),
					cv2.FONT_HERSHEY_SIMPLEX,
					0.4,
					ANNOTATION_COLOR,
					1,
				)

		# Displaying information
		cv2.putText(
			display_frame,
			f"Views: {len(all_image_points)}/{MAX_CALIBRATION_VIEWS}",
			(10, 30),
			cv2.FONT_HERSHEY_SIMPLEX,
			FONT_SCALE,
			DISPLAY_TEXT_COLOR,
			2,
		)
		cv2.putText(
			display_frame,
			"Touch: capture | Hold 1.5s after 10 views: finish",
			(10, 60),
			cv2.FONT_HERSHEY_SIMPLEX,
			0.55,
			DISPLAY_TEXT_COLOR,
			2,
		)

		# Display frame
		screen.show(image.cv2image(display_frame, bgr=True))

		# Getting Input
		new_press, was_pressed = read_touch_press(touch, was_pressed)
		if new_press:
			if charuco_ids is None or len(charuco_ids) < 4:
				print("Not enough ChArUco corners detected; view was not captured.")
				continue

			# Storing captured points
			object_points, image_points = board.matchImagePoints(charuco_corners, charuco_ids)
			if len(image_points) < 4:
				print("Not enough matched corners; view was not captured.")
				continue
			all_object_points.append(object_points)
			all_image_points.append(image_points)
			print(f"Captured view {len(all_image_points)}/{MAX_CALIBRATION_VIEWS}.")

			if len(all_image_points) >= MIN_CALIBRATION_VIEWS:
				finish_hold_started = time.perf_counter()

		if was_pressed and finish_hold_started is not None:
			held_seconds = time.perf_counter() - finish_hold_started
			if held_seconds >= 1.5:
				print("Minimum calibration views reached; starting calibration.")
				break
		elif not was_pressed: finish_hold_started = None

	# After getting all calibration points
	if app.need_exit(): return None
	if len(all_image_points) < MIN_CALIBRATION_VIEWS:
		raise RuntimeError(f"Captured {len(all_image_points)} usable views; at least {MIN_CALIBRATION_VIEWS} are required.")

	# Getting camera intrinsics
	rms_error, camera_matrix, distortion_coefficients, _, _ = cv2.calibrateCamera(all_object_points, all_image_points, image_size, None, None, flags=cv2.CALIB_RATIONAL_MODEL,)
	np.savez_compressed(CALIBRATION_FILE, camera_matrix=camera_matrix, distortion_coefficients=distortion_coefficients)
	print(f"Calibration RMS error: {rms_error:.4f}px")
	print(f"Calibration matrices saved to {CALIBRATION_FILE}")
	return camera_matrix, distortion_coefficients


def run_detection(camera_device: camera.Camera, screen: display.Display, touch: touchscreen.TouchScreen, detector: nn.YOLO26, camera_matrix: np.ndarray, distortion_coefficients: np.ndarray) -> None:
	"""Process that runs for object detection and distance estimation"""
	
	# Setup Tracker and start counting time for FPS counter
	object_tracker = tracker.ByteTracker(max_lost_buff_num=100, track_thresh=0.1, high_thresh=0.3, match_thresh=0.8)
	previous_frame_time = time.perf_counter()
	was_pressed = False

	# Infinite loop
	while not app.need_exit():

		# Touching the screen enters camera calibration mode.
		new_press, was_pressed = read_touch_press(touch, was_pressed)
		if new_press:
			calibration = calibrate_camera(camera_device, screen, touch, False)
			if calibration is None:
				return
			camera_matrix, distortion_coefficients = calibration
			was_pressed = False
			object_tracker = tracker.ByteTracker(max_lost_buff_num=100, track_thresh=0.1, high_thresh=0.3, match_thresh=0.8)
		
		# Capturing Frame
		frame = camera_device.read()
		if frame is None:	raise RuntimeError("Could not read a frame from the MaixCam2 camera.")

		# Undistort
		frame_bgr = image.image2cv(frame)
		undistorted_frame = cv2.undistort(frame_bgr, camera_matrix, distortion_coefficients)
		
		# Get Tracked Detections
		detections = detector.detect(
			image_for_model(undistorted_frame, detector),
			conf_th=CONFIDENCE_THRESHOLD,
			iou_th=IOU_THRESHOLD,
		)
		tracked_objects = object_tracker.update([
			tracker.Object(obj.x, obj.y, obj.w, obj.h, obj.class_id, obj.score)
			for obj in detections
		])

		# Calculate and Display FPS counter
		current_time = time.perf_counter()
		fps = 1.0 / max(current_time - previous_frame_time, 1e-9)
		previous_frame_time = current_time
		display_frame = undistorted_frame.copy()
		cv2.putText(
			display_frame,
			f"FPS: {fps:.1f}",
			(10, 30),
			cv2.FONT_HERSHEY_SIMPLEX,
			FONT_SCALE,
			ANNOTATION_COLOR,
			2,
		)
		cv2.putText(
			display_frame,
			"Touch: recalibrate camera",
			(10, 60),
			cv2.FONT_HERSHEY_SIMPLEX,
			0.55,
			ANNOTATION_COLOR,
			2,
		)

		# For every tracked object
		detection_logs = []
		for track in tracked_objects:

			# Skip if object is lost
			tracked_object_was_lost = track.lost or (not track.history)
			if tracked_object_was_lost: continue
			obj = track.history[-1]

			# Getting bounding box
			x1, y1 = obj.x, obj.y
			x2, y2 = x1 + obj.w, y1 + obj.h
			center_x = (x1 + x2) / 2.0
			center_y = (y1 + y2) / 2.0

			# Getting relative angle and distance
			distance = estimate_ground_distance(y2, camera_matrix)
			angle_x, angle_y = get_axis_angles(center_x, center_y, camera_matrix)
			
			# Getting display text
			distance_text = f"{distance:.2f} m" if distance is not None else "??? m"
			class_name = (
				detector.labels[obj.class_id]
				if ( 0 <= obj.class_id < len(detector.labels) )
				else str(obj.class_id)
			)
			label = f"{track.id}: {obj.score * 100.0:.1f}% | {distance_text}"

			# Display and save detection logs
			cv2.rectangle(display_frame, (x1, y1), (x2, y2), ANNOTATION_COLOR, 2)
			cv2.putText(
				display_frame,
				label,
				(x1, max(20, y1 - 8)),
				cv2.FONT_HERSHEY_SIMPLEX,
				FONT_SCALE,
				ANNOTATION_COLOR,
				2,
			)
			detection_logs.append(
				f"ID {track.id} conf={obj.score:.2f} "
				f"bbox=({x1},{y1},{x2},{y2}) distance={distance_text} "
				f"angles=(x:{angle_x:.1f} deg, y:{angle_y:.1f} deg)"
			)

		# Print to terminal
		if detection_logs:
			for log in detection_logs:	print(f"FPS: {fps:.1f} | {log}")
		else:
			print(f"FPS: {fps:.1f} | no detections", end="\r", flush=True)

		# Send
		# TODO: Add Distance 

		# Display Image to screen
		screen.show(image.cv2image(display_frame, bgr=True))


def main() -> None:

	# Check if model exists
	if not MODEL_PATH.is_file():	raise FileNotFoundError(f"MaixPy YOLO model not found: {MODEL_PATH}. Provide a compatible .mud model at this path.")

	# Getting the model
	detector		= nn.YOLO26(str(MODEL_PATH))
	camera_device	= camera.Camera(width=CAMERA_WIDTH, height=CAMERA_HEIGHT, format=image.Format.FMT_RGB888, fps=CAMERA_FPS,)
	screen			= display.Display()
	touch			= touchscreen.TouchScreen()

	try:
		# Load Calibration File
		if CALIBRATION_FILE.is_file():
			camera_matrix, distortion_coefficients = load_camera_calibration()
			print(f"Loaded camera calibration from {CALIBRATION_FILE}")
		else:
			was_pressed = wait_for_calibration_start(camera_device, screen, touch)
			if was_pressed is None: return
			calibration = calibrate_camera(camera_device, screen, touch, was_pressed)
			if calibration is None: return
			camera_matrix, distortion_coefficients = calibration

		# While loop running normal detection
		run_detection(camera_device, screen, touch, detector, camera_matrix, distortion_coefficients)
	finally:
		camera_device.close()
		screen.close()
		touch.close()


if __name__ == "__main__":
	main()