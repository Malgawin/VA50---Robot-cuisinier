#!/usr/bin/env python3
import rospy

from robot_cuisto.msg import ObjectPose

import cv2
import numpy as np
import pyrealsense2 as rs
from ultralytics import YOLOE

def init_camera():
    model = YOLOE("modele_fruit.pt")
    objets_cibles = ["apple", "pan", "lemon", "tomato", "potato", "strawberry", "orange", "peach", "banana", "eggplant", "pear", "bowl", "knife", "spoon"]
    #model.set_classes(objets_cibles)

    pipeline = rs.pipeline()
    config = rs.config()

    config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
    config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)

    pipeline.start(config)
    align = rs.align(rs.stream.color)

    rospy.logwarn("Camera initialized and YOLO model loaded.")
    return pipeline, align, model

def start_camera(pipeline, align, model):
    pub = rospy.Publisher("/object_pose", ObjectPose, queue_size=1)
    rate = rospy.Rate(10)  # 10 Hz
    try:
        while not rospy.is_shutdown():
            frames = pipeline.wait_for_frames()
            aligned_frames = align.process(frames)
            color_frame = aligned_frames.get_color_frame()
            aligned_depth_frame = aligned_frames.get_depth_frame()

            if not color_frame or not aligned_depth_frame:
                continue

            color_intrinsics = (
                color_frame.profile.as_video_stream_profile().get_intrinsics()
            )
            color_image = np.asanyarray(color_frame.get_data())

            # Focus classes choisies
            results = model.track(source=color_image, persist=True, verbose=False)
            r = results[0]

            for box in r.boxes:
                track_id = int(box.id[0]) if box.id is not None else -1
                coords = box.xyxy[0].tolist()
                xmin, ymin, xmax, ymax = [round(c, 2) for c in coords]

                largeur = round(xmax - xmin, 2)
                hauteur = round(ymax - ymin, 2)

                cls_id = int(box.cls[0])
                nom_classe = model.names[cls_id]
                confiance = float(box.conf[0])

                cx = int(
                    np.clip((xmin + xmax) / 2, 0, aligned_depth_frame.get_width() - 1)
                )
                cy = int(
                    np.clip((ymin + ymax) / 2, 0, aligned_depth_frame.get_height() - 1)
                )
                depth_m = aligned_depth_frame.get_distance(cx, cy)

                if depth_m > 0:
                    x_m, y_m, z_m = rs.rs2_deproject_pixel_to_point(
                        color_intrinsics, [cx, cy], depth_m
                    )
                else:
                    x_m = y_m = z_m = 0.0


                publish_object_pose(pub, rate, nom_classe, x_m, y_m, z_m)

            rate.sleep()

    finally:
        pipeline.stop()

def publish_object_pose(pub, rate, nom_classe, x, y, z):
    msg = ObjectPose()
    msg.header.stamp = rospy.Time.now()
    msg.header.frame_id = "camera_link"

    msg.name = nom_classe

    msg.pose.position.x = x
    msg.pose.position.y = y
    msg.pose.position.z = z

    pub.publish(msg)
    rospy.logwarn(f"Published object pose: {nom_classe} at ({x:.2f}, {y:.2f}, {z:.2f})")
    rate.sleep()

def main():
    rospy.init_node("camera")
    pipeline, align, model = init_camera()
    start_camera(pipeline, align, model)

if __name__ == "__main__":
    try:
        main()
    except rospy.ROSInterruptException:
        pass