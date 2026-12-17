import os
import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from recipe_parser import generate_robot_plan, ALLOWED_OBJECTS

import rospy
from std_msgs.msg import String, Bool

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECIPES_DIR = os.path.join(BASE_DIR, "recipes")


class ChefOrchestratorNode:
    def __init__(self, ui_callback):
        self.ui_callback = ui_callback
        self.cmd_pub = rospy.Publisher('/robot/action_command', String, queue_size=10)
        self.done_sub = rospy.Subscriber('/robot/action_done', Bool, self.action_done_callback)

        self.current_steps = []
        self.current_index = 0
        self.is_running = False

    def start_recipe(self, steps: list):
        if not steps:
            return
        self.current_steps = steps
        self.current_index = 0
        self.is_running = True
        self.send_current_step()

    def stop_recipe(self):
        self.is_running = False
        self.ui_callback("Stopped by user.", -1)

    def send_current_step(self):
        if not self.is_running:
            return

        if self.current_index < len(self.current_steps):
            step = self.current_steps[self.current_index]

            msg = String()
            msg.data = json.dumps(step)
            self.cmd_pub.publish(msg)

            log_text = f"[{self.current_index + 1}/{len(self.current_steps)}] Sending: {step['action']} -> {step['target']}"
            rospy.loginfo(log_text)
            self.ui_callback(log_text, self.current_index)
        else:
            self.is_running = False
            rospy.loginfo("Recipe finished!")
            self.ui_callback("Recipe completed successfully!", len(self.current_steps))

    def action_done_callback(self, msg: Bool):
        if self.is_running and msg.data is True:
            rospy.loginfo(f"Confirmation received for step {self.current_index + 1}.")
            self.current_index += 1
            self.send_current_step()


class ChefInterfaceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Chef Robot")
        self.root.geometry("450x420")

        rospy.init_node('chef_orchestrator_node', anonymous=True, disable_signals=True)
        self.ros_node = ChefOrchestratorNode(self.update_ui)
        self.ros_thread = threading.Thread(target=rospy.spin, daemon=True)
        self.ros_thread.start()

        self.loaded_recipe = []
        self.build_ui()
        self.load_file_list()

    def build_ui(self):
        frame_top = tk.Frame(self.root, pady=10, padx=10)
        frame_top.pack(fill=tk.X)

        tk.Label(frame_top, text="Select a recipe:").pack(anchor=tk.W)

        select_frame = tk.Frame(frame_top)
        select_frame.pack(fill=tk.X, pady=5)

        self.combo_recipes = ttk.Combobox(select_frame, state="readonly")
        self.combo_recipes.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.combo_recipes.bind("<<ComboboxSelected>>", self.display_recipe_preview)

        btn_refresh = tk.Button(select_frame, text="↻", command=self.load_file_list)
        btn_refresh.pack(side=tk.RIGHT, padx=(5, 0))

        btn_new_ai = tk.Button(
            select_frame, text="+ AI", bg="#2196F3", fg="white",
            font=("Arial", 9, "bold"), command=self.open_ai_window
        )
        btn_new_ai.pack(side=tk.RIGHT, padx=(5, 0))

        tk.Label(self.root, text="Action sequence:").pack(anchor=tk.W, padx=10)
        self.listbox_steps = tk.Listbox(self.root, height=12, font=("Courier", 10))
        self.listbox_steps.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        frame_btn = tk.Frame(self.root, pady=10, padx=10)
        frame_btn.pack(fill=tk.X)

        self.btn_start = tk.Button(
            frame_btn, text="Start Recipe", bg="#4CAF50", fg="white",
            font=("Arial", 10, "bold"), command=self.start
        )
        self.btn_start.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        self.btn_stop = tk.Button(
            frame_btn, text="Stop", bg="#f44336", fg="white",
            font=("Arial", 10, "bold"), command=self.ros_node.stop_recipe
        )
        self.btn_stop.pack(side=tk.RIGHT)

        self.status_label = tk.Label(self.root, text="Waiting...", bd=1, relief=tk.SUNKEN, anchor=tk.W)
        self.status_label.pack(side=tk.BOTTOM, fill=tk.X)

    def load_file_list(self):
        os.makedirs(RECIPES_DIR, exist_ok=True)
        files = [f for f in os.listdir(RECIPES_DIR) if f.endswith(".json")]
        self.combo_recipes["values"] = files
        if files:
            self.combo_recipes.current(0)
            self.display_recipe_preview()

    def display_recipe_preview(self, event=None):
        filename = self.combo_recipes.get()
        if not filename:
            return
        filepath = os.path.join(RECIPES_DIR, filename)
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            self.loaded_recipe = data.get("steps", [])

        self.listbox_steps.delete(0, tk.END)
        for i, step in enumerate(self.loaded_recipe):
            self.listbox_steps.insert(tk.END, f"{i+1}. {step['action']:<12} -> {step['target']}")

    def start(self):
        if not self.loaded_recipe:
            messagebox.showwarning("Warning", "No recipe selected.")
            return
        self.ros_node.start_recipe(self.loaded_recipe)

    def update_ui(self, status_message: str, active_index: int):
        self.root.after(0, self._update_ui_safe, status_message, active_index)

    def open_ai_window(self):
        # 1. Ask for the file name
        recipe_name = simpledialog.askstring(
            "New Recipe", "Recipe name", parent=self.root
        )
        if not recipe_name:
            return

        # 2. Ask for the recipe text
        recipe_text = simpledialog.askstring(
            "Description", "Describe the recipe:", parent=self.root
        )
        if not recipe_text:
            return

        self.status_label.config(text="AI generation in progress...")

        # Call Ollama in a separate thread to avoid freezing the UI
        threading.Thread(
            target=self._generate_and_save_thread,
            args=(recipe_name, recipe_text),
            daemon=True
        ).start()

    def _generate_and_save_thread(self, recipe_name: str, recipe_text: str):
        try:
            json_str = generate_robot_plan(recipe_text, ALLOWED_OBJECTS)

            clean_name = "".join(c if c.isalnum() or c in "_-" else "_" for c in recipe_name.lower())
            filepath = os.path.join(RECIPES_DIR, f"{clean_name}.json")

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(json_str)

            self.root.after(0, self._after_ai_generation, f"{clean_name}.json")

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("AI Error", f"Generation failed:\n{e}"))
            self.root.after(0, lambda: self.status_label.config(text="Error during generation."))

    def _after_ai_generation(self, filename: str):
        self.load_file_list()
        self.combo_recipes.set(filename)
        self.display_recipe_preview()
        self.status_label.config(text=f"Recipe '{filename}' created and loaded!")

    def _update_ui_safe(self, status_message: str, active_index: int):
        self.status_label.config(text=status_message)
        self.listbox_steps.selection_clear(0, tk.END)
        if 0 <= active_index < self.listbox_steps.size():
            self.listbox_steps.selection_set(active_index)
            self.listbox_steps.see(active_index)

    def close(self):
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ChefInterfaceApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()