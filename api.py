import sqlite3
import json
import os
from flask import Flask, jsonify, request, session, redirect, url_for, render_template_string
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

# Configuración inicial
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, 'caldero_inn.db')

app = Flask(__name__)
app.secret_key = "super_secreto_movil_ventas"

# --- DICCIONARIO MAESTRO (PILOTO AUTOMÁTICO V1.0) ---
CODIGOS_REALES = {
    # --- ARGÁNIKA ---
    "Aceite": "7501047410225", "Arganika": "7501047410225", "Tree": "7501047408369",
    # --- MOOD ---
    "Intense Repair Shampoo": "8050327689107", "Intense Repair Mask": "8050327689046",
    "Intense Repair Oil": "8050327689084", "Ultra Care Shampoo": "8050327688735",
    "Ultra Care Mask": "8050327688766", "Mousse": "8053264517922", "Sin Enjuague": "8050327688797",
    "Color Protect Shampoo": "8050327688919", "Color Protect Conditioner": "8050327688865",
    "Color Assist": "8053264517908", "Derma Balance": "8053264516604",
    "Derma Cleansing": "8050327689008", "Pre Shampoo": "8050327689022",
    "Cell Force": "8050327689152", "Anti Hair Loss": "8050327689183",
    "Deep Cleansing": "8053264516628", "White Bleach": "8053264517571",
    "Blue Bleach": "8053264517588", "Ultra Blonde": "8050327685314",
    # --- ACTIVADORES ---
    "5 Vol": "8053264517809", "10 Vol": "8050327684485", "20 Vol": "8053264517786",
    "30 Vol": "8053264517793", "40 Vol": "8053264517816",
    # --- REIKS ---
    "Chocolate": "7502307550903", "Suero": "7502290690976", "Semi Di Lino": "7502290692369",
    "Balsamo": "7500464157812", "Curves": "7502290691058", "pH Shampoo": "7502307551252",
    "Pearl": "7502290691089", "Noir": "7502290691072", "Deep Blue": "7502290691041",
    "Minoxidil": "7502290691188", "Bergamota": "7502290691188", "Purifier": "7502307551085",
    "Pro Color": "7500327061294", "Straight": "7500327061287", "Lines": "7502307551092",
    "Ultra Pro": "7500327061300", "Keratina": "7502323900836", "Hyaluronic": "7502307551078",
    # --- OTROS ---
    "Phase 3": "7500462250096", "Aminoacids": "6329754405017"
}

def get_db_connection():
    try:
        conn = sqlite3.connect(DATABASE, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn
    except:
        return None

def inicializar_db():
    with sqlite3.connect(DATABASE) as con:
        cur = con.cursor()
        
        # TABLAS BASE NÚCLEO (V1.0)
        cur.execute("CREATE TABLE IF NOT EXISTS usuarios (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password_hash TEXT, rol TEXT)")
        if not cur.execute("SELECT * FROM usuarios WHERE username='admin'").fetchone():
            cur.execute("INSERT INTO usuarios (username, password_hash, rol) VALUES (?,?,?)", 
                       ("admin", generate_password_hash("1234"), "admin"))
        
        if not cur.execute("SELECT * FROM usuarios WHERE username='eduardo'").fetchone():
            cur.execute("INSERT INTO usuarios (username, password_hash, rol) VALUES (?,?,?)", 
                       ("eduardo", generate_password_hash("2401E"), "admin"))
        
        cur.execute("CREATE TABLE IF NOT EXISTS sedes (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT)")
        if not cur.execute("SELECT * FROM sedes").fetchone():
            cur.execute("INSERT INTO sedes (nombre) VALUES ('Matriz')")
        
        cur.execute("CREATE TABLE IF NOT EXISTS inventario (id INTEGER PRIMARY KEY AUTOINCREMENT, sede_id INTEGER, codigo_barras TEXT, id_producto TEXT, nombre TEXT, cantidad INTEGER, precio REAL)")
        
        cur.execute("CREATE TABLE IF NOT EXISTS catalogo_maestro (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT, marca TEXT, descripcion TEXT, costo_estilista REAL, precio_publico REAL)")
        
        # VENTAS SIMPLES AL CONTADO
        cur.execute("CREATE TABLE IF NOT EXISTS ventas (id INTEGER PRIMARY KEY AUTOINCREMENT, sede_id INTEGER, producto TEXT, cantidad INTEGER, total_venta REAL, fecha TEXT, tipo_venta TEXT DEFAULT 'contado')")
        
        con.commit()

try:
    inicializar_db()
except:
    pass

# ==========================================
# ENDPOINTS DE AUTENTICACIÓN Y SEGURIDAD
# ==========================================

@app.route('/login', methods=['POST'])
def login():
    datos = request.json
    with get_db_connection() as con:
        user = con.execute("SELECT * FROM usuarios WHERE username = ?", (datos.get('username'),)).fetchone()
    
    if user and check_password_hash(user['password_hash'], datos.get('password')):
        return jsonify({"mensaje": "Login exitoso", "rol": user['rol']}), 200
    
    return jsonify({"error": "Credenciales incorrectas"}), 401

@app.route('/usuarios', methods=['GET'])
def get_usuarios():
    with get_db_connection() as con:
        users = con.execute("SELECT id, username, rol FROM usuarios").fetchall()
    usuarios_visibles = [dict(u) for u in users if u['username'] != 'eduardo']
    return jsonify(usuarios_visibles), 200

@app.route('/usuarios/agregar', methods=['POST'])
def add_usuario():
    try:
        datos = request.json
        with get_db_connection() as con:
            con.execute("INSERT INTO usuarios (username, password_hash, rol) VALUES (?,?,?)",
                       (datos['username'], generate_password_hash(datos['password']), datos['rol']))
            con.commit()
        return jsonify({"mensaje": "Usuario creado"}), 201
    except:
        return jsonify({"error": "Usuario ya existe"}), 400

@app.route('/usuarios/eliminar/<int:id>', methods=['DELETE'])
def delete_usuario(id):
    with get_db_connection() as con:
        usuario = con.execute("SELECT username FROM usuarios WHERE id = ?", (id,)).fetchone()
        if usuario and usuario['username'] == 'eduardo':
            return jsonify({"error": "No autorizado"}), 403
        
        con.execute("DELETE FROM usuarios WHERE id = ?", (id,))
        con.commit()
    return jsonify({"mensaje": "Usuario eliminado"}), 200

# ==========================================
# ENDPOINTS DE SEDES
# ==========================================

@app.route('/sedes', methods=['GET'])
def get_sedes():
    with get_db_connection() as con:
        sedes = con.execute("SELECT * FROM sedes").fetchall()
    return jsonify([dict(s) for s in sedes]), 200

@app.route('/sedes/agregar', methods=['POST'])
def add_sede():
    try:
        datos = request.json
        with get_db_connection() as con:
            con.execute("INSERT INTO sedes (nombre) VALUES (?)", (datos['nombre'],))
            con.commit()
        return jsonify({"mensaje": "Sede creada"}), 201
    except:
        return jsonify({"error": "Error al crear sede"}), 400

@app.route('/sedes/eliminar/<int:id>', methods=['DELETE'])
def delete_sede(id):
    with get_db_connection() as con:
        con.execute("DELETE FROM sedes WHERE id = ?", (id,))
        con.execute("DELETE FROM inventario WHERE sede_id = ?", (id,))
        con.commit()
    return jsonify({"mensaje": "Sede eliminada"}), 200

# ==========================================
# ENDPOINTS DE INVENTARIO
# ==========================================

@app.route('/inventario/<int:sede_id>', methods=['GET'])
def get_inventario(sede_id):
    with get_db_connection() as con:
        prods = con.execute("SELECT * FROM inventario WHERE sede_id = ?", (sede_id,)).fetchall()
    return jsonify([dict(p) for p in prods]), 200

@app.route('/inventario/buscar', methods=['POST'])
def buscar_inventario():
    datos = request.json
    sede_id = datos.get('sede_id')
    termino = datos.get('termino', '').lower()
    
    with get_db_connection() as con:
        productos = con.execute(
            "SELECT * FROM inventario WHERE sede_id = ? AND (LOWER(nombre) LIKE ? OR LOWER(codigo_barras) LIKE ? OR LOWER(id_producto) LIKE ?)",
            (sede_id, f"%{termino}%", f"%{termino}%", f"%{termino}%")
        ).fetchall()
    
    return jsonify([dict(p) for p in productos]), 200

@app.route('/inventario/buscar_codigo', methods=['POST'])
def buscar_codigo():
    datos = request.json
    with get_db_connection() as con:
        p = con.execute("SELECT * FROM inventario WHERE codigo_barras = ? AND sede_id = ?",
                       (datos['codigo_barras'], datos['sede_id'])).fetchone()
    
    if p:
        return jsonify(dict(p)), 200
    else:
        return jsonify({"error": "No encontrado"}), 404

@app.route('/inventario/agregar', methods=['POST'])
def add_producto():
    datos = request.json
    try:
        codigo_final = datos.get('codigo_barras', '')
        nombre_prod = datos.get('nombre', '')
        
        if not codigo_final or codigo_final.startswith("GEN-"):
            for clave, codigo_real in CODIGOS_REALES.items():
                if clave.lower() in nombre_prod.lower():
                    codigo_final = codigo_real
                    break
        
        with get_db_connection() as con:
            con.execute("INSERT INTO inventario (sede_id, codigo_barras, id_producto, nombre, cantidad, precio) VALUES (?,?,?,?,?,?)",
                       (datos['sede_id'], codigo_final, datos['id_producto'], datos['nombre'], datos['cantidad'], datos['precio']))
            con.commit()
        
        return jsonify({"mensaje": "Producto agregado", "codigo_guardado": codigo_final}), 201
    except:
        return jsonify({"error": "Error al agregar producto"}), 400

@app.route('/inventario/actualizar', methods=['PUT'])
def update_inventario():
    datos = request.json
    with get_db_connection() as con:
        con.execute("UPDATE inventario SET codigo_barras=?, id_producto=?, nombre=?, cantidad=?, precio=? WHERE id=?",
                   (datos['codigo_barras'], datos['id_producto'], datos['nombre'], datos['cantidad'], datos['precio'], datos['id']))
        con.commit()
    return jsonify({"mensaje": "Producto actualizado"}), 200

@app.route('/inventario/eliminar/<int:id>', methods=['DELETE'])
def delete_producto(id):
    with get_db_connection() as con:
        con.execute("DELETE FROM inventario WHERE id = ?", (id,))
        con.commit()
    return jsonify({"mensaje": "Producto eliminado"}), 200

@app.route('/inventario/anadir_stock', methods=['POST'])
def anadir_stock():
    datos = request.json
    with get_db_connection() as con:
        con.execute("UPDATE inventario SET cantidad = cantidad + ? WHERE id = ?",
                   (datos['cantidad'], datos['id']))
        con.commit()
    return jsonify({"mensaje": "Stock añadido"}), 200

# ==========================================
# ENDPOINTS DE VENTAS (MODO TRANSACCIONAL V1.0)
# ==========================================

@app.route('/ventas/finalizar', methods=['POST'])
def finalizar_venta():
    datos = request.json
    try:
        with get_db_connection() as con:
            fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # Registrar cada producto vendido al contado y descontar inventario
            for item in datos['carrito']:
                con.execute("UPDATE inventario SET cantidad = cantidad - ? WHERE id=?",
                           (item['cantidad'], item['id']))
                
                con.execute(
                    "INSERT INTO ventas (sede_id, producto, cantidad, total_venta, fecha, tipo_venta) VALUES (?,?,?,?,?,?)",
                    (datos['sede_id'], item['nombre'], item['cantidad'],
                     item['cantidad'] * item['precio'], fecha, 'contado')
                )
            
            con.commit()
        
        return jsonify({"mensaje": "Venta transaccional registrada con éxito"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ==========================================
# INICIAR SERVIDOR
# ==========================================

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)