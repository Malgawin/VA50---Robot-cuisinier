import rospy

def execute(robot, pose):
    result = robot.open_gripper()
    if result is None:
        rospy.logwarn("Failed to open gripper")
        return "Failed"
    
    result = robot.move_to(pose)  
    if result is None:
        rospy.logwarn("Failed to move to pose")
        return "Failed"
    
    result = robot.close_gripper()
    if result is None:
        rospy.logwarn("Failed to close gripper")
        return "Failed"
    
    return "Success"