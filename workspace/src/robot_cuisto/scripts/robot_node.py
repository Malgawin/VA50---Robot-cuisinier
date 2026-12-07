#!/usr/bin/env python3

import rospy

from std_msgs.msg import String
import std_msgs.msg

from robot_cuisto.msg import ObjectPose, Action
from robot_cuisto.robot import Robot
from robot_cuisto.actions import ACTIONS

class RobotNode:
    def __init__(self):
        self.robot = Robot()

        self.pub_status = rospy.Publisher("/status", String, queue_size=1)
        self.sub_action = rospy.Subscriber("/action", Action, self.callback_action)
        self.sub_object_pose = rospy.Subscriber("/object_pose", ObjectPose, self.callback_object_pose)
        self.rate = rospy.Rate(10)  # 10 Hz

        self.objects = {}
        #self.objects = {"tomato": [0.2440173625946045, -0.540213942527771,0.11496]}

        #self.callback_action(Action(action="grab", object="tomato"))


    def callback_action(self, msg):
        action = ACTIONS.get(msg.action)
        if action is None:
            rospy.logwarn("Unknown action : %s", msg.action)
            return
        result = action(self.robot, self.objects[msg.object])
        
        msg = String()
        msg.data = result
        self.pub_status.publish(msg)


    def callback_object_pose(self, msg):
        self.objects[msg.name] = (msg.pose.position.x, msg.pose.position.y, msg.pose.position.z)
        rospy.loginfo(f"Received object, new objects list is {self.objects}")

    
        

if __name__ == "__main__":
    rospy.init_node("robot_node")
    RobotNode()
    rospy.spin()