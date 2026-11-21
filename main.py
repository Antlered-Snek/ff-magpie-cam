# Modules (Internal)
from config 			import *
from detection			import *
from ground_plane 		import *
from camera_calibration import *


# Processes
def get_camera_intrinsics_on_startup(camera_device: camera.Camera, screen: display.Display, touch: touchscreen.TouchScreen) -> tuple[np.ndarray, np.ndarray]:
	if CALIBRATION_FILE.is_file():
		# Load calibration file if it exists
		print(f"Loaded camera calibration from {CALIBRATION_FILE}")
		return load_camera_calibration()
			
	else:
		# If it doesn't exist, start calibration
		was_pressed = wait_for_calibration_start(camera_device, screen, touch)
		if was_pressed is None: return
				
		calibration = calibrate_camera(camera_device, screen, touch, was_pressed)
		if calibration is None: return
	
		# Load calibration after calibration
		camera_matrix, distortion_coefficients = calibration

def main() -> None:

	# Check if model exists
	if not MODEL_PATH.is_file():	raise FileNotFoundError(f"MaixPy YOLO model not found: {MODEL_PATH}. Provide a compatible .mud model at this path.")

	# Getting the model
	detector		= nn.YOLO26(str(MODEL_PATH))
	camera_device	= camera.Camera(width=CAMERA_WIDTH, height=CAMERA_HEIGHT, format=image.Format.FMT_RGB888, fps=CAMERA_FPS,)
	screen			= display.Display()
	touch			= touchscreen.TouchScreen()

	try:
		camera_matrix, distortion_coefficients = get_camera_intrinsics_on_startup(camera_device, screen, touch)
		run_detection(camera_device, screen, touch, detector, camera_matrix, distortion_coefficients)
	finally:
		camera_device.close()
		screen.close()
		touch.close()


if __name__ == "__main__":
	main()