"""
Timetable Manager - versão simples
Desenvolvedor: Darcio Ramires de Lima
Licença: MIT (livre)
Arquivo: timetable_manager.py

Requisitos:
- Python 3 (recomendado)
- Tkinter (normalmente já presente)
- Bibliotecas opcionais:
    pip install openpyxl reportlab
"""

import sqlite3
import os
import csv
import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

# Try optional libs
try:
    import openpyxl
    HAS_XLSX = True
except Exception:
    HAS_XLSX = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas as pdfcanvas
    HAS_PDF = True
except Exception:
    HAS_PDF = False

DB_FILENAME = "timetable.db"

# -------------------------
# Database helpers
# -------------------------
def init_db():
    conn = sqlite3.connect(DB_FILENAME)
    c = conn.cursor()
    c.execute('''
    CREATE TABLE IF NOT EXISTS teachers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        periods_per_day INTEGER DEFAULT 6
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        class_id INTEGER,
        teacher_id INTEGER,
        weekly_hours INTEGER DEFAULT 4,
        FOREIGN KEY(class_id) REFERENCES classes(id),
        FOREIGN KEY(teacher_id) REFERENCES teachers(id)
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS timetable (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        class_id INTEGER,
        weekday INTEGER, -- 0..4 (Mon-Fri)
        period INTEGER,  -- 0..N
        subject_id INTEGER,
        teacher_id INTEGER,
        UNIQUE(class_id, weekday, period)
    )
    ''')
    conn.commit()
    return conn

# -------------------------
# Data access
# -------------------------
class DB:
    def __init__(self):
        self.conn = init_db()

    def add_teacher(self, name):
        c = self.conn.cursor()
        c.execute("INSERT OR IGNORE INTO teachers (name) VALUES (?)", (name,))
        self.conn.commit()
        return c.lastrowid

    def list_teachers(self):
        c = self.conn.cursor()
        c.execute("SELECT id, name FROM teachers ORDER BY name")
        return c.fetchall()

    def add_class(self, name, periods_per_day=6):
        c = self.conn.cursor()
        c.execute("INSERT OR IGNORE INTO classes (name, periods_per_day) VALUES (?,?)", (name, periods_per_day))
        self.conn.commit()
        return c.lastrowid

    def list_classes(self):
        c = self.conn.cursor()
        c.execute("SELECT id, name, periods_per_day FROM classes ORDER BY name")
        return c.fetchall()

    def add_subject(self, name, class_id, teacher_id, weekly_hours=4):
        c = self.conn.cursor()
        c.execute("""
        INSERT INTO subjects (name, class_id, teacher_id, weekly_hours)
        VALUES (?,?,?,?)
        """, (name, class_id, teacher_id, weekly_hours))
        self.conn.commit()
        return c.lastrowid

    def list_subjects_for_class(self, class_id):
        c = self.conn.cursor()
        c.execute("""
        SELECT s.id, s.name, s.weekly_hours, t.id, t.name
        FROM subjects s LEFT JOIN teachers t ON s.teacher_id = t.id
        WHERE s.class_id = ?
        """, (class_id,))
        return c.fetchall()

    def clear_timetable_for_class(self, class_id):
        c = self.conn.cursor()
        c.execute("DELETE FROM timetable WHERE class_id = ?", (class_id,))
        self.conn.commit()

    def set_timetable_entry(self, class_id, weekday, period, subject_id, teacher_id):
        c = self.conn.cursor()
        c.execute("""
        INSERT OR REPLACE INTO timetable (class_id, weekday, period, subject_id, teacher_id)
        VALUES (?,?,?,?,?)
        """, (None, None, None, None, None))  # placeholder to avoid syntax highlighting
        # Do actual
        c.execute("""
        INSERT OR REPLACE INTO timetable (class_id, weekday, period, subject_id, teacher_id)
        VALUES (?,?,?,?,?)
        """, (class_id, weekday, period, subject_id, teacher_id))
        self.conn.commit()

    def save_timetable_bulk(self, class_id, assignments):
        """
        assignments: list of tuples (weekday, period, subject_id, teacher_id)
        """
        self.clear_timetable_for_class(class_id)
        c = self.conn.cursor()
        for weekday, period, subject_id, teacher_id in assignments:
            c.execute("""
            INSERT INTO timetable (class_id, weekday, period, subject_id, teacher_id)
            VALUES (?,?,?,?)
            """, (class_id, weekday, period, subject_id, teacher_id))
        self.conn.commit()

    def get_timetable_for_class(self, class_id):
        c = self.conn.cursor()
        c.execute("""
        SELECT weekday, period, subject_id, teacher_id FROM timetable
        WHERE class_id = ?
        """, (class_id,))
        return c.fetchall()

    def list_teachers_map(self):
        return {tid: name for tid, name in self.list_teachers()}

    def list_classes_map(self):
        return {cid: (name, periods) for cid, name, periods in self.list_classes()}


# -------------------------
# Scheduling algorithm (simple greedy)
# -------------------------
def generate_timetable_for_class(db: DB, class_id):
    """
    Returns a list of (weekday, period, subject_id, teacher_id)
    Weekdays 0..4, periods 0..(periods_per_day-1)
    """
    classes = db.list_classes()
    period_count = None
    for cid, name, periods in classes:
        if cid == class_id:
            period_count = periods
            break
    if period_count is None:
        raise ValueError("Class not found")

    # Fetch subjects and requested weekly hours
    subjects = db.list_subjects_for_class(class_id)
    # subjects entries: (s.id, s.name, s.weekly_hours, t.id, t.name)
    # expand into slots
    slots_needed = []
    for s in subjects:
        sid, sname, weekly_hours, tid, tname = s
        for i in range(max(1, int(weekly_hours))):
            slots_needed.append((sid, tid))
    # schedule structure: week has 5 days
    WEEKDAYS = 5
    total_slots = WEEKDAYS * period_count
    if len(slots_needed) > total_slots:
        # can't fit all hours; we'll schedule up to capacity
        slots_needed = slots_needed[:total_slots]

    # initialize empty timetable matrix with None entries
    timetable = [[None for _ in range(period_count)] for __ in range(WEEKDAYS)]
    # track teacher occupancy: teacher_busy[(teacher_id, weekday, period)] -> bool
    teacher_busy = {}

    # simple greedy: iterate over slots row-major and assign next subject whose teacher is free
    idx = 0
    for day in range(WEEKDAYS):
        for per in range(period_count):
            assigned = False
            # try several times to find not-yet-assigned subject where teacher is free
            attempts = 0
            while attempts < len(slots_needed):
                sid, tid = slots_needed[idx % len(slots_needed)]
                # check teacher free
                if tid is None or not teacher_busy.get((tid, day, per), False):
                    # assign
                    timetable[day][per] = (sid, tid)
                    # remove that slot (consume)
                    slots_needed.pop(idx % len(slots_needed))
                    teacher_busy[(tid, day, per)] = True
                    assigned = True
                    # keep idx at 0 to pick next from start
                    idx = 0
                    break
                else:
                    idx += 1
                    attempts += 1
            if not assigned:
                # leave empty
                pass
            if not slots_needed:
                break
        if not slots_needed:
            break

    # convert to list of assignments
    assignments = []
    for d in range(WEEKDAYS):
        for p in range(period_count):
            entry = timetable[d][p]
            if entry:
                sid, tid = entry
                assignments.append((d, p, sid, tid))
    return assignments

# -------------------------
# Export helpers
# -------------------------
def export_timetable_csv(db: DB, class_id, filename):
    classes_map = db.list_classes_map()
    teachers_map = db.list_teachers_map()
    cname, periods = classes_map[class_id]
    header = ["weekday", "period", "subject_id", "teacher_id"]
    rows = []
    tt = db.get_timetable_for_class(class_id)
    for weekday, period, subject_id, teacher_id in tt:
        rows.append([weekday, period, subject_id, teacher_id])
    with open(filename, "w", newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["class", cname, "periods_per_day", periods])
        writer.writerow(header)
        writer.writerows(rows)

def export_timetable_xlsx(db: DB, class_id, filename):
    if not HAS_XLSX:
        raise RuntimeError("openpyxl not installed")
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    classes_map = db.list_classes_map()
    teachers_map = db.list_teachers_map()
    cname, periods = classes_map[class_id]
    ws.append(["Class", cname, "Periods per day", periods])
    ws.append(["Weekday", "Period", "Subject ID", "Teacher ID"])
    tt = db.get_timetable_for_class(class_id)
    for weekday, period, subject_id, teacher_id in tt:
        ws.append([weekday, period, subject_id, teacher_id])
    wb.save(filename)

def export_timetable_pdf(db: DB, class_id, filename):
    if not HAS_PDF:
        raise RuntimeError("reportlab not installed")
    c = pdfcanvas.Canvas(filename, pagesize=A4)
    width, height = A4
    classes_map = db.list_classes_map()
    teachers_map = db.list_teachers_map()
    cname, periods = classes_map[class_id]
    c.setFont("Helvetica-Bold", 14)
    c.drawString(40, height - 40, f"Horário: {cname}")
    c.setFont("Helvetica", 10)
    y = height - 70
    # header row
    header = ["Periodo\\Dia"] + ["Seg", "Ter", "Qua", "Qui", "Sex"]
    col_w = (width - 80) / (len(header))
    for i, h in enumerate(header):
        c.drawString(40 + i * col_w, y, str(h))
    y -= 20
    # build matrix
    WEEKDAYS = 5
    for p in range(periods):
        c.drawString(40, y, f"P{p+1}")
        for d in range(WEEKDAYS):
            # find subject
            subj = ""
            for wd, per, sid, tid in db.get_timetable_for_class(class_id):
                if wd == d and per == p:
                    subj = f"S{sid} T{tid}"
                    break
            c.drawString(40 + (d+1)*col_w, y, subj)
        y -= 18
        if y < 80:
            c.showPage()
            y = height - 60
    c.save()

# -------------------------
# GUI
# -------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Gerenciador de Horários - Darcio Ramires de Lima")
        self.geometry("900x600")
        self.db = DB()
        self.create_widgets()

    def create_widgets(self):
        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True)

        # Teachers tab
        self.frame_teachers = ttk.Frame(nb)
        nb.add(self.frame_teachers, text="Professores")
        self.build_teachers_tab(self.frame_teachers)

        # Classes tab
        self.frame_classes = ttk.Frame(nb)
        nb.add(self.frame_classes, text="Turmas")
        self.build_classes_tab(self.frame_classes)

        # Subjects tab
        self.frame_subjects = ttk.Frame(nb)
        nb.add(self.frame_subjects, text="Disciplinas")
        self.build_subjects_tab(self.frame_subjects)

        # Timetable tab
        self.frame_tt = ttk.Frame(nb)
        nb.add(self.frame_tt, text="Gerar Horário / Exportar")
        self.build_timetable_tab(self.frame_tt)

    # Teachers tab
    def build_teachers_tab(self, parent):
        frm = parent
        top = ttk.Frame(frm)
        top.pack(fill=tk.X, padx=6, pady=6)
        ttk.Label(top, text="Nome do professor:").pack(side=tk.LEFT)
        self.teacher_name_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.teacher_name_var, width=40).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Adicionar", command=self.add_teacher).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Atualizar lista", command=self.refresh_teachers).pack(side=tk.LEFT, padx=6)

        self.tree_teachers = ttk.Treeview(frm, columns=("id", "name"), show="headings")
        self.tree_teachers.heading("id", text="ID")
        self.tree_teachers.heading("name", text="Nome")
        self.tree_teachers.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.refresh_teachers()

    def add_teacher(self):
        name = self.teacher_name_var.get().strip()
        if not name:
            messagebox.showwarning("Atenção", "Nome vazio")
            return
        self.db.add_teacher(name)
        self.teacher_name_var.set("")
        self.refresh_teachers()

    def refresh_teachers(self):
        for i in self.tree_teachers.get_children():
            self.tree_teachers.delete(i)
        for tid, name in self.db.list_teachers():
            self.tree_teachers.insert("", "end", values=(tid, name))

    # Classes tab
    def build_classes_tab(self, parent):
        frm = parent
        top = ttk.Frame(frm)
        top.pack(fill=tk.X, padx=6, pady=6)
        ttk.Label(top, text="Nome da turma:").pack(side=tk.LEFT)
        self.class_name_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.class_name_var, width=30).pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Períodos/dia:").pack(side=tk.LEFT)
        self.class_periods_var = tk.IntVar(value=6)
        ttk.Spinbox(top, from_=4, to=12, textvariable=self.class_periods_var, width=4).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Adicionar", command=self.add_class).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Atualizar lista", command=self.refresh_classes).pack(side=tk.LEFT, padx=6)

        self.tree_classes = ttk.Treeview(frm, columns=("id", "name", "periods"), show="headings")
        self.tree_classes.heading("id", text="ID")
        self.tree_classes.heading("name", text="Nome")
        self.tree_classes.heading("periods", text="Períodos/Dia")
        self.tree_classes.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.refresh_classes()

    def add_class(self):
        name = self.class_name_var.get().strip()
        periods = int(self.class_periods_var.get())
        if not name:
            messagebox.showwarning("Atenção", "Nome vazio")
            return
        self.db.add_class(name, periods)
        self.class_name_var.set("")
        self.refresh_classes()

    def refresh_classes(self):
        for i in self.tree_classes.get_children():
            self.tree_classes.delete(i)
        for cid, name, periods in self.db.list_classes():
            self.tree_classes.insert("", "end", values=(cid, name, periods))

    # Subjects tab
    def build_subjects_tab(self, parent):
        frm = parent
        top = ttk.Frame(frm)
        top.pack(fill=tk.X, padx=6, pady=6)

        # selectors
        ttk.Label(top, text="Turma:").pack(side=tk.LEFT)
        self.subject_class_var = tk.IntVar()
        self.combo_subject_class = ttk.Combobox(top, state="readonly")
        self.combo_subject_class.pack(side=tk.LEFT, padx=6)
        ttk.Label(top, text="Professor:").pack(side=tk.LEFT)
        self.subject_teacher_var = tk.IntVar()
        self.combo_subject_teacher = ttk.Combobox(top, state="readonly")
        self.combo_subject_teacher.pack(side=tk.LEFT, padx=6)

        ttk.Button(top, text="Atualizar listas", command=self.refresh_subject_selects).pack(side=tk.LEFT, padx=6)

        mid = ttk.Frame(frm)
        mid.pack(fill=tk.X, padx=6, pady=6)
        ttk.Label(mid, text="Nome disciplina:").pack(side=tk.LEFT)
        self.subject_name_var = tk.StringVar()
        ttk.Entry(mid, textvariable=self.subject_name_var, width=30).pack(side=tk.LEFT, padx=6)
        ttk.Label(mid, text="Horas semanais:").pack(side=tk.LEFT)
        self.subject_hours_var = tk.IntVar(value=4)
        ttk.Spinbox(mid, from_=1, to=20, textvariable=self.subject_hours_var, width=4).pack(side=tk.LEFT, padx=6)
        ttk.Button(mid, text="Adicionar disciplina", command=self.add_subject).pack(side=tk.LEFT, padx=6)

        self.tree_subjects = ttk.Treeview(frm, columns=("id", "name", "hours", "teacher"), show="headings")
        for h in ("id", "name", "hours", "teacher"):
            self.tree_subjects.heading(h, text=h.capitalize())
        self.tree_subjects.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.refresh_subject_selects()

    def refresh_subject_selects(self):
        # populate class combobox
        classes = self.db.list_classes()
        class_values = [f"{cid}:{name}" for cid, name, p in classes]
        self.combo_subject_class['values'] = class_values
        if class_values:
            self.combo_subject_class.current(0)
        # populate teachers
        teachers = self.db.list_teachers()
        teacher_values = [f"{tid}:{name}" for tid, name in teachers]
        self.combo_subject_teacher['values'] = teacher_values
        if teacher_values:
            self.combo_subject_teacher.current(0)
        self.refresh_subjects_table()

    def add_subject(self):
        name = self.subject_name_var.get().strip()
        hours = int(self.subject_hours_var.get())
        # parse selected class and teacher
        cl = self.combo_subject_class.get()
        te = self.combo_subject_teacher.get()
        if not cl or ":" not in cl:
            messagebox.showwarning("Atenção", "Selecione uma turma")
            return
        if not te or ":" not in te:
            messagebox.showwarning("Atenção", "Selecione um professor")
            return
        class_id = int(cl.split(":")[0])
        teacher_id = int(te.split(":")[0])
        self.db.add_subject(name, class_id, teacher_id, hours)
        self.subject_name_var.set("")
        self.refresh_subjects_table()

    def refresh_subjects_table(self):
        for i in self.tree_subjects.get_children():
            self.tree_subjects.delete(i)
        # try to list subjects for selected class
        sel = self.combo_subject_class.get()
        if sel and ":" in sel:
            class_id = int(sel.split(":")[0])
            for s in self.db.list_subjects_for_class(class_id):
                sid, sname, hours, tid, tname = s
                self.tree_subjects.insert("", "end", values=(sid, sname, hours, tname or ""))

    # Timetable tab
    def build_timetable_tab(self, parent):
        frm = parent
        top = ttk.Frame(frm)
        top.pack(fill=tk.X, padx=6, pady=6)
        ttk.Label(top, text="Turma:").pack(side=tk.LEFT)
        self.tt_class_combo = ttk.Combobox(top, state="readonly")
        self.tt_class_combo.pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Atualizar", command=self.refresh_tt_classes).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Gerar Horário", command=self.generate_timetable_clicked).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Exportar CSV", command=self.export_csv_clicked).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Exportar XLSX", command=self.export_xlsx_clicked).pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="Exportar PDF", command=self.export_pdf_clicked).pack(side=tk.LEFT, padx=6)

        self.tt_tree = ttk.Treeview(frm, columns=("weekday", "period", "subject_id", "teacher_id"), show="headings")
        for h in ("weekday", "period", "subject_id", "teacher_id"):
            self.tt_tree.heading(h, text=h.capitalize())
        self.tt_tree.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.refresh_tt_classes()

    def refresh_tt_classes(self):
        classes = self.db.list_classes()
        cv = [f"{cid}:{name}" for cid, name, p in classes]
        self.tt_class_combo['values'] = cv
        if cv:
            self.tt_class_combo.current(0)
        self.refresh_tt_table()

    def refresh_tt_table(self):
        for i in self.tt_tree.get_children():
            self.tt_tree.delete(i)
        sel = self.tt_class_combo.get()
        if not sel or ":" not in sel:
            return
        class_id = int(sel.split(":")[0])
        for weekday, period, subject_id, teacher_id in self.db.get_timetable_for_class(class_id):
            self.tt_tree.insert("", "end", values=(weekday, period, subject_id, teacher_id))

    def generate_timetable_clicked(self):
        sel = self.tt_class_combo.get()
        if not sel or ":" not in sel:
            messagebox.showwarning("Atenção", "Selecione uma turma")
            return
        class_id = int(sel.split(":")[0])
        assignments = generate_timetable_for_class(self.db, class_id)
        # save to db
        self.db.save_timetable_bulk(class_id, assignments)
        messagebox.showinfo("Pronto", f"Gerado {len(assignments)} entradas.")
        self.refresh_tt_table()

    def export_csv_clicked(self):
        sel = self.tt_class_combo.get()
        if not sel or ":" not in sel:
            messagebox.showwarning("Atenção", "Selecione uma turma")
            return
        class_id = int(sel.split(":")[0])
        fname = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV","*.csv")])
        if not fname:
            return
        export_timetable_csv(self.db, class_id, fname)
        messagebox.showinfo("Exportado", f"Exportado para {fname}")

    def export_xlsx_clicked(self):
        if not HAS_XLSX:
            messagebox.showwarning("Dependência", "openpyxl não está instalado. Rode: pip install openpyxl")
            return
        sel = self.tt_class_combo.get()
        if not sel or ":" not in sel:
            messagebox.showwarning("Atenção", "Selecione uma turma")
            return
        class_id = int(sel.split(":")[0])
        fname = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel","*.xlsx")])
        if not fname:
            return
        export_timetable_xlsx(self.db, class_id, fname)
        messagebox.showinfo("Exportado", f"Exportado para {fname}")

    def export_pdf_clicked(self):
        if not HAS_PDF:
            messagebox.showwarning("Dependência", "reportlab não está instalado. Rode: pip install reportlab")
            return
        sel = self.tt_class_combo.get()
        if not sel or ":" not in sel:
            messagebox.showwarning("Atenção", "Selecione uma turma")
            return
        class_id = int(sel.split(":")[0])
        fname = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF","*.pdf")])
        if not fname:
            return
        export_timetable_pdf(self.db, class_id, fname)
        messagebox.showinfo("Exportado", f"Exportado para {fname}")

# -------------------------
# Main
# -------------------------
def main():
    app = App()
    app.mainloop()

if __name__ == "__main__":
    main()
