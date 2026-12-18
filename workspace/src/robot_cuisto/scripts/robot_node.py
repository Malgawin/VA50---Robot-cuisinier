#!/usr/bin/env python3

import rospy

from std_msgs.msg import String

from robot_cuisto.msg import ObjectPose, Action
from robot_cuisto.robot import Robot
from robot_cuisto.actions import ACTIONS

import changement_repere as cr

class RobotNode:
    def __init__(self):
        self.robot = Robot()

        self.pub_status = rospy.Publisher("/status", String, queue_size=1)
        self.sub_action = rospy.Subscriber("/action", Action, self.callback_action)
        self.sub_object_pose = rospy.Subscriber("/object_pose", ObjectPose, self.callback_object_pose)
        self.rate = rospy.Rate(10)  # 10 Hz

        self.objects = {}

        self.T = cr.recuperer_matrice_camera_a_robot()
        self.objects = {"tomato": [[0.2440173625946045, -0.540213942527771, 0.07], [-0.6575503945350647, -0.752606987953186, -0.034623369574546814, -0.0034104399383068085]]}

        self.callback_action(Action(action="CUT", object="tomato"))


    def callback_action(self, msg):
        rospy.loginfo(f"Received action: {msg.action} on object: {msg.object}")
        action = ACTIONS.get(msg.action)
        if action is None:
            rospy.logwarn("Unknown action : %s", msg.action)
            return
        result = action(self.robot, self.objects[msg.object.lower()])
        
        msg = String()
        msg.data = result
        self.pub_status.publish(msg)


    def callback_object_pose(self, msg):
        position = cr.changement_repere_generique([msg.pose.position.x, msg.pose.position.y, msg.pose.position.z], self.T)
        orientation = [-0.6575503945350647, -0.752606987953186, -0.034623369574546814, -0.0034104399383068085]
        self.objects[msg.name] = [position, orientation]
        #rospy.loginfo(f"Received object, new objects list is {self.objects}")

    
        

if __name__ == "__main__":
    rospy.init_node("robot_node")
    RobotNode()
    rospy.spin()