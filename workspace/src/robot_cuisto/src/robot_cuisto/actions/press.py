import rospy

def execute(robot, pose): # Aller plus vite
    for k in range(2):
        orientation = [0.06721515479558732, -0.9971317437514942, -0.026893961817329195, 0.022070871905700923]
        result = robot.rotate_to(orientation)  
        if result is None:
            rospy.logwarn("Failed to rotate to orientation")
            return "Failed"

        orientation = [-0.9971317437514942, -0.06721515479558748, -0.022070871905700926, -0.02689396181732919]
        result = robot.rotate_to(orientation)  
        if result is None:
            rospy.logwarn("Failed to rotate to orientation")
            return "Failed"   
    
    return "Success"