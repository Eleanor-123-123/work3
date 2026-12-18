#!/usr/bin/env python3

import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped
from tf.transformations import quaternion_from_euler
from turtlesim.msg import Pose


class PoseToTF:
    def __init__(self):
        self.broadcaster = tf2_ros.TransformBroadcaster()
        rospy.Subscriber("/turtle1/pose", Pose, self.pose_callback)

    def pose_callback(self, pose):
        transform = TransformStamped()

        transform.header.stamp = rospy.Time.now()
        transform.header.frame_id = "odom"
        transform.child_frame_id = "base_link"

        transform.transform.translation.x = pose.x
        transform.transform.translation.y = pose.y
        transform.transform.translation.z = 0.0

        quaternion = quaternion_from_euler(
            0.0,
            0.0,
            pose.theta
        )

        transform.transform.rotation.x = quaternion[0]
        transform.transform.rotation.y = quaternion[1]
        transform.transform.rotation.z = quaternion[2]
        transform.transform.rotation.w = quaternion[3]

        self.broadcaster.sendTransform(transform)


def main():
    rospy.init_node("pose_to_tf")
    PoseToTF()
    rospy.loginfo("publishing TF: odom -> base_link")
    rospy.spin()


if __name__ == "__main__":
    main()
