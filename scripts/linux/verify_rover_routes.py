import json
import time
import rclpy
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from sensor_msgs.msg import Image, LaserScan, CameraInfo
from rosgraph_msgs.msg import Clock
from nav_msgs.msg import Odometry
from tf2_msgs.msg import TFMessage
rclpy.init()
node=rclpy.create_node('aiaa_conveyor_dds_probe')
classes={'/oak/rgb/image_raw':Image,'/oak/depth':Image,'/oak/rgb/camera_info':CameraInfo,'/oak/depth/camera_info':CameraInfo,'/scan':LaserScan,'/clock':Clock,'/odom':Odometry,'/tf':TFMessage}
counts={key:0 for key in classes}; samples={};subs=[]
qos=QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT, durability=DurabilityPolicy.VOLATILE)
for topic,cls in classes.items():
    def cb(msg,topic=topic):
        counts[topic]+=1
        if topic not in samples:
            sample={'type':type(msg).__name__}
            if hasattr(msg,'header'): sample['frame_id']=msg.header.frame_id
            if hasattr(msg,'width'): sample['width']=int(msg.width);sample['height']=int(msg.height)
            if hasattr(msg,'ranges'): sample['ranges']=len(msg.ranges)
            if topic=='/tf': sample['edges']=[f'{t.header.frame_id}->{t.child_frame_id}' for t in msg.transforms]
            samples[topic]=sample
    subs.append(node.create_subscription(cls,topic,cb,qos))
start=time.monotonic()
while time.monotonic()-start<15:
    rclpy.spin_once(node,timeout_sec=0.1)
print(json.dumps({'duration_wall_s':time.monotonic()-start,'counts':counts,'samples':samples},indent=2),flush=True)
node.destroy_node();rclpy.shutdown()
