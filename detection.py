# Modules (Internal)
from config.config import *
from inputs import *
from publisher import *

from camera_calibration import calibrate_camera
from ground_plane		import *
from telemetry			import CameraCommandReceiver, TelemetrySender

# Functions
def image_for_model(bgr_frame: np.ndarray, detector: nn.YOLO26) -> image.Image:
	model_format = detector.input_format()
	if model_format == image.Format.FMT_BGR888:
		return image.cv2image(bgr_frame, bgr=True)
	if model_format == image.Format.FMT_RGB888:
		rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
		return image.cv2image(rgb_frame, bgr=False)
	raise ValueError(f"Unsupported YOLO model input format: {model_format}")


def run_detection(camera_device: camera.Camera, screen: display.Display, touch: touchscreen.TouchScreen, detector: nn.YOLO26, camera_matrix: np.ndarray, distortion_coefficients: np.ndarray, client: mqtt.Client) -> None:
	"""Process that runs for object detection and distance estimation"""
	
	# Setup Tracker and start counting time for FPS counter
	object_tracker = tracker.ByteTracker(max_lost_buff_num=100, track_thresh=0.1, high_thresh=0.3, match_thresh=0.8)
	previous_frame_time = time.perf_counter()
	was_pressed = False

	# Setup Telemetry
	telemetry = TelemetrySender(TELEMETRY_HOST, TELEMETRY_PORT)
	telemetry_sequence = 0
	command_receiver = CameraCommandReceiver(COMMAND_PORT)
	camera_height_m = CAMERA_HEIGHT_M
	camera_tilt_deg = CAMERA_TILT_DEG
	is_streaming	= STREAMING

	# Infinite loop
	while not app.need_exit():

		# Touching the screen enters camera calibration mode
		new_press, was_pressed = read_touch_press(touch, was_pressed)
		received_command_calibration_command, command_settings = command_receiver.poll()

		# Storing values
		if command_settings["height_m"] is not None:
			camera_height_m = command_settings["height_m"]
		if command_settings["angle_deg"] is not None:
			camera_tilt_deg = command_settings["angle_deg"]
		if command_settings["is_streaming"] is not None:
			is_streaming = command_settings["is_streaming"]
		
		# Calibrate camera if requested
		if new_press or received_command_calibration_command:
			calibration = calibrate_camera(camera_device, screen, touch, False)
			if calibration is None:
				telemetry.close()
				command_receiver.close()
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
		detection_data = []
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
			distance = estimate_ground_distance(y2, camera_matrix, camera_height_m, camera_tilt_deg)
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
			detection_data.append({
				"id": int(track.id),
				"class_id": int(obj.class_id),
				"class_name": class_name,
				"confidence": round(float(obj.score), 4),
				"bbox": {
					"x1": round(float(x1), 2),
					"y1": round(float(y1), 2),
					"x2": round(float(x2), 2),
					"y2": round(float(y2), 2),
				},
				"center": {
					"x": round(float(center_x), 2),
					"y": round(float(center_y), 2),
				},
				"distance_m": round(float(distance), 4) if distance is not None else None,
				"angle_x_deg": round(float(angle_x), 3),
				"angle_y_deg": round(float(angle_y), 3),
			})

		# Print to terminal
		if detection_logs:
			for log in detection_logs:	print(f"FPS: {fps:.1f} | {log}")
		else:
			print(f"FPS: {fps:.1f} | no detections", end="\r", flush=True)

		# Send Telemetry
		telemetry_sequence += 1
		telemetry.send({
			"sequence": telemetry_sequence,
			"timestamp_unix": time.time(),
			"fps": round(float(fps), 2),
			"detections": detection_data,
		})

		# Display Image to screen
		screen.show(image.cv2image(display_frame, bgr=True))

		# Publish through MQTT
		publish_frame_through_mqtt(client, display_frame, is_streaming)


	telemetry.close()
	command_receiver.close()