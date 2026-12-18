import rospy

def execute(robot, pose):
    pose_pre_cut = [[pose[0][0], pose[0][1], pose[0][2] + 0.15], pose[1]] 
    result = robot.move_to(pose_pre_cut)  
    if result is None:
        rospy.logwarn("Failed to move to pose")
        return "Failed"
    
    result = robot.move_to(pose)  
    if result is None:
        rospy.logwarn("Failed to move to pose")
        return "Failed"

    result = robot.move_to(pose_pre_cut)  
    if result is None:
        rospy.logwarn("Failed to move to pose")
        return "Failed"
    
    return "Success"