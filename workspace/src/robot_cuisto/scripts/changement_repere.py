#!/usr/bin/env python3
"""
Changement de repère caméra -> robot pour le VRAI matériel (sans Gazebo / sans TF).

Convention : T_a_b = pose du repère b exprimée dans le repère a.
  - Repère caméra : repère optique (X droite, Y bas, Z devant l'objectif)
  - Repère robot  : j2n6s200_link_base
"""
import numpy as np


# ---------------------------------------------------------------------------
# PARAMÈTRES DE CALIBRATION (à ajuster)
# ---------------------------------------------------------------------------
# Position de l'origine du robot dans le repère caméra, en mètres (donnée connue)
TRANSLATION_CAM_ROBOT = np.array([-0.13286067, -0.28688227, 1.2858736]) #[-0.1368, -0.2797, 1.2242]

# Orientation du repère robot dans le repère caméra, en degrés (roll, pitch, yaw).
# /!\ VALEUR PAR DÉFAUT = axes alignés : à remplacer par la vraie orientation,
# sinon les points obtenus seront faux.
ROTATION_CAM_ROBOT_EULER_DEG = np.array([-179.82001361, -1.15316196, 0.18557503]) #(180.0, 0.0, 0.0)


def _matrice_depuis_euler(euler_deg):
    rx, ry, rz = np.deg2rad(euler_deg)

    Rx = np.array([[1, 0, 0],
                   [0, np.cos(rx), -np.sin(rx)],
                   [0, np.sin(rx),  np.cos(rx)]])

    Ry = np.array([[ np.cos(ry), 0, np.sin(ry)],
                   [0,           1, 0],
                   [-np.sin(ry), 0, np.cos(ry)]])

    Rz = np.array([[np.cos(rz), -np.sin(rz), 0],
                   [np.sin(rz),  np.cos(rz), 0],
                   [0,           0,          1]])

    # Convention extrinsèque 'xyz' (équivalente à R.from_euler("xyz", ...))
    return Rz @ Ry @ Rx


def changement_repere_generique(point, T_matrice):
    """Applique une matrice de transformation 4x4 à un point [X, Y, Z]."""
    p_hom = np.array([point[0], point[1], point[2], 1.0])
    p_transf_hom = T_matrice @ p_hom
    return p_transf_hom[:3]


def recuperer_matrice_camera_a_robot(translation=None, euler_deg=None):
    """
    Retourne T_robot_camera (4x4) : transforme un point exprimé dans le repère
    caméra en point exprimé dans le repère robot.
    """
    t = TRANSLATION_CAM_ROBOT if translation is None else np.asarray(translation, float)
    e = ROTATION_CAM_ROBOT_EULER_DEG if euler_deg is None else euler_deg

    R_cam_robot = _matrice_depuis_euler(e)

    # Pose du robot dans la caméra
    T_cam_robot = np.identity(4)
    T_cam_robot[:3, :3] = R_cam_robot
    T_cam_robot[:3, 3] = t

    # Inverse analytique : pose de la caméra dans le robot
    T_robot_cam = np.identity(4)
    T_robot_cam[:3, :3] = R_cam_robot.T
    T_robot_cam[:3, 3] = -R_cam_robot.T @ t
    return T_robot_cam


def estimer_transformation(points_camera, points_robot):
    """
    Calibration à partir de N >= 3 points non alignés mesurés dans les deux
    repères (algorithme de Kabsch). Retourne T_robot_camera (4x4).
    """
    A = np.asarray(points_camera, float)
    B = np.asarray(points_robot, float)
    ca, cb = A.mean(axis=0), B.mean(axis=0)
    H = (A - ca).T @ (B - cb)
    U, _, Vt = np.linalg.svd(H)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    Rot = Vt.T @ D @ U.T
    T = np.identity(4)
    T[:3, :3] = Rot
    T[:3, 3] = cb - Rot @ ca
    return T


if __name__ == "__main__":
    T = recuperer_matrice_camera_a_robot()
    print("T_robot_camera =\n", np.round(T, 4))
    # Test : l'origine du robot vu par la caméra doit donner (0, 0, 0)
    print("Origine robot :", np.round(changement_repere_generique(TRANSLATION_CAM_ROBOT, T), 6))