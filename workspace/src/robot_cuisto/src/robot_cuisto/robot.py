import rospy
import actionlib
import kinova_msgs.msg
import std_msgs.msg
import geometry_msgs.msg

class Robot:
    def __init__(self):
        self.client_pose = actionlib.SimpleActionClient(
        '/j2n6s200_driver/pose_action/tool_pose',
        kinova_msgs.msg.ArmPoseAction 
        )
        self.client_pose.wait_for_server()

        self.client_fingers = actionlib.SimpleActionClient(
        '/j2n6s200_driver/fingers_action/finger_positions',
        kinova_msgs.msg.SetFingersPositionAction
        )
        self.client_fingers.wait_for_server()

    def move_to(self, pose):
        goal = kinova_msgs.msg.ArmPoseGoal()
        goal.pose.header = std_msgs.msg.Header(frame_id=('j2n6s200_link_base'))

        goal.pose.pose.position = geometry_msgs.msg.Point(
            x=pose[0][0],
            y=pose[0][1],
            z=pose[0][2]
        )

        goal.pose.pose.orientation = geometry_msgs.msg.Quaternion(
            x=pose[1][0], #-0.6575503945350647,
            y=pose[1][1], #-0.752606987953186,
            z=pose[1][2], #-0.034623369574546814,
            w=pose[1][3] #-0.0034104399383068085
        )

        self.client_pose.send_goal(goal)

        if self.client_pose.wait_for_result(rospy.Duration(30.0)):
            self.client_pose.get_result()
            print('Cartesian pose sent!')
            rospy.sleep(0.5)
            return self.client_pose.get_result()
        else:
            self.client_pose.cancel_all_goals()
            rospy.logwarn('The cartesian action timed-out.')
            rospy.sleep(0.5)
            return None

    def rotate_to(self, orientation):
        goal = kinova_msgs.msg.ArmPoseGoal()
        goal.pose.header = std_msgs.msg.Header(frame_id=('j2n6s200_link_base'))

        position = self.get_pose().position

        goal.pose.pose.position = geometry_msgs.msg.Point(
            x=position.x,
            y=position.y,
            z=position.z
        )

        goal.pose.pose.orientation = geometry_msgs.msg.Quaternion(
            x=orientation[0],
            y=orientation[1], 
            z=orientation[2], 
            w=orientation[3] 
        )

        self.client_pose.send_goal(goal)

        if self.client_pose.wait_for_result(rospy.Duration(30.0)):
            self.client_pose.get_result()
            print('Cartesian pose sent!')
            rospy.sleep(0.5)
            return self.client_pose.get_result()
        else:
            self.client_pose.cancel_all_goals()
            rospy.logwarn('The cartesian action timed-out.')
            rospy.sleep(0.5)
            return None

    def open_gripper(self):
        goal = kinova_msgs.msg.SetFingersPositionGoal()
        goal.fingers.finger1 = 0.0
        goal.fingers.finger2 = 0.0

        goal.fingers.finger3 = 0.0

        self.client_fingers.send_goal(goal)
        if self.client_fingers.wait_for_result(rospy.Duration(5.0)):
            print('Gripper opened successfully!')
            rospy.sleep(0.5)
            return self.client_fingers.get_result()
        else:
            self.client_fingers.cancel_all_goals()
            rospy.logwarn('The gripper action failed with state %s', self.client_fingers.get_state())
            rospy.sleep(0.5)
            return None

    def close_gripper(self):
        goal = kinova_msgs.msg.SetFingersPositionGoal()
        goal.fingers.finger1 = 6800.0
        goal.fingers.finger2 = 6800.0

        goal.fingers.finger3 = 0.0

        self.client_fingers.send_goal(goal)
        if self.client_fingers.wait_for_result(rospy.Duration(5.0)):
            print('Gripper closed successfully!')
            rospy.sleep(0.5)
            return self.client_fingers.get_result()
        else:
            self.client_fingers.cancel_all_goals()
            rospy.logwarn('The gripper action failed with state %s', self.client_fingers.get_state())
            rospy.sleep(0.5)
            return None

    def get_pose(self):
        msg = rospy.wait_for_message("/j2n6s200_driver/out/tool_pose", geometry_msgs.msg.PoseStamped, timeout=5.0)
        return msg.pose

