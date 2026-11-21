# Modules (Internal)
from config import *


# Functions
def read_touch_press(touch: touchscreen.TouchScreen, was_pressed: bool) -> tuple[bool, bool]:
	
	# Error handling if the touchscreen does not exist
	if not touch.available(): return False, was_pressed

	# Return press status
	_, _, pressed = touch.read()
	pressed = bool(pressed)
	was_just_pressed = pressed and (not was_pressed)
	return was_just_pressed, pressed

# TODO: A function which, after connecting to a computer, reads messages and returns a bool if computer asks for calibration

def wait_for_calibration_start(camera_device: camera.Camera, screen: display.Display, touch: touchscreen.TouchScreen) -> Optional[bool]:
	"""Process that runs on startup, waits indefinitely for the user to start calibration"""
	
	was_pressed = False
	while not app.need_exit():
		
		# Get camera frame
		frame = camera_device.read()
		if frame is None: raise RuntimeError("Could not read a frame from the MaixCam2 camera.")
		frame_bgr = image.image2cv(frame)
		display_frame = frame_bgr.copy()

		# Tell user to start calibration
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
		if new_press: return was_pressed

	return None