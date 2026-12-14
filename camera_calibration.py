# Modules (Internal)
from config.config import *
from inputs import *


# Functions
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