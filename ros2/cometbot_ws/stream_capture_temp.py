import json, time
import cv2, numpy as np, rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
rclpy.init(); node=rclpy.create_node('oak_rgb_capture_probe'); bridge=CvBridge(); result={}
def cb(msg):
    image=bridge.imgmsg_to_cv2(msg, desired_encoding='rgb8')
    result.update({'width':msg.width,'height':msg.height,'encoding':msg.encoding,'stamp':[msg.header.stamp.sec,msg.header.stamp.nanosec],'mean_rgb':[round(float(v),2) for v in image.mean(axis=(0,1))],'dark_pixel_fraction':round(float(np.mean(np.max(image,axis=2)<32)),4)})
    cv2.imwrite('/workspace/rgb_after_sand_material.png',cv2.cvtColor(image,cv2.COLOR_RGB2BGR))
sub=node.create_subscription(Image,'/oak/rgb/image_raw',cb,qos_profile_sensor_data)
end=time.monotonic()+30
while time.monotonic()<end and not result: rclpy.spin_once(node,timeout_sec=.2)
print(json.dumps(result,sort_keys=True)); node.destroy_node(); rclpy.shutdown()
raise SystemExit(0 if result else 1)
