import tkinter as tk
from tkinter import messagebox
import pyodbc

# ---------------------------
# إعدادات الاتصال بـ SQL Server
# ---------------------------
DB_CONFIG = {
    "server": "DESKTOP-U7C4QKT\\SQLEXPRESS",
    "database": "shop",
    "username": "sa",
    "password": "010",
}

def get_connection():
    return pyodbc.connect(
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"UID={DB_CONFIG['username']};"
        f"PWD={DB_CONFIG['password']}"
    )

# ---------------------------
# إنشاء الجداول إذا لم تكن موجودة
# ---------------------------
def create_tables_if_not_exists():
    conn = get_connection()
    cursor = conn.cursor()

    # جدول المنتجات
    cursor.execute("""
    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Products_Main' AND xtype='U')
    CREATE TABLE Products_Main (
        id INT IDENTITY(1,1) PRIMARY KEY,
        name NVARCHAR(255),
        category_name NVARCHAR(255),
        price FLOAT DEFAULT 0,
        last_entered_price FLOAT DEFAULT 0,
        stock INT DEFAULT 0,
        updated_at DATETIME DEFAULT GETDATE(),
        deleted BIT DEFAULT 0,
        display_order INT DEFAULT 0
    )
    """)

    # جدول الحركات
    cursor.execute("""
    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Transactions_Log' AND xtype='U')
    CREATE TABLE Transactions_Log (
        id INT IDENTITY(1,1) PRIMARY KEY,
        product_id INT,
        product_name NVARCHAR(255),
        branch_name NVARCHAR(255),
        transaction_type NVARCHAR(50),
        quantity INT,
        price FLOAT,
        old_price FLOAT,
        new_price FLOAT,
        date NVARCHAR(50)
    )
    """)

    # جدول الفروع
    cursor.execute("""
    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Branches_New' AND xtype='U')
    CREATE TABLE Branches_New (
        id INT IDENTITY(1,1) PRIMARY KEY,
        name NVARCHAR(255),
        address NVARCHAR(255),
        phone NVARCHAR(50),
        created_at DATETIME DEFAULT GETDATE()
    )
    """)

    conn.commit()
    conn.close()
    print("✅ تم التأكد من وجود الجداول في SQL Server!")

# استدعاء إنشاء الجداول قبل فتح البرنامج
create_tables_if_not_exists()

# ---------------------------
# استيراد جميع البرامج كـ Modules
# ---------------------------
import addBranch
import addProductPrice
# import BranchWithDrawal
import CreateProductItems
import WharehouseBuyItems
import WharehouseProduct
import history_page
import withdraw_page
import withdrowTotal

# قائمة البرامج ودوالها
programs = {
    "إضافة فرع": addBranch.run,
    "إضافة سعر منتج": addProductPrice.run,
    "تقارير الفروع": history_page.run,
    "سحب الفروع": withdraw_page.run,
    "تقرير مجمع سحب الفرع":withdrowTotal.run,
    # "تقرير سحب الفروع": BranchWithDrawal.run,
    "إنشاء أصناف": CreateProductItems.run,
    "المخزن الرئيسى": WharehouseBuyItems.run,
    "منتجات المخزن": WharehouseProduct.run,
}

def run_program(prog_func):
    try:
        prog_func(root)  # تمرير نافذة Launcher
    except Exception as e:
        messagebox.showerror("خطأ", f"فشل تشغيل البرنامج\n\n{e}")

def on_enter(e):
    e.widget['bg'] = '#45a049'

def on_leave(e):
    e.widget['bg'] = '#4CAF50'

# نافذة الـ Launcher
root = tk.Tk()
root.title("📂 برنامج التشغيل السريع")
root.geometry("500x800")
root.minsize(450, 550)
root.configure(bg="#e0e0e0")

# عنوان النافذة
title_label = tk.Label(
    root,
    text="اختر البرنامج للتشغيل",
    font=("Arial", 20, "bold"),
    bg="#e0e0e0",
    fg="#333333"
)
title_label.pack(pady=20)

# إطار لتوسيط الأزرار
center_frame = tk.Frame(root, bg="#e0e0e0")
center_frame.pack(expand=True)

# أزرار البرامج
for prog_name, prog_func in programs.items():
    btn = tk.Button(
        center_frame,
        text=prog_name,
        font=("Arial", 14),
        width=30,
        height=2,
        bg="#4CAF50",
        fg="white",
        activebackground="#45a049",
        activeforeground="white",
        relief=tk.RAISED,
        bd=3,
        command=lambda f=prog_func: run_program(f)
    )
    btn.pack(pady=10)
    btn.bind("<Enter>", on_enter)
    btn.bind("<Leave>", on_leave)

# زر الخروج
exit_btn = tk.Button(
    root,
    text="🚪 خروج",
    font=("Arial", 14, "bold"),
    width=25,
    height=2,
    bg="#f44336",
    fg="white",
    activebackground="#e53935",
    activeforeground="white",
    relief=tk.RAISED,
    bd=3,
    command=root.quit
)
exit_btn.pack(pady=20)

root.mainloop()
