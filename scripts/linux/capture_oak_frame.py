#!/usr/bin/env python3
"""Save one live OAK RGB frame for visual inspection inside the ROS container."""

from pathlib import Path
import time
import cv2
import numpy as np
import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image

output = Path('/tmp/oak_frame.png')
rclpy.init()
node = rclpy.create_node('aiaa_oak_frame_capture')
result = {'saved': False}

def on_frame(message: Image) -> None:
    if result['saved']:
        return
    if message.encoding != 'rgb8':
        raise RuntimeError(f'Expected rgb8, got {message.encoding}')
    image = np.frombuffer(message.data, dtype=np.uint8).reshape(message.height, message.step)[:, :message.width * 3].reshape(message.height, message.width, 3)
    if not cv2.imwrite(str(output), cv2.cvtColor(image, cv2.COLOR_RGB2BGR)):
        raise RuntimeError(f'Could not write {output}')
    result['saved'] = True
    print(f'{output} {message.width}x{message.height}', flush=True)

qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
subscriber = node.create_subscription(Image, '/oak/rgb/image_raw', on_frame, qos)
deadline = time.monotonic() + 10
while not result['saved'] and time.monotonic() < deadline:
    rclpy.spin_once(node, timeout_sec=0.1)
node.destroy_subscription(subscriber)
node.destroy_node()
rclpy.shutdown()
if not result['saved']:
    raise RuntimeError('No OAK RGB image arrived in 10 seconds')
