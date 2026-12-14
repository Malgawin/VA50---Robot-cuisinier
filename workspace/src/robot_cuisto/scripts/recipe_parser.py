import json
from enum import Enum
from pydantic import BaseModel, Field, create_model
import ollama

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
    "PLAN_DE_TRAVAIL"
]

def construire_schema_plan(liste_objets: list[str]):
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
        etapes=(list[EtapeDynamique], ...)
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


if __name__ == "__main__":
    recette_test = (
        "Prends une fraise et mets-la dans le saladier."
        "Verse du sucre dedans, puis mélange avec une cuillère."
    )
    print(generer_plan_robot(recette_test, OBJETS_AUTORISES))