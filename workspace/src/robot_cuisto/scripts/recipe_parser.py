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


# 1. Actions autorisées
class ActionRobot(str, Enum):
    PRENDRE = "PRENDRE"
    POSER = "POSER"
    POSER_DANS = "POSER_DANS"
    VERSER_DANS = "VERSER_DANS"
    MELANGER = "MELANGER"

# 2. Dictionnaire statique des objets connus du robot (ou détectés par caméra)
OBJETS_AUTORISES = [
    "FRAISE",
    "SUCRE",
    "BANANE",
    "FARINE",
    "LAIT",
    "BOL",
    "CUILLERE",
    "FOUET",
    "PLAN_DE_TRAVAIL",
    "POMME"
]

def construire_schema_plan(liste_objets: List[str]):
    """Génère dynamiquement un schéma Pydantic verrouillé sur les objets disponibles."""
    # Création d'un Enum dynamique avec uniquement les objets de la liste
    CibleEnum = Enum("CibleEnum", {obj: obj for obj in liste_objets}, type=str)
    
    EtapeDynamique = create_model(
        "EtapeRobot",
        action=(ActionRobot, ...),
        cible=(CibleEnum, Field(description="Uniquement un objet présent dans la liste autorisée"))
    )
    
    return create_model(
        "PlanRecette",
        etapes=(List[EtapeDynamique], ...)
    )


def generer_plan_robot(
    recette_texte: str, 
    objets_disponibles: list[str], 
    modele: str = "qwen2.5:7b"
) -> str:
    # Construction du schéma JSON verrouillé sur la scène actuelle
    PlanSchema = construire_schema_plan(objets_disponibles)
    liste_str = ", ".join(objets_disponibles)

    system_prompt = f"""
        Tu es un planificateur pour un robot cuisinier à un bras.
        Actions autorisées : PRENDRE, POSER, POSER_DANS, VERSER_DANS, MELANGER.
        Objets disponibles sur la table : [{liste_str}].

        Règles strictes :
        1. Utilise UNIQUEMENT les objets de la liste disponible. Si un objet de la recette n'est pas dans la liste, remplace-le par l'équivalent le plus proche disponible (ex: SALADIER -> BOL) ou ignore l'étape.
        2. Pour VERSER_DANS : PRENDRE l'ingrédient -> VERSER_DANS le contenant -> POSER sur PLAN_DE_TRAVAIL.
        3. Pour MELANGER : PRENDRE l'ustensile -> MELANGER le contenant -> POSER sur PLAN_DE_TRAVAIL.
        4. Pince vide obligatoire avant chaque PRENDRE.
        5. Pour des ingrédients qui ne se "posent" pas, mais qui se versent, utilise l'action VERSER_DANS.
    """

    # Note : l'exemple doit aussi n'utiliser que des objets valides du schéma !
    exemple_recette = "Mets une fraise dans le bol, verse du lait dedans et mélange avec un fouet."
    exemple_sortie = {
        "etapes": [
            {"action": "PRENDRE", "cible": "FRAISE"},
            {"action": "POSER_DANS", "cible": "BOL"},
            {"action": "PRENDRE", "cible": "LAIT"},
            {"action": "VERSER_DANS", "cible": "BOL"},
            {"action": "POSER", "cible": "PLAN_DE_TRAVAIL"},
            {"action": "PRENDRE", "cible": "FOUET"},
            {"action": "MELANGER", "cible": "BOL"},
            {"action": "POSER", "cible": "PLAN_DE_TRAVAIL"}
        ]
    }

    response = ollama.chat(
        model=modele,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Recette : {exemple_recette}"},
            {"role": "assistant", "content": json.dumps(exemple_sortie)},
            {"role": "user", "content": f"Recette : {recette_texte}"}
        ],
        format=PlanSchema.model_json_schema(),
        options={"temperature": 0.0}
    )

    plan_valide = PlanSchema.model_validate_json(response["message"]["content"])
    return plan_valide.model_dump_json(indent=2)

class RecipeNode:
    def __init__(self):
        self.pub_action = rospy.Publisher("/action", Action, queue_size=1)
        self.sub_status = rospy.Subscriber("/status", String, self.callback_status)
        self.rate = rospy.Rate(10)  # 10 Hz
        self.wait_for_status = False


    def manage_plan(self, plan: dict):
        steps = plan['etapes']
        for step in steps:
            if rospy.is_shutdown():
                break
            action_msg = Action()
            action_msg.header.stamp = rospy.Time.now()
            action_msg.header.frame_id = "robot_frame"
            action_msg.action = step['action']
            action_msg.object = step['cible']
            rospy.sleep(1)
            self.pub_action.publish(action_msg)

            rospy.loginfo(f"Published action: {step['action']} on object: {step['cible']}")

            self.wait_for_status = True
            
            while self.wait_for_status and not rospy.is_shutdown():
                self.rate.sleep()

    def callback_status(self, msg):
        rospy.loginfo(f"Received status: {msg.data}")
        if msg.data == "Success":
            self.wait_for_status = False
            


if __name__ == "__main__":
    rospy.init_node("recipe_node")
    """recette_test = (
        "Prends une pomme et mets-la sur le plan de travail."
    )"""
    recipe_node = RecipeNode()
    #plan = ast.literal_eval(generer_plan_robot(recette_test, OBJETS_AUTORISES))
    plan = {
        "etapes": [
            {"action": "GRAB", "cible": "strawberry"},
        ]
    }
    recipe_node.manage_plan(plan)
    rospy.spin()