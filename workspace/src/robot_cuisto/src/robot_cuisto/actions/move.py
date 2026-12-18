import rospy


def execute(robot, pose):
    result = robot.move_to(pose)
    if result is None:
        rospy.logwarn("Failed to move to pose")
        return "Failed" 
       
    return "Success"