# Modules (Internal)
from config.config import *


# Functions
def estimate_ground_distance(y_bot: float, camera_matrix: np.ndarray, height_m: float = CAMERA_HEIGHT_M, tilt_deg: float = CAMERA_TILT_DEG) -> Optional[float]:
	"""Outputs the distance of the fastener from the camera."""
	
	# Getting values from the camera matrix
	fy = float(camera_matrix[1, 1])
	cy = float(camera_matrix[1, 2])
	tilt_rad = math.radians(tilt_deg)
	
	# Convertions
	pixel_angle_rad = math.atan2(y_bot - cy, fy)
	ground_angle_rad = tilt_rad + pixel_angle_rad

	# Error Check and Return estimated distance
	cant_intersect_ground: bool = not (0.0 < ground_angle_rad < math.pi / 2)
	if cant_intersect_ground: return None
	distance: float = height_m / math.tan(ground_angle_rad)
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