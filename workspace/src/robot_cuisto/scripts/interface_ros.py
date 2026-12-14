import os
import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from recipe_parser import generer_plan_robot, OBJETS_AUTORISES

import rospy
from std_msgs.msg import String, Bool

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOSSIER_RECETTES = os.path.join(BASE_DIR, "recettes")

class ChefOrchestratorNode:
    def __init__(self, ui_callback):
        self.ui_callback = ui_callback
        self.cmd_pub = rospy.Publisher('/robot/commande_action', String, queue_size=10)
        self.done_sub = rospy.Subscriber('/robot/action_terminee', Bool, self.action_terminee_callback)

        self.etapes_en_cours = []
        self.index_courant = 0
        self.en_execution = False

    def demarrer_recette(self, etapes: list):
        if not etapes:
            return
        self.etapes_en_cours = etapes
        self.index_courant = 0
        self.en_execution = True
        self.envoyer_etape_courante()

    def arreter_recette(self):
        self.en_execution = False
        self.ui_callback("Arrêté par l'utilisateur.", -1)

    def envoyer_etape_courante(self):
        if not self.en_execution:
            return

        if self.index_courant < len(self.etapes_en_cours):
            etape = self.etapes_en_cours[self.index_courant]
            
            msg = String()
            msg.data = json.dumps(etape)
            self.cmd_pub.publish(msg)

            texte_log = f"[{self.index_courant + 1}/{len(self.etapes_en_cours)}] Envoi : {etape['action']} -> {etape['cible']}"
            rospy.loginfo(texte_log)
            self.ui_callback(texte_log, self.index_courant)
        else:
            self.en_execution = False
            rospy.loginfo("Recette terminée !")
            self.ui_callback("Recette terminée avec succès !", len(self.etapes_en_cours))

    def action_terminee_callback(self, msg: Bool):
        if self.en_execution and msg.data is True:
            rospy.loginfo(f"Confirmation reçue pour l'étape {self.index_courant + 1}.")
            self.index_courant += 1
            self.envoyer_etape_courante()


class InterfaceChefApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Robot Cuisto")
        self.root.geometry("450x420")

        rospy.init_node('chef_orchestrator_node', anonymous=True, disable_signals=True)
        self.ros_node = ChefOrchestratorNode(self.mettre_a_jour_ui)
        self.ros_thread = threading.Thread(target=rospy.spin, daemon=True)
        self.ros_thread.start()

        self.recette_chargee = []
        self.construire_ui()
        self.charger_liste_fichiers()

    def construire_ui(self):
        frame_top = tk.Frame(self.root, pady=10, padx=10)
        frame_top.pack(fill=tk.X)

        tk.Label(frame_top, text="Sélectionner une recette :").pack(anchor=tk.W)
        
        select_frame = tk.Frame(frame_top)
        select_frame.pack(fill=tk.X, pady=5)

        self.combo_recettes = ttk.Combobox(select_frame, state="readonly")
        self.combo_recettes.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.combo_recettes.bind("<<ComboboxSelected>>", self.afficher_apercu_recette)

        btn_refresh = tk.Button(select_frame, text="↻", command=self.charger_liste_fichiers)
        btn_refresh.pack(side=tk.RIGHT, padx=(5, 0))

        btn_new_ia = tk.Button(
            select_frame, text="+ IA", bg="#2196F3", fg="white",
            font=("Arial", 9, "bold"), command=self.ouvrir_fenetre_ia
        )
        btn_new_ia.pack(side=tk.RIGHT, padx=(5, 0))

        tk.Label(self.root, text="Séquence d'actions :").pack(anchor=tk.W, padx=10)
        self.listbox_etapes = tk.Listbox(self.root, height=12, font=("Courier", 10))
        self.listbox_etapes.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        frame_btn = tk.Frame(self.root, pady=10, padx=10)
        frame_btn.pack(fill=tk.X)

        self.btn_start = tk.Button(
            frame_btn, text="Lancer la recette", bg="#4CAF50", fg="white",
            font=("Arial", 10, "bold"), command=self.lancer
        )
        self.btn_start.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        self.btn_stop = tk.Button(
            frame_btn, text="Stop", bg="#f44336", fg="white",
            font=("Arial", 10, "bold"), command=self.ros_node.arreter_recette
        )
        self.btn_stop.pack(side=tk.RIGHT)

        self.label_statut = tk.Label(self.root, text="En attente...", bd=1, relief=tk.SUNKEN, anchor=tk.W)
        self.label_statut.pack(side=tk.BOTTOM, fill=tk.X)

    def charger_liste_fichiers(self):
        os.makedirs(DOSSIER_RECETTES, exist_ok=True)
        fichiers = [f for f in os.listdir(DOSSIER_RECETTES) if f.endswith(".json")]
        self.combo_recettes["values"] = fichiers
        if fichiers:
            self.combo_recettes.current(0)
            self.afficher_apercu_recette()

    def afficher_apercu_recette(self, event=None):
        fichier = self.combo_recettes.get()
        if not fichier:
            return
        chemin = os.path.join(DOSSIER_RECETTES, fichier)
        with open(chemin, "r", encoding="utf-8") as f:
            data = json.load(f)
            self.recette_chargee = data.get("etapes", [])

        self.listbox_etapes.delete(0, tk.END)
        for i, etape in enumerate(self.recette_chargee):
            self.listbox_etapes.insert(tk.END, f"{i+1}. {etape['action']:<12} -> {etape['cible']}")

    def lancer(self):
        if not self.recette_chargee:
            messagebox.showwarning("Attention", "Aucune recette sélectionnée.")
            return
        self.ros_node.demarrer_recette(self.recette_chargee)

    def mettre_a_jour_ui(self, message_statut: str, index_actif: int):
        self.root.after(0, self._update_ui_safe, message_statut, index_actif)

    def ouvrir_fenetre_ia(self):
        # 1. Demander le nom du fichier
        nom_recette = simpledialog.askstring(
            "Nouvelle recette", "Nom de la recette", parent=self.root
        )
        if not nom_recette:
            return

        # 2. Demander le texte de la recette
        texte_recette = simpledialog.askstring(
            "Description", "Décrivez la recette :", parent=self.root
        )
        if not texte_recette:
            return

        self.label_statut.config(text="Génération IA en cours...")
        
        # Appel à Ollama dans un thread séparé pour ne pas bloquer l'interface
        threading.Thread(
            target=self._generer_et_sauvegarder_thread,
            args=(nom_recette, texte_recette),
            daemon=True
        ).start()

    def _generer_et_sauvegarder_thread(self, nom_recette: str, texte_recette: str):
        try:
            json_str = generer_plan_robot(texte_recette, OBJETS_AUTORISES)

            nom_propre = "".join(c if c.isalnum() or c in "_-" else "_" for c in nom_recette.lower())
            chemin_fichier = os.path.join(DOSSIER_RECETTES, f"{nom_propre}.json")

            with open(chemin_fichier, "w", encoding="utf-8") as f:
                f.write(json_str)

            self.root.after(0, self._apres_generation_ia, f"{nom_propre}.json")

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Erreur IA", f"Échec de génération :\n{e}"))
            self.root.after(0, lambda: self.label_statut.config(text="Erreur lors de la génération."))

    def _apres_generation_ia(self, nom_fichier: str):
        self.charger_liste_fichiers()
        self.combo_recettes.set(nom_fichier)
        self.afficher_apercu_recette()
        self.label_statut.config(text=f"Recette '{nom_fichier}' créée et chargée !")

    def _update_ui_safe(self, message_statut: str, index_actif: int):
        self.label_statut.config(text=message_statut)
        self.listbox_etapes.selection_clear(0, tk.END)
        if 0 <= index_actif < self.listbox_etapes.size():
            self.listbox_etapes.selection_set(index_actif)
            self.listbox_etapes.see(index_actif)

    def fermer(self):
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = InterfaceChefApp(root)
    root.protocol("WM_DELETE_WINDOW", app.fermer)
    root.mainloop()