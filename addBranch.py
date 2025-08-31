import tkinter as tk
from tkinter import ttk, messagebox
import pyodbc
from datetime import datetime

# ===== إعدادات الاتصال بـ SQL Server =====
DB_CONFIG = {
    "server": "DESKTOP-U7C4QKT\\SQLEXPRESS",  # عدل السيرفر هنا
    "database": "shop",                       # اسم الداتابيز
    "username": "sa",                         # يوزر
    "password": "010",                        # باسورد
}

def get_connection():
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"UID={DB_CONFIG['username']};"
        f"PWD={DB_CONFIG['password']}"
    )
    return pyodbc.connect(conn_str)

def run(master):
    class BranchManager:
        def __init__(self, root):
            self.root = root
            self.root.title("إدارة الفروع")
            self.root.geometry("800x600")

            self.conn = get_connection()
            self.cursor = self.conn.cursor()
            self.create_table()

            self.canvas = tk.Canvas(root)
            self.scrollable_frame = tk.Frame(self.canvas)
            self.scrollbar = ttk.Scrollbar(root, orient="vertical", command=self.canvas.yview)
            self.canvas.configure(yscrollcommand=self.scrollbar.set)

            self.canvas.pack(side="left", fill="both", expand=True)
            self.scrollbar.pack(side="right", fill="y")

            self.canvas_window = self.canvas.create_window((0,0), window=self.scrollable_frame, anchor="nw")
            self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))

            self.entries = {}
            self.setup_form()
            self.load_branches()
            self.bind_mouse_wheel()

        def create_table(self):
            self.cursor.execute("""
                IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Branches_New' AND xtype='U')
                CREATE TABLE Branches_New (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    name NVARCHAR(255) NOT NULL,
                    address NVARCHAR(255),
                    phone NVARCHAR(50),
                    created_at DATETIME DEFAULT GETDATE()
                )
            """)
            self.conn.commit()

        def setup_form(self):
            form_frame = tk.Frame(self.scrollable_frame, pady=10)
            form_frame.pack(fill="x")

            tk.Label(form_frame, text="اسم الفرع:").grid(row=0, column=0, padx=5, pady=5, sticky="w")
            self.entries["name"] = tk.Entry(form_frame, width=40)
            self.entries["name"].grid(row=0, column=1, padx=5, pady=5)

            tk.Label(form_frame, text="العنوان:").grid(row=1, column=0, padx=5, pady=5, sticky="w")
            self.entries["address"] = tk.Entry(form_frame, width=40)
            self.entries["address"].grid(row=1, column=1, padx=5, pady=5)

            tk.Label(form_frame, text="رقم الهاتف:").grid(row=2, column=0, padx=5, pady=5, sticky="w")
            self.entries["phone"] = tk.Entry(form_frame, width=40)
            self.entries["phone"].grid(row=2, column=1, padx=5, pady=5)

            save_btn = tk.Button(form_frame, text="💾 حفظ الفرع", command=self.save_branch, bg="green", fg="white")
            save_btn.grid(row=3, column=0, columnspan=2, pady=10)

        def save_branch(self):
            name = self.entries["name"].get().strip()
            address = self.entries["address"].get().strip()
            phone = self.entries["phone"].get().strip()

            if not name:
                messagebox.showwarning("خطأ", "يجب إدخال اسم الفرع")
                return

            self.cursor.execute(
                "INSERT INTO Branches_New (name, address, phone) VALUES (?, ?, ?)",
                (name, address, phone)
            )
            self.conn.commit()
            messagebox.showinfo("تم", "تم إضافة الفرع بنجاح")

            self.entries["name"].delete(0, tk.END)
            self.entries["address"].delete(0, tk.END)
            self.entries["phone"].delete(0, tk.END)

            self.load_branches()

        def load_branches(self):
            # إزالة العناصر القديمة ما عدا الفورم
            for widget in self.scrollable_frame.winfo_children()[1:]:
                widget.destroy()

            self.cursor.execute(
                "SELECT id, name, address, phone, created_at FROM Branches_New ORDER BY id DESC"
            )
            rows = self.cursor.fetchall()

            for row in rows:
                frame = tk.Frame(self.scrollable_frame, bd=1, relief="solid", pady=5, padx=5)
                frame.pack(fill="x", pady=2, padx=5)

                tk.Label(frame, text=f"الفرع: {row[1]}", font=("Arial", 12, "bold")).pack(anchor="w")
                tk.Label(frame, text=f"العنوان: {row[2] if row[2] else '-'}").pack(anchor="w")
                tk.Label(frame, text=f"الهاتف: {row[3] if row[3] else '-'}").pack(anchor="w")
                tk.Label(frame, text=f"تاريخ الإضافة: {row[4]}").pack(anchor="w")

                # زرار الحذف
                delete_btn = tk.Button(frame, text="🗑️ حذف", bg="red", fg="white", 
                                       command=lambda bid=row[0]: self.delete_branch(bid))
                delete_btn.pack(anchor="e", pady=5)

        def delete_branch(self, branch_id):
            confirm = messagebox.askyesno("تأكيد الحذف", "هل أنت متأكد من حذف هذا الفرع؟")
            if confirm:
                self.cursor.execute("DELETE FROM Branches_New WHERE id=?", (branch_id,))
                self.conn.commit()
                messagebox.showinfo("تم", "تم حذف الفرع بنجاح")
                self.load_branches()

        def bind_mouse_wheel(self):
            self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
            self.scrollable_frame.bind("<MouseWheel>", self.on_mouse_wheel)
            for child in self.scrollable_frame.winfo_children():
                self.bind_mouse_wheel_to_child(child)

        def bind_mouse_wheel_to_child(self, widget):
            widget.bind("<MouseWheel>", self.on_mouse_wheel)
            for child in widget.winfo_children():
                self.bind_mouse_wheel_to_child(child)

        def on_mouse_wheel(self, event):
            self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    # إنشاء نافذة فرعية Toplevel
    root = tk.Toplevel(master)
    app = BranchManager(root)
