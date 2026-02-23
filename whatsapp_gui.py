import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from tkinter import ttk
import subprocess
import threading
import os
import csv
import re

# --- Variables globales ---
total_contactos = 0
contactos_procesados = 0

# --- Funciones de GUI ---
def seleccionar_csv():
    global total_contactos
    ruta = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
    if ruta:
        entry_csv.delete(0, tk.END)
        entry_csv.insert(0, ruta)

        # Leer CSV para contar contactos
        try:
            with open(ruta, newline='', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                total_contactos = sum(1 for _ in reader)

            # Actualizar etiquetas sin mostrar messagebox
            barra_progreso["value"] = 0
            etiqueta_total_contactos.config(text=f"Contactos a procesar: {total_contactos}")
            etiqueta_progreso.config(text=f"Progreso: 0% (0/{total_contactos})")

        except Exception as e:
            messagebox.showerror("Error", f"No se pudo leer el CSV.\n{e}")

def seleccionar_template():
    ruta = filedialog.askopenfilename(filetypes=[("Text Files", "*.txt")])
    if ruta:
        entry_template.delete(0, tk.END)
        entry_template.insert(0, ruta)

def ejecutar_script():
    # Evitar doble inicio si ya está en curso
    if getattr(root, "_worker_running", False):
        messagebox.showwarning("En proceso", "Ya hay un envío en curso.")
        return
    # Ejecutar en hilo para NO BLOQUEAR la GUI
    thread = threading.Thread(target=ejecutar_script_en_hilo, daemon=True)
    thread.start()

def ejecutar_script_en_hilo():
    global contactos_procesados
    contactos_procesados = 0

    csv_path = entry_csv.get().strip()
    template_path = entry_template.get().strip()

    if not os.path.isfile(csv_path) or not os.path.isfile(template_path):
        if not os.path.isfile(csv_path):
            root.after(0, lambda: messagebox.showerror("No hay archivo CSV", "Debes de incluir un archivo CSV válido"))
        elif not os.path.isfile(template_path):
            root.after(0, lambda: messagebox.showerror("No hay una plantilla", "Debes de incluir una plantilla válida"))
        return

    dry = "--dry" if var_dry.get() else ""
    # usar -u para modo unbuffered y recibir salida en vivo
    cmd = f'python -u whatsapp_bulk_send.py --csv "{csv_path}" --template-file "{template_path}" {dry}'

    # marcar que hay un worker corriendo
    root._worker_running = True
    root.after(0, lambda: agregar_output(f"\nEjecutando: {cmd}\n"))

    # patrón robusto para detectar contacto procesado
    # detecta: "to:", "[SENDING]", "[SENT]", "->", "Enviando" (español), etc.
    pattern = re.compile(r'\bto:|\[SENDING\]|\[SENT\]|->|enviando|enviado', re.IGNORECASE)

    try:
        proceso = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True)

        # Leer stdout y stderr en tiempo real
        # Se procesan ambas salidas (stdout preferente)
        def stream_reader(pipe):
            for raw_line in iter(pipe.readline, ""):
                if not raw_line:
                    break
                line = raw_line.rstrip("\n")
                # escribir en la consola GUI (desde hilo: usar after)
                root.after(0, lambda ln=line: agregar_output(ln + "\n"))

                # si la línea coincide con patrón, actualizar progreso en GUI
                if total_contactos > 0 and pattern.search(line):
                    # actualizar desde hilo principal
                    root.after(0, actualizar_progreso)

            pipe.close()

        t_out = threading.Thread(target=stream_reader, args=(proceso.stdout,), daemon=True)
        t_err = threading.Thread(target=stream_reader, args=(proceso.stderr,), daemon=True)
        t_out.start()
        t_err.start()

        # esperar a que termine el proceso y los readers
        proceso.wait()
        t_out.join()
        t_err.join()

        root.after(0, lambda: agregar_output("\n=== PROCESO FINALIZADO ===\n"))
    except Exception as e:
        root.after(0, lambda: agregar_output(f"\nError lanzando proceso: {e}\n"))
    finally:
        root._worker_running = False

def agregar_output(texto):
    output_console.insert(tk.END, texto)
    output_console.see(tk.END)

def actualizar_progreso():
    global contactos_procesados, total_contactos
    contactos_procesados += 1
    if total_contactos <= 0:
        porcentaje = 0
    else:
        porcentaje = int((contactos_procesados / total_contactos) * 100)
    barra_progreso["value"] = porcentaje
    etiqueta_progreso.config(text=f"Progreso: {porcentaje}% ({contactos_procesados}/{total_contactos})")

# --- GUI principal ---
root = tk.Tk()
root.title("Envío Masivo de WhatsApp")
root.geometry("750x700")
tk.Label(root, text="ENVÍO DE MENSAJES AUTOMÁTICOS DE WHATSAPP", font=("Arial", 14, "bold")).pack(pady=10)

# --- Selección de archivos ---
tk.Label(root, text="Selecciona el archivo CSV:").pack()
frame_csv = tk.Frame(root)
frame_csv.pack()
entry_csv = tk.Entry(frame_csv, width=60)
entry_csv.pack(side=tk.LEFT, padx=5)
tk.Button(frame_csv, text="Buscar...", command=seleccionar_csv).pack(side=tk.LEFT)

tk.Label(root, text="Selecciona la plantilla a utilizar:").pack()
frame_template = tk.Frame(root)
frame_template.pack()
entry_template = tk.Entry(frame_template, width=60)
entry_template.pack(side=tk.LEFT, padx=5)
tk.Button(frame_template, text="Buscar...", command=seleccionar_template).pack(side=tk.LEFT, pady=20)

# --- Check de Dry Run ---
var_dry = tk.BooleanVar()
tk.Label(root, text="Solo visualizar sin enviar los mensajes reales:").pack()
tk.Checkbutton(root, text="Solo prueba (dry-run)", font=("bold"), variable=var_dry).pack()

# --- Barra de Progreso ---
etiqueta_total_contactos = tk.Label(root, text="Contactos a procesar: 0")
etiqueta_total_contactos.pack(pady=2)

etiqueta_progreso = tk.Label(root, text="Progreso: 0%")
etiqueta_progreso.pack(pady=5)

barra_progreso = ttk.Progressbar(root, orient="horizontal", length=500, mode="determinate")
barra_progreso.pack(pady=5)

# --- Botón Enviar ---
tk.Button(root, text="Iniciar Envío", command=ejecutar_script,
          bg="#4CAF50", fg="white", font=("Arial", 12), width=20).pack(pady=15)

# --- Consola de salida ---
tk.Label(root, text="Previsualización de los mensajes:").pack()
output_console = scrolledtext.ScrolledText(root, width=80, height=15)
output_console.pack(padx=10)

# --- Iniciar GUI ---
root.mainloop()
