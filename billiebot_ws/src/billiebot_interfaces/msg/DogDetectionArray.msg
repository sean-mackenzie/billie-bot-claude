# IF-ROS-31 /perception/rgbd/detections: all dog detections of one processed frame, including
# frames with none (SW §11.4, §18.4). Producer: oakd_detector.
# header.stamp = image acquisition time; header.frame_id = colour optical frame.
std_msgs/Header header

uint64 frame_sequence                 # [seq]
string model_identity                 # reference to the model identity (name and SHA-256)
float64 effective_horizontal_fov      # [rad] field of view of the network input image
float64 effective_vertical_fov        # [rad]
DogDetection[] detections
