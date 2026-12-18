import rospy

def execute(robot, pose):
    rospy.loginfo(f"Executing grab action with pose: {pose}")
    pose_pre_grab = [[pose[0][0], pose[0][1], pose[0][2] + 0.15], pose[1]]
    result = robot.move_to(pose_pre_grab)  
    if result is None:
        rospy.logwarn("Failed to move to pose")
        return "Failed" 
    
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

    result = robot.move_to(pose_pre_grab)  
    if result is None:
        rospy.logwarn("Failed to move to pose")
        return "Failed" 
       
    return "Success"