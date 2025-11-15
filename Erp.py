# supply_chain_erp.py
# Advanced Supply Chain Management System with Real-Time Tracking
# Python + PyQt6 + SQLite

import sys
import os
import sqlite3
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict
import csv
import json
from io import StringIO

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QTableWidget, QTableWidgetItem, QPushButton, QLabel, QLineEdit, QComboBox,
    QDateEdit, QMessageBox, QFileDialog, QSplitter, QFrame, QHeaderView,
    QDialog, QDialogButtonBox, QFormLayout, QSpinBox, QTextEdit, QTabWidget,
    QGraphicsView, QGraphicsScene, QGraphicsProxyWidget, QCheckBox, QAbstractItemView
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QTimer, QThread, pyqtSlot
from PyQt6.QtGui import QFont, QIcon, QPalette, QColor, QPainter, QPen

import qdarkstyle  # pip install qdarkstyle

# Optional: Matplotlib for charts
try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

# Optional: ReportLab for PDF (comment out if not needed)
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

# ----------------------------
# 🔹 DATABASE SETUP
# ----------------------------

DB_PATH = "supply_chain_erp.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Products
    c.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            category TEXT,
            unit_price REAL NOT NULL,
            cost_price REAL NOT NULL,
            reorder_level INTEGER DEFAULT 10,
            barcode TEXT
        )
    ''')
    
    # Warehouses
    c.execute('''
        CREATE TABLE IF NOT EXISTS warehouses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            capacity INTEGER DEFAULT 10000
        )
    ''')
    
    # Inventory (per warehouse)
    c.execute('''
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            warehouse_id INTEGER NOT NULL,
            quantity INTEGER DEFAULT 0,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(product_id) REFERENCES products(id),
            FOREIGN KEY(warehouse_id) REFERENCES warehouses(id),
            UNIQUE(product_id, warehouse_id)
        )
    ''')
    
    # Suppliers
    c.execute('''
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_person TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            lead_time_days INTEGER DEFAULT 5
        )
    ''')
    
    # Customers
    c.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_person TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            credit_limit REAL DEFAULT 10000.0
        )
    ''')
    
    # Purchase Orders
    c.execute('''
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            po_number TEXT UNIQUE NOT NULL,
            supplier_id INTEGER NOT NULL,
            order_date DATE DEFAULT CURRENT_DATE,
            expected_delivery DATE,
            status TEXT DEFAULT 'Pending', -- Pending, Confirmed, Shipped, Delivered, Cancelled
            total_amount REAL DEFAULT 0.0,
            notes TEXT,
            FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
        )
    ''')
    
    # Purchase Order Items
    c.execute('''
        CREATE TABLE IF NOT EXISTS po_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            po_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            received_quantity INTEGER DEFAULT 0,
            FOREIGN KEY(po_id) REFERENCES purchase_orders(id),
            FOREIGN KEY(product_id) REFERENCES products(id)
        )
    ''')
    
    # Sales Orders
    c.execute('''
        CREATE TABLE IF NOT EXISTS sales_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            so_number TEXT UNIQUE NOT NULL,
            customer_id INTEGER NOT NULL,
            order_date DATE DEFAULT CURRENT_DATE,
            requested_delivery DATE,
            status TEXT DEFAULT 'Pending', -- Pending, Confirmed, Picked, Shipped, Delivered, Cancelled
            total_amount REAL DEFAULT 0.0,
            notes TEXT,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    ''')
    
    # Sales Order Items
    c.execute('''
        CREATE TABLE IF NOT EXISTS so_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            so_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            shipped_quantity INTEGER DEFAULT 0,
            FOREIGN KEY(so_id) REFERENCES sales_orders(id),
            FOREIGN KEY(product_id) REFERENCES products(id)
        )
    ''')
    
    # Shipments (Tracking)
    c.execute('''
        CREATE TABLE IF NOT EXISTS shipments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking_number TEXT UNIQUE NOT NULL,
            order_type TEXT NOT NULL, -- 'PO' or 'SO'
            order_id INTEGER NOT NULL,
            carrier TEXT,
            shipped_date DATE,
            estimated_delivery DATE,
            current_status TEXT DEFAULT 'Created',
            current_location TEXT,
            notes TEXT
        )
    ''')
    
    # Shipment Status History
    c.execute('''
        CREATE TABLE IF NOT EXISTS shipment_status_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shipment_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            location TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            notes TEXT,
            FOREIGN KEY(shipment_id) REFERENCES shipments(id)
        )
    ''')
    
    # Users
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'staff' -- admin, manager, staff
        )
    ''')
    
    # Audit Logs
    c.execute('''
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT,
            action TEXT NOT NULL,
            details TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Insert default data
    c.execute("INSERT OR IGNORE INTO users (username, password, role) VALUES ('admin', 'admin123', 'admin')")
    c.execute("INSERT OR IGNORE INTO warehouses (name, location) VALUES ('Main Warehouse', 'New York, NY')")
    c.execute("INSERT OR IGNORE INTO suppliers (name, contact_person, email) VALUES ('Global Supplies Inc.', 'John Doe', 'john@global.com')")
    c.execute("INSERT OR IGNORE INTO customers (name, contact_person, email) VALUES ('Retail Corp', 'Jane Smith', 'jane@retail.com')")
    c.execute("INSERT OR IGNORE INTO products (sku, name, unit_price, cost_price) VALUES ('PROD-001', 'Widget A', 25.99, 15.50)")
    
    conn.commit()
    conn.close()

# ----------------------------
# 🔹 DATA MODELS
# ----------------------------

class Product:
    def __init__(self, id=None, sku="", name="", description="", category="", 
                 unit_price=0.0, cost_price=0.0, reorder_level=10, barcode=""):
        self.id = id
        self.sku = sku
        self.name = name
        self.description = description
        self.category = category
        self.unit_price = unit_price
        self.cost_price = cost_price
        self.reorder_level = reorder_level
        self.barcode = barcode

class Warehouse:
    def __init__(self, id=None, name="", location="", capacity=10000):
        self.id = id
        self.name = name
        self.location = location
        self.capacity = capacity

class Supplier:
    def __init__(self, id=None, name="", contact_person="", email="", phone="", 
                 address="", lead_time_days=5):
        self.id = id
        self.name = name
        self.contact_person = contact_person
        self.email = email
        self.phone = phone
        self.address = address
        self.lead_time_days = lead_time_days

class Customer:
    def __init__(self, id=None, name="", contact_person="", email="", phone="", 
                 address="", credit_limit=10000.0):
        self.id = id
        self.name = name
        self.contact_person = contact_person
        self.email = email
        self.phone = phone
        self.address = address
        self.credit_limit = credit_limit

class PurchaseOrder:
    def __init__(self, id=None, po_number="", supplier_id=None, order_date=None, 
                 expected_delivery=None, status="Pending", total_amount=0.0, notes=""):
        self.id = id
        self.po_number = po_number
        self.supplier_id = supplier_id
        self.order_date = order_date or date.today()
        self.expected_delivery = expected_delivery
        self.status = status
        self.total_amount = total_amount
        self.notes = notes

class SalesOrder:
    def __init__(self, id=None, so_number="", customer_id=None, order_date=None, 
                 requested_delivery=None, status="Pending", total_amount=0.0, notes=""):
        self.id = id
        self.so_number = so_number
        self.customer_id = customer_id
        self.order_date = order_date or date.today()
        self.requested_delivery = requested_delivery
        self.status = status
        self.total_amount = total_amount
        self.notes = notes

class Shipment:
    def __init__(self, id=None, tracking_number="", order_type="", order_id=None, 
                 carrier="", shipped_date=None, estimated_delivery=None, 
                 current_status="Created", current_location="", notes=""):
        self.id = id
        self.tracking_number = tracking_number
        self.order_type = order_type  # 'PO' or 'SO'
        self.order_id = order_id
        self.carrier = carrier
        self.shipped_date = shipped_date
        self.estimated_delivery = estimated_delivery
        self.current_status = current_status
        self.current_location = current_location
        self.notes = notes

# ----------------------------
# 🔹 DATABASE MANAGER
# ----------------------------

class DatabaseManager:
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
    
    def get_connection(self):
        return sqlite3.connect(self.db_path)
    
    def log_action(self, user: str, action: str, details: str = ""):
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("INSERT INTO audit_logs (user, action, details) VALUES (?, ?, ?)",
                     (user, action, details))
    
    # --- Products ---
    def add_product(self, product: Product) -> bool:
        try:
            with self.get_connection() as conn:
                c = conn.cursor()
                c.execute('''
                    INSERT INTO products (sku, name, description, category, unit_price, cost_price, reorder_level, barcode)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (product.sku, product.name, product.description, product.category,
                      product.unit_price, product.cost_price, product.reorder_level, product.barcode))
                return True
        except sqlite3.IntegrityError as e:
            if "UNIQUE constraint failed" in str(e):
                raise ValueError("SKU already exists")
            raise e
    
    def get_all_products(self) -> List[Product]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM products ORDER BY name")
            rows = c.fetchall()
            return [Product(*row) for row in rows]
    
    def update_product(self, product: Product) -> bool:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                UPDATE products SET sku=?, name=?, description=?, category=?, unit_price=?, cost_price=?, reorder_level=?, barcode=?
                WHERE id=?
            ''', (product.sku, product.name, product.description, product.category,
                  product.unit_price, product.cost_price, product.reorder_level, product.barcode, product.id))
            return c.rowcount > 0
    
    def delete_product(self, product_id: int) -> bool:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("DELETE FROM inventory WHERE product_id=?", (product_id,))
            c.execute("DELETE FROM po_items WHERE product_id=?", (product_id,))
            c.execute("DELETE FROM so_items WHERE product_id=?", (product_id,))
            c.execute("DELETE FROM products WHERE id=?", (product_id,))
            return c.rowcount > 0
    
    # --- Warehouses ---
    def add_warehouse(self, warehouse: Warehouse) -> bool:
        try:
            with self.get_connection() as conn:
                c = conn.cursor()
                c.execute('''
                    INSERT INTO warehouses (name, location, capacity)
                    VALUES (?, ?, ?)
                ''', (warehouse.name, warehouse.location, warehouse.capacity))
                return True
        except sqlite3.IntegrityError as e:
            raise e
    
    def get_all_warehouses(self) -> List[Warehouse]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM warehouses ORDER BY name")
            rows = c.fetchall()
            return [Warehouse(*row) for row in rows]
    
    # --- Inventory ---
    def get_inventory(self) -> List[Dict]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT i.id, p.sku, p.name, w.name as warehouse, i.quantity, p.reorder_level
                FROM inventory i
                JOIN products p ON i.product_id = p.id
                JOIN warehouses w ON i.warehouse_id = w.id
                ORDER BY w.name, p.name
            ''')
            rows = c.fetchall()
            return [
                {
                    "id": row[0],
                    "sku": row[1],
                    "product": row[2],
                    "warehouse": row[3],
                    "quantity": row[4],
                    "reorder_level": row[5]
                }
                for row in rows
            ]
    
    def adjust_inventory(self, product_id: int, warehouse_id: int, quantity_change: int) -> bool:
        with self.get_connection() as conn:
            c = conn.cursor()
            # Check if inventory record exists
            c.execute("SELECT quantity FROM inventory WHERE product_id=? AND warehouse_id=?", 
                     (product_id, warehouse_id))
            row = c.fetchone()
            
            if row:
                new_quantity = row[0] + quantity_change
                if new_quantity < 0:
                    return False
                c.execute("UPDATE inventory SET quantity=?, last_updated=CURRENT_TIMESTAMP WHERE product_id=? AND warehouse_id=?",
                         (new_quantity, product_id, warehouse_id))
            else:
                if quantity_change < 0:
                    return False
                c.execute("INSERT INTO inventory (product_id, warehouse_id, quantity) VALUES (?, ?, ?)",
                         (product_id, warehouse_id, quantity_change))
            return True
    
    def get_low_stock_products(self) -> List[Dict]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT p.sku, p.name, i.quantity, p.reorder_level
                FROM inventory i
                JOIN products p ON i.product_id = p.id
                WHERE i.quantity <= p.reorder_level
                ORDER BY i.quantity
            ''')
            rows = c.fetchall()
            return [
                {
                    "sku": row[0],
                    "product": row[1],
                    "quantity": row[2],
                    "reorder_level": row[3]
                }
                for row in rows
            ]
    
    # --- Suppliers ---
    def add_supplier(self, supplier: Supplier) -> bool:
        try:
            with self.get_connection() as conn:
                c = conn.cursor()
                c.execute('''
                    INSERT INTO suppliers (name, contact_person, email, phone, address, lead_time_days)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (supplier.name, supplier.contact_person, supplier.email,
                      supplier.phone, supplier.address, supplier.lead_time_days))
                return True
        except sqlite3.IntegrityError as e:
            raise e
    
    def get_all_suppliers(self) -> List[Supplier]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM suppliers ORDER BY name")
            rows = c.fetchall()
            return [Supplier(*row) for row in rows]
    
    # --- Customers ---
    def add_customer(self, customer: Customer) -> bool:
        try:
            with self.get_connection() as conn:
                c = conn.cursor()
                c.execute('''
                    INSERT INTO customers (name, contact_person, email, phone, address, credit_limit)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (customer.name, customer.contact_person, customer.email,
                      customer.phone, customer.address, customer.credit_limit))
                return True
        except sqlite3.IntegrityError as e:
            raise e
    
    def get_all_customers(self) -> List[Customer]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM customers ORDER BY name")
            rows = c.fetchall()
            return [Customer(*row) for row in rows]
    
    # --- Purchase Orders ---
    def create_po(self, po: PurchaseOrder, items: List[Dict]) -> bool:
        try:
            with self.get_connection() as conn:
                c = conn.cursor()
                # Insert PO
                c.execute('''
                    INSERT INTO purchase_orders (po_number, supplier_id, order_date, expected_delivery, status, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (po.po_number, po.supplier_id, po.order_date.isoformat(),
                      po.expected_delivery.isoformat() if po.expected_delivery else None,
                      po.status, po.notes))
                po_id = c.lastrowid
                
                # Insert items
                total = 0.0
                for item in items:
                    c.execute('''
                        INSERT INTO po_items (po_id, product_id, quantity, unit_price)
                        VALUES (?, ?, ?, ?)
                    ''', (po_id, item["product_id"], item["quantity"], item["unit_price"]))
                    total += item["quantity"] * item["unit_price"]
                
                # Update total
                c.execute("UPDATE purchase_orders SET total_amount=? WHERE id=?", (total, po_id))
                return True
        except sqlite3.IntegrityError as e:
            if "UNIQUE constraint failed" in str(e):
                raise ValueError("PO Number already exists")
            raise e
    
    def get_all_pos(self) -> List[Dict]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT po.id, po.po_number, s.name as supplier, po.order_date, po.expected_delivery, 
                       po.status, po.total_amount
                FROM purchase_orders po
                JOIN suppliers s ON po.supplier_id = s.id
                ORDER BY po.order_date DESC
            ''')
            rows = c.fetchall()
            return [
                {
                    "id": row[0],
                    "po_number": row[1],
                    "supplier": row[2],
                    "order_date": row[3],
                    "expected_delivery": row[4],
                    "status": row[5],
                    "total_amount": row[6]
                }
                for row in rows
            ]
    
    def receive_po_items(self, po_id: int, items_received: List[Dict]) -> bool:
        with self.get_connection() as conn:
            c = conn.cursor()
            for item in items_received:
                c.execute('''
                    UPDATE po_items 
                    SET received_quantity = received_quantity + ?
                    WHERE po_id = ? AND product_id = ?
                ''', (item["quantity"], po_id, item["product_id"]))
                
                # Adjust inventory
                c.execute("SELECT warehouse_id FROM warehouses LIMIT 1")
                warehouse_id = c.fetchone()[0]
                self.adjust_inventory(item["product_id"], warehouse_id, item["quantity"])
            
            # Check if PO is fully received
            c.execute('''
                SELECT SUM(quantity), SUM(received_quantity) 
                FROM po_items 
                WHERE po_id = ?
            ''', (po_id,))
            total_qty, received_qty = c.fetchone()
            if received_qty >= total_qty:
                c.execute("UPDATE purchase_orders SET status='Delivered' WHERE id=?", (po_id,))
            else:
                c.execute("UPDATE purchase_orders SET status='Partially Received' WHERE id=?", (po_id,))
            return True
    
    # --- Sales Orders ---
    def create_so(self, so: SalesOrder, items: List[Dict]) -> bool:
        try:
            with self.get_connection() as conn:
                c = conn.cursor()
                # Insert SO
                c.execute('''
                    INSERT INTO sales_orders (so_number, customer_id, order_date, requested_delivery, status, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (so.so_number, so.customer_id, so.order_date.isoformat(),
                      so.requested_delivery.isoformat() if so.requested_delivery else None,
                      so.status, so.notes))
                so_id = c.lastrowid
                
                # Insert items
                total = 0.0
                for item in items:
                    c.execute('''
                        INSERT INTO so_items (so_id, product_id, quantity, unit_price)
                        VALUES (?, ?, ?, ?)
                    ''', (so_id, item["product_id"], item["quantity"], item["unit_price"]))
                    total += item["quantity"] * item["unit_price"]
                
                # Update total
                c.execute("UPDATE sales_orders SET total_amount=? WHERE id=?", (total, so_id))
                return True
        except sqlite3.IntegrityError as e:
            if "UNIQUE constraint failed" in str(e):
                raise ValueError("SO Number already exists")
            raise e
    
    def get_all_sos(self) -> List[Dict]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT so.id, so.so_number, c.name as customer, so.order_date, so.requested_delivery, 
                       so.status, so.total_amount
                FROM sales_orders so
                JOIN customers c ON so.customer_id = c.id
                ORDER BY so.order_date DESC
            ''')
            rows = c.fetchall()
            return [
                {
                    "id": row[0],
                    "so_number": row[1],
                    "customer": row[2],
                    "order_date": row[3],
                    "requested_delivery": row[4],
                    "status": row[5],
                    "total_amount": row[6]
                }
                for row in rows
            ]
    
    def ship_so_items(self, so_id: int, items_shipped: List[Dict]) -> bool:
        with self.get_connection() as conn:
            c = conn.cursor()
            for item in items_shipped:
                c.execute('''
                    UPDATE so_items 
                    SET shipped_quantity = shipped_quantity + ?
                    WHERE so_id = ? AND product_id = ?
                ''', (item["quantity"], so_id, item["product_id"]))
                
                # Adjust inventory
                c.execute("SELECT warehouse_id FROM warehouses LIMIT 1")
                warehouse_id = c.fetchone()[0]
                self.adjust_inventory(item["product_id"], warehouse_id, -item["quantity"])
            
            # Check if SO is fully shipped
            c.execute('''
                SELECT SUM(quantity), SUM(shipped_quantity) 
                FROM so_items 
                WHERE so_id = ?
            ''', (so_id,))
            total_qty, shipped_qty = c.fetchone()
            if shipped_qty >= total_qty:
                c.execute("UPDATE sales_orders SET status='Shipped' WHERE id=?", (so_id,))
                # Create shipment
                self.create_shipment("SO", so_id)
            else:
                c.execute("UPDATE sales_orders SET status='Partially Shipped' WHERE id=?", (so_id,))
            return True
    
    # --- Shipments ---
    def create_shipment(self, order_type: str, order_id: int) -> str:
        tracking_number = f"TRK{datetime.now().strftime('%Y%m%d%H%M%S')}"
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                INSERT INTO shipments (tracking_number, order_type, order_id, current_status, current_location)
                VALUES (?, ?, ?, 'Created', 'Warehouse')
            ''', (tracking_number, order_type, order_id))
            
            # Add to history
            c.execute('''
                INSERT INTO shipment_status_history (shipment_id, status, location)
                VALUES (?, 'Created', 'Warehouse')
            ''', (c.lastrowid,))
            return tracking_number
    
    def get_shipment_by_tracking(self, tracking_number: str) -> Optional[Shipment]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM shipments WHERE tracking_number=?", (tracking_number,))
            row = c.fetchone()
            return Shipment(*row) if row else None
    
    def update_shipment_status(self, tracking_number: str, new_status: str, location: str = "", notes: str = ""):
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                UPDATE shipments 
                SET current_status=?, current_location=?, shipped_date=CASE WHEN ?='Shipped' THEN CURRENT_DATE ELSE shipped_date END
                WHERE tracking_number=?
            ''', (new_status, location, new_status, tracking_number))
            
            # Add to history
            c.execute('''
                INSERT INTO shipment_status_history (shipment_id, status, location, notes)
                SELECT id, ?, ?, ? FROM shipments WHERE tracking_number=?
            ''', (new_status, location, notes, tracking_number))
    
    def get_shipment_history(self, tracking_number: str) -> List[Dict]:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT status, location, timestamp, notes
                FROM shipment_status_history h
                JOIN shipments s ON h.shipment_id = s.id
                WHERE s.tracking_number = ?
                ORDER BY timestamp
            ''', (tracking_number,))
            rows = c.fetchall()
            return [
                {
                    "status": row[0],
                    "location": row[1],
                    "timestamp": row[2],
                    "notes": row[3]
                }
                for row in rows
            ]
    
    # --- Analytics ---
    def get_inventory_value(self) -> float:
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT SUM(i.quantity * p.cost_price)
                FROM inventory i
                JOIN products p ON i.product_id = p.id
            ''')
            result = c.fetchone()[0]
            return result if result else 0.0
    
    def get_total_orders_value(self, order_type: str) -> float:
        table = "purchase_orders" if order_type == "PO" else "sales_orders"
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute(f"SELECT SUM(total_amount) FROM {table} WHERE status NOT IN ('Cancelled')")
            result = c.fetchone()[0]
            return result if result else 0.0
    
    def get_orders_by_status(self, order_type: str):
        table = "purchase_orders" if order_type == "PO" else "sales_orders"
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute(f"SELECT status, COUNT(*) FROM {table} GROUP BY status")
            return c.fetchall()
    
    def get_top_products(self, limit: int = 5):
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                SELECT p.name, SUM(soi.quantity) as total_sold
                FROM so_items soi
                JOIN products p ON soi.product_id = p.id
                JOIN sales_orders so ON soi.so_id = so.id
                WHERE so.status IN ('Shipped', 'Delivered')
                GROUP BY p.id
                ORDER BY total_sold DESC
                LIMIT ?
            ''', (limit,))
            return c.fetchall()

# ----------------------------
# 🔹 CUSTOM WIDGETS
# ----------------------------

class ModernTableWidget(QTableWidget):
    def __init__(self):
        super().__init__()
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        
        # Ensure headers are properly initialized before setting properties
        horizontal_header = self.horizontalHeader()
        if horizontal_header:
            horizontal_header.setStretchLastSection(True)
            horizontal_header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            
        vertical_header = self.verticalHeader()
        if vertical_header:
            vertical_header.setVisible(False)
        self.setStyleSheet("""
            QTableWidget {
                gridline-color: #444;
                border: 1px solid #333;
            }
            QTableWidget::item:selected {
                background-color: #3a3a3a;
            }
        """)

class FormDialog(QDialog):
    def __init__(self, title, fields, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.fields = {}
        
        layout = QVBoxLayout()
        form_layout = QFormLayout()
        
        for field_name, widget in fields.items():
            form_layout.addRow(f"{field_name}:", widget)
            self.fields[field_name] = widget
        
        layout.addLayout(form_layout)
        
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
        
        self.setLayout(layout)

class InventoryTable(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(6)
        self.setHorizontalHeaderLabels(["Product SKU", "Product Name", "Warehouse", "Quantity", "Last Updated", "Actions"])
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        
        # Ensure headers are properly initialized before setting properties
        horizontal_header = self.horizontalHeader()
        if horizontal_header:
            horizontal_header.setStretchLastSection(True)
            horizontal_header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            
        vertical_header = self.verticalHeader()
        if vertical_header:
            vertical_header.setVisible(False)
        
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

# ----------------------------
# 🔹 DASHBOARD WIDGET
# ----------------------------

class DashboardWidget(QWidget):
    def __init__(self, db_manager: DatabaseManager):
        super().__init__()
        self.db_manager = db_manager
        self.init_ui()
        self.load_data()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        # KPI Cards
        kpi_layout = QHBoxLayout()
        self.inventory_value_label = QLabel("Loading...")
        self.po_value_label = QLabel("Loading...")
        self.so_value_label = QLabel("Loading...")
        self.low_stock_label = QLabel("Loading...")
        
        for label in [self.inventory_value_label, self.po_value_label, 
                      self.so_value_label, self.low_stock_label]:
            card = QFrame()
            card.setFrameShape(QFrame.Shape.StyledPanel)
            card_layout = QVBoxLayout(card)
            card_layout.addWidget(label)
            card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            kpi_layout.addWidget(card)
        
        layout.addLayout(kpi_layout)
        
        # Charts
        if MATPLOTLIB_AVAILABLE:
            chart_layout = QHBoxLayout()
            
            # PO Status
            self.po_chart = QGraphicsView()
            self.po_chart.setRenderHint(QPainter.RenderHint.Antialiasing)
            chart_layout.addWidget(self.po_chart)
            
            # SO Status
            self.so_chart = QGraphicsView()
            self.so_chart.setRenderHint(QPainter.RenderHint.Antialiasing)
            chart_layout.addWidget(self.so_chart)
            
            layout.addLayout(chart_layout)
        else:
            layout.addWidget(QLabel("Install matplotlib for charts"))
        
        self.setLayout(layout)
    
    def load_data(self):
        inventory_value = self.db_manager.get_inventory_value()
        po_value = self.db_manager.get_total_orders_value("PO")
        so_value = self.db_manager.get_total_orders_value("SO")
        low_stock_count = len(self.db_manager.get_low_stock_products())
        
        self.inventory_value_label.setText(f"<h2>${inventory_value:,.2f}</h2><p>Inventory Value</p>")
        self.po_value_label.setText(f"<h2>${po_value:,.2f}</h2><p>Purchase Orders</p>")
        self.so_value_label.setText(f"<h2>${so_value:,.2f}</h2><p>Sales Orders</p>")
        self.low_stock_label.setText(f"<h2>{low_stock_count}</h2><p>Low Stock Alerts</p>")
        
        if MATPLOTLIB_AVAILABLE:
            self.update_charts()
    
    def update_charts(self):
        # PO Status Pie Chart
        po_data = self.db_manager.get_orders_by_status("PO")
        if po_data and MATPLOTLIB_AVAILABLE:
            labels = [row[0] for row in po_data]
            sizes = [row[1] for row in po_data]
            
            fig1 = Figure(figsize=(4, 3))
            ax1 = fig1.add_subplot(111)
            ax1.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90)
            ax1.axis('equal')
            ax1.set_title('PO Status')
            
            canvas1 = FigureCanvas(fig1)
            scene1 = QGraphicsScene()
            proxy1 = QGraphicsProxyWidget()
            proxy1.setWidget(canvas1)
            scene1.addItem(proxy1)
            self.po_chart.setScene(scene1)
        
        # SO Status Pie Chart
        so_data = self.db_manager.get_orders_by_status("SO")
        if so_data and MATPLOTLIB_AVAILABLE:
            labels = [row[0] for row in so_data]
            sizes = [row[1] for row in so_data]
            
            fig2 = Figure(figsize=(4, 3))
            ax2 = fig2.add_subplot(111)
            ax2.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90)
            ax2.axis('equal')
            ax2.set_title('SO Status')
            
            canvas2 = FigureCanvas(fig2)
            scene2 = QGraphicsScene()
            proxy2 = QGraphicsProxyWidget()
            proxy2.setWidget(canvas2)
            scene2.addItem(proxy2)
            self.so_chart.setScene(scene2)

# ----------------------------
# 🔹 INVENTORY MODULE
# ----------------------------

class InventoryModule(QWidget):
    data_changed = pyqtSignal()
    
    def __init__(self, db_manager: DatabaseManager):
        super().__init__()
        self.db_manager = db_manager
        self.init_ui()
        self.load_data()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        # Controls
        controls_layout = QHBoxLayout()
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.load_data)
        export_btn = QPushButton("Export CSV")
        export_btn.clicked.connect(self.export_csv)
        
        controls_layout.addWidget(refresh_btn)
        controls_layout.addWidget(export_btn)
        layout.addLayout(controls_layout)
        
        # Table
        self.table = ModernTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "SKU", "Product", "Warehouse", "Quantity", "Reorder Level"
        ])
        layout.addWidget(self.table)
        
        self.setLayout(layout)
    
    def load_data(self):
        inventory = self.db_manager.get_inventory()
        self.table.setRowCount(len(inventory))
        for row, item in enumerate(inventory):
            self.table.setItem(row, 0, QTableWidgetItem(item["sku"]))
            self.table.setItem(row, 1, QTableWidgetItem(item["product"]))
            self.table.setItem(row, 2, QTableWidgetItem(item["warehouse"]))
            qty_item = QTableWidgetItem(str(item["quantity"]))
            if item["quantity"] <= item["reorder_level"]:
                qty_item.setBackground(QColor("#ff6b6b"))  # Red for low stock
            self.table.setItem(row, 3, qty_item)
            self.table.setItem(row, 4, QTableWidgetItem(str(item["reorder_level"])))
    
    def export_csv(self):
        inventory = self.db_manager.get_inventory()
        if not inventory:
            QMessageBox.information(self, "Export", "No inventory data to export.")
            return
        
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "", "CSV Files (*.csv)")
        if not path:
            return
        
        try:
            with open(path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["SKU", "Product", "Warehouse", "Quantity", "Reorder Level"])
                for item in inventory:
                    writer.writerow([
                        item["sku"], item["product"], item["warehouse"],
                        item["quantity"], item["reorder_level"]
                    ])
            QMessageBox.information(self, "Export", f"Inventory exported to {path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to export: {str(e)}")

# ----------------------------
# 🔹 TRACKING MODULE
# ----------------------------

class TrackingModule(QWidget):
    def __init__(self, db_manager: DatabaseManager):
        super().__init__()
        self.db_manager = db_manager
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        
        # Search
        search_layout = QHBoxLayout()
        self.tracking_input = QLineEdit()
        self.tracking_input.setPlaceholderText("Enter tracking number...")
        search_btn = QPushButton("Track")
        search_btn.clicked.connect(self.track_shipment)
        search_layout.addWidget(self.tracking_input)
        search_layout.addWidget(search_btn)
        layout.addLayout(search_layout)
        
        # Status display
        self.status_label = QLabel("Enter a tracking number to begin tracking.")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("font-size: 16px; padding: 20px;")
        layout.addWidget(self.status_label)
        
        # History table
        self.history_table = ModernTableWidget()
        self.history_table.setColumnCount(4)
        self.history_table.setHorizontalHeaderLabels(["Status", "Location", "Timestamp", "Notes"])
        
        # Ensure headers are properly initialized before setting properties
        history_horizontal_header = self.history_table.horizontalHeader()
        if history_horizontal_header:
            history_horizontal_header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            
        layout.addWidget(self.history_table)

        self.setLayout(layout)
    
    def track_shipment(self):
        tracking_number = self.tracking_input.text().strip()
        if not tracking_number:
            QMessageBox.warning(self, "Error", "Please enter a tracking number.")
            return
        
        shipment = self.db_manager.get_shipment_by_tracking(tracking_number)
        if not shipment:
            self.status_label.setText(f"<b>Tracking Number Not Found:</b> {tracking_number}")
            self.history_table.setRowCount(0)
            return
        
        # Update status display
        status_text = f"""
        <h2>Tracking: {tracking_number}</h2>
        <p><b>Status:</b> {shipment.current_status}</p>
        <p><b>Location:</b> {shipment.current_location or 'N/A'}</p>
        <p><b>Order Type:</b> {shipment.order_type}</p>
        """
        self.status_label.setText(status_text)
        
        # Load history
        history = self.db_manager.get_shipment_history(tracking_number)
        self.history_table.setRowCount(len(history))
        for row, entry in enumerate(history):
            self.history_table.setItem(row, 0, QTableWidgetItem(entry["status"]))
            self.history_table.setItem(row, 1, QTableWidgetItem(entry["location"] or ""))
            self.history_table.setItem(row, 2, QTableWidgetItem(entry["timestamp"]))
            self.history_table.setItem(row, 3, QTableWidgetItem(entry["notes"] or ""))

# ----------------------------
# 🔹 MAIN WINDOW
# ----------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db_manager = DatabaseManager()
        self.current_user = "admin"  # In real app, get from login
        self.setWindowTitle("SupplyChainPro - Advanced SCM System")
        self.setGeometry(100, 100, 1200, 800)
        self.init_ui()
    
    def init_ui(self):
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        
        # Sidebar
        sidebar = QFrame()
        sidebar.setFixedWidth(200)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        logo_label = QLabel("SupplyChainPro")
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_label.setStyleSheet("font-size: 18px; font-weight: bold; padding: 10px;")
        sidebar_layout.addWidget(logo_label)
        
        # Navigation buttons
        self.nav_buttons = {}
        modules = [
            ("Dashboard", "dashboard"),
            ("Inventory", "inventory"),
            ("Tracking", "tracking"),
            ("Products", "products"),
            ("Suppliers", "suppliers"),
            ("Customers", "customers"),
            ("Purchase Orders", "pos"),
            ("Sales Orders", "sos")
        ]
        
        for name, key in modules:
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, k=key: self.switch_module(k))
            self.nav_buttons[key] = btn
            sidebar_layout.addWidget(btn)
        
        self.nav_buttons["dashboard"].setChecked(True)
        sidebar_layout.addStretch()
        
        # Stacked widget for modules
        self.stacked_widget = QStackedWidget()
        
        # Create modules
        self.dashboard = DashboardWidget(self.db_manager)
        self.inventory_module = InventoryModule(self.db_manager)
        self.tracking_module = TrackingModule(self.db_manager)
        # Other modules would be implemented similarly
        
        self.stacked_widget.addWidget(self.dashboard)
        self.stacked_widget.addWidget(self.inventory_module)
        self.stacked_widget.addWidget(self.tracking_module)
        # Add other modules...
        
        # Add to main layout
        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stacked_widget)
    
    def switch_module(self, module_key):
        # Uncheck all buttons
        for btn in self.nav_buttons.values():
            btn.setChecked(False)
        
        # Check current button
        self.nav_buttons[module_key].setChecked(True)
        
        # Switch module (simplified mapping)
        module_index = {
            "dashboard": 0,
            "inventory": 1,
            "tracking": 2,
            # Add more as needed
        }.get(module_key, 0)
        self.stacked_widget.setCurrentIndex(module_index)

# ----------------------------
# 🔹 MAIN EXECUTION
# ----------------------------

if __name__ == "__main__":
    # Initialize database
    init_db()
    
    # Create Qt Application
    app = QApplication(sys.argv)
    app.setStyleSheet(qdarkstyle.load_stylesheet(qt_api='pyqt6'))
    
    # Main window
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())