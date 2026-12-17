#!/usr/bin/env python3

from __future__ import annotations
import json
from enum import Enum
from pydantic import BaseModel, Field, create_model
import ollama
from typing import List
import ast
import rospy
from robot_cuisto.msg import Action
from std_msgs.msg import String


# 1. Allowed actions
class RobotAction(str, Enum):
    GRAB = "GRAB"
    PLACE = "PLACE"
    PLACE_IN = "PLACE_IN"
    POUR_INTO = "POUR_INTO"
    MIX = "MIX"


# 2. Static list of objects known by the robot (or detected by camera)
ALLOWED_OBJECTS = [
    "APPLE",
    "BANANA",
    "BOWL",
    "EGGPLANT",
    "FLOUR",
    "KNIFE",
    "LEMON",
    "MILK",
    "ORANGE",
    "PAN",
    "PEACH",
    "PEAR",
    "POTATO",
    "SPOON",
    "STRAWBERRY",
    "SUGAR",
    "TOMATO",
    "WHISK",
    "WORKSPACE" # The table, has to be hardcoded
]


def build_plan_schema(object_list: List[str]):
    """Dynamically generates a Pydantic schema locked to the available objects."""
    # Create a dynamic Enum with only the objects from the list
    TargetEnum = Enum("TargetEnum", {obj: obj for obj in object_list}, type=str)

    DynamicStep = create_model(
        "RobotStep",
        action=(RobotAction, ...),
        target=(TargetEnum, Field(description="Only an object present in the allowed list"))
    )

    return create_model(
        "RecipePlan",
        steps=(List[DynamicStep], ...)
    )


def generate_robot_plan(
    recipe_text: str,
    available_objects: list[str],
    model: str = "qwen2.5:7b"
) -> str:
    # Build the JSON schema locked to the current scene
    PlanSchema = build_plan_schema(available_objects)
    objects_str = ", ".join(available_objects)

    system_prompt = f"""
        You are a planner for a single-arm cooking robot.
        Allowed actions: GRAB, PLACE, PLACE_IN, POUR_INTO, MIX.
        Available objects on the table: [{objects_str}].

        Strict rules:
1. Use ONLY objects from the available list. If an object in the recipe is not in the list, replace it with the closest available equivalent (e.g., SALAD_BOWL -> BOWL) or skip the step.
2. For POUR_INTO: GRAB the ingredient -> POUR_INTO the container -> PLACE on WORKSPACE.
3. For MIX: GRAB the utensil -> MIX the container -> PLACE on WORKSPACE.
4. Gripper must be empty before every GRAB.
5. For ingredients that are poured rather than placed, use the POUR_INTO action.
    """

    # Note: the example must also only use valid objects from the schema!
    example_recipe = "Put a strawberry in the bowl, pour milk into it, and mix with a whisk."
    example_output = {
        "steps": [
            {"action": "GRAB", "target": "STRAWBERRY"},
            {"action": "PLACE_IN", "target": "BOWL"},
            {"action": "GRAB", "target": "MILK"},
            {"action": "POUR_INTO", "target": "BOWL"},
            {"action": "PLACE", "target": "WORKSPACE"},
            {"action": "GRAB", "target": "WHISK"},
            {"action": "MIX", "target": "BOWL"},
            {"action": "PLACE", "target": "WORKSPACE"}
        ]
    }

    response = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Recipe: {example_recipe}"},
            {"role": "assistant", "content": json.dumps(example_output)},
            {"role": "user", "content": f"Recipe: {recipe_text}"}
        ],
        format=PlanSchema.model_json_schema(),
        options={"temperature": 0.0}
    )

    valid_plan = PlanSchema.model_validate_json(response["message"]["content"])
    return valid_plan.model_dump_json(indent=2)


class RecipeNode:
    def __init__(self):
        self.pub_action = rospy.Publisher("/action", Action, queue_size=1)
        self.sub_status = rospy.Subscriber("/status", String, self.callback_status)
        self.rate = rospy.Rate(10)  # 10 Hz
        self.wait_for_status = False

    def manage_plan(self, plan: dict):
        steps = plan['steps']
        for step in steps:
            if rospy.is_shutdown():
                break
            action_msg = Action()
            action_msg.header.stamp = rospy.Time.now()
            action_msg.header.frame_id = "robot_frame"
            action_msg.action = step['action']
            action_msg.object = step['target']
            rospy.sleep(1)
            self.pub_action.publish(action_msg)

            rospy.loginfo(f"Published action: {step['action']} on object: {step['target']}")

            self.wait_for_status = True

            while self.wait_for_status and not rospy.is_shutdown():
                self.rate.sleep()

    def callback_status(self, msg):
        rospy.loginfo(f"Received status: {msg.data}")
        if msg.data == "Success":
            self.wait_for_status = False


if __name__ == "__main__":
    rospy.init_node("recipe_node")
    """test_recipe = (
        "Grab an apple and place it on the workspace."
    )"""
    recipe_node = RecipeNode()
    # plan = ast.literal_eval(generate_robot_plan(test_recipe, ALLOWED_OBJECTS))
    plan = {
        "steps": [
            {"action": "GRAB", "target": "STRAWBERRY"},
        ]
    }
    recipe_node.manage_plan(plan)
    rospy.spin()