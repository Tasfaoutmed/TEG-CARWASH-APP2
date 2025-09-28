import os
import sqlite3
import tkinter as tk
from tkinter import messagebox, Toplevel, Text, Scrollbar, simpledialog
from barcode import Code128
from barcode.writer import ImageWriter
from datetime import datetime
from PIL import Image, ImageTk, ImageDraw, ImageFont
from io import BytesIO

# ---------- Base de données ----------
conn = sqlite3.connect("teg.db")
c = conn.cursor()
c.execute("""CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE,
                car_type TEXT,
                brand TEXT,
                plate TEXT,
                created_at TEXT
            )""")
conn.commit()


# ---------- Génération code-barres ----------
def generate_barcode(code):
    barcode_img_io = BytesIO()
    barcode = Code128(code, writer=ImageWriter())
    barcode.write(barcode_img_io, options={"write_text": False})
    barcode_img_io.seek(0)

    img = Image.open(barcode_img_io).convert("RGB")

    # Ajouter texte en dessous du code-barres
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except:
        font = ImageFont.load_default()

    w, h = img.size
    try:
        bbox = draw.textbbox((0, 0), code, font=font)
        text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    except AttributeError:
        text_w, text_h = draw.textsize(code, font=font)

    new_img = Image.new("RGB", (w, h + text_h + 10), "white")
    new_img.paste(img, (0, 0))
    draw = ImageDraw.Draw(new_img)
    draw.text(((w - text_w) / 2, h + 5), code, font=font, fill="black")

    return new_img


# ---------- Génération ticket ----------
def generate_ticket(master=False):
    car_type = entry_car_type.get()
    brand = entry_brand.get()
    plate = entry_plate.get()

    if not master and (not car_type or not brand or not plate):
        messagebox.showerror("Erreur", "Veuillez remplir tous les champs")
        return

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if master:
        code = "MASTER"
        c.execute("INSERT INTO tickets (code, car_type, brand, plate, created_at) VALUES (?, ?, ?, ?, ?)",
                  (code, car_type, brand, plate, created_at))
        conn.commit()
    else:
        # Générer un ticket basé sur l’ID auto-incrémenté
        c.execute("INSERT INTO tickets (code, car_type, brand, plate, created_at) VALUES (?, ?, ?, ?, ?)",
                  ("TEMP", car_type, brand, plate, created_at))
        conn.commit()

        ticket_id = c.lastrowid
        code = f"TEG-{ticket_id:05d}"
        c.execute("UPDATE tickets SET code=? WHERE id=?", (code, ticket_id))
        conn.commit()

    # Compter passages du véhicule
    c.execute("SELECT COUNT(*) FROM tickets WHERE plate=?", (plate,))
    passage_count = c.fetchone()[0]

    # Générer le code-barres en mémoire
    barcode_img = generate_barcode(code).resize((280, 100))
    tk_img = ImageTk.PhotoImage(barcode_img)

    # --- Fenêtre de prévisualisation ---
    preview = Toplevel(root)
    preview.title("Prévisualisation Ticket")
    preview.geometry("350x500")

    tk.Label(preview, text=f"Type : {car_type}", font=("Arial", 12)).pack(pady=5)
    tk.Label(preview, text=f"Marque : {brand}", font=("Arial", 12)).pack(pady=5)
    tk.Label(preview, text=f"Matricule : {plate}", font=("Arial", 12)).pack(pady=5)
    tk.Label(preview, text=f"Date : {created_at}", font=("Arial", 10)).pack(pady=5)
    tk.Label(preview, text=f"Nombre de passages : {passage_count}", font=("Arial", 12, "bold")).pack(pady=5)

    lbl_img = tk.Label(preview, image=tk_img)
    lbl_img.image = tk_img
    lbl_img.pack(pady=10)

    # Impression avec infos client
    def print_ticket():
        try:
            ticket_file = "ticket_temp.png"

            # Créer une image contenant infos + code-barres
            W, H = 400, 300
            ticket_img = Image.new("RGB", (W, H), "white")
            d = ImageDraw.Draw(ticket_img)
            try:
                font = ImageFont.truetype("arial.ttf", 16)
            except:
                font = ImageFont.load_default()

            d.text((10, 10), f"Type: {car_type}", font=font, fill="black")
            d.text((10, 35), f"Marque: {brand}", font=font, fill="black")
            d.text((10, 60), f"Matricule: {plate}", font=font, fill="black")
            d.text((10, 85), f"Date: {created_at}", font=font, fill="black")
            d.text((10, 110), f"Passages: {passage_count}", font=font, fill="black")

            ticket_img.paste(barcode_img, (60, 150))

            ticket_img.save(ticket_file)
            os.startfile(ticket_file, "print")
            messagebox.showinfo("Impression", "Ticket envoyé à l'imprimante")
        except Exception as e:
            messagebox.showerror("Erreur", str(e))

    tk.Button(preview, text="Imprimer", command=print_ticket).pack(pady=10)


# ---------- Fonctions Rapports ----------
def view_report(rows, title="Rapport"):
    if not rows:
        messagebox.showinfo("Rapport", "Aucun ticket trouvé")
        return

    win = Toplevel(root)
    win.title(title)
    win.geometry("650x400")

    text = Text(win, wrap="none")
    text.pack(side="left", fill="both", expand=True)
    scrollbar = Scrollbar(win, command=text.yview)
    scrollbar.pack(side="right", fill="y")
    text.configure(yscrollcommand=scrollbar.set)

    text.insert("end", f"{'ID':<5} {'Code':<12} {'Type':<12} {'Marque':<12} {'Plaque':<12} {'Date'}\n")
    text.insert("end", "-"*90 + "\n")
    for row in rows:
        text.insert("end", f"{row[0]:<5} {row[1]:<12} {row[2] or '':<12} {row[3] or '':<12} {row[4] or '':<12} {row[5]}\n")
    text.config(state="disabled")

    def print_report():
        temp_file = "rapport.txt"
        with open(temp_file, "w", encoding="utf-8") as f:
            for row in rows:
                f.write(f"{row}\n")
        os.startfile(temp_file, "print")
        messagebox.showinfo("Impression", "Rapport envoyé à l'imprimante")

    tk.Button(win, text="Imprimer Rapport", command=print_report).pack(pady=5)


def view_daily_report():
    today = datetime.now().strftime("%Y-%m-%d")
    c.execute("SELECT * FROM tickets WHERE DATE(created_at)=?", (today,))
    rows = c.fetchall()
    view_report(rows, title=f"Rapport journalier - {today}")


def view_all_report():
    c.execute("SELECT * FROM tickets ORDER BY id ASC")
    rows = c.fetchall()
    view_report(rows, title="Rapport complet")


# ---------- Recherche ----------
def search_by_plate():
    plate = simpledialog.askstring("Recherche", "Entrer la matricule :")
    if not plate:
        return
    c.execute("SELECT * FROM tickets WHERE plate=?", (plate,))
    rows = c.fetchall()
    view_report(rows, title=f"Recherche par Matricule - {plate}")


def search_by_date():
    date = simpledialog.askstring("Recherche", "Entrer la date (YYYY-MM-DD) :")
    if not date:
        return
    c.execute("SELECT * FROM tickets WHERE DATE(created_at)=?", (date,))
    rows = c.fetchall()
    view_report(rows, title=f"Recherche par Date - {date}")


# ---------- Interface ----------
root = tk.Tk()
root.title("TEG Carwash - Ticket Generator")
root.geometry("400x550")

tk.Label(root, text="Type de voiture:").pack()
entry_car_type = tk.Entry(root)
entry_car_type.pack()

tk.Label(root, text="Marque:").pack()
entry_brand = tk.Entry(root)
entry_brand.pack()

tk.Label(root, text="Matricule:").pack()
entry_plate = tk.Entry(root)
entry_plate.pack()

tk.Button(root, text="Générer Ticket", width=25, command=lambda: generate_ticket(master=False)).pack(pady=5)
tk.Button(root, text="Générer MASTER", width=25, command=lambda: generate_ticket(master=True)).pack(pady=5)

tk.Button(root, text="Voir Rapport Journalier", width=25, command=view_daily_report).pack(pady=5)
tk.Button(root, text="Voir Rapport Complet", width=25, command=view_all_report).pack(pady=5)

tk.Button(root, text="Recherche par Matricule", width=25, command=search_by_plate).pack(pady=5)
tk.Button(root, text="Recherche par Date", width=25, command=search_by_date).pack(pady=5)

root.mainloop()
