from flask import Flask, render_template, request, redirect, url_for, session, flash
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os

app = Flask(__name__)
# Una clave secreta es obligatoria en Flask para usar 'session' de forma segura.
app.secret_key = 'clave_super_secreta_para_sesiones' 

# Conexión a MongoDB
client = MongoClient('localhost', 27017)
db = client['conecta_db']
usuarios_col = db['usuarios']
comunidad_col = db['comunidad']

# Carpeta para guardar fotos de la comunidad
UPLOAD_FOLDER = 'static/uploads/'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ----------------- RUTAS DE AUTENTICACIÓN -----------------

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        usuario = request.form['username']
        password = request.form['password']
        
        # Buscamos al usuario en MongoDB
        user_db = usuarios_col.find_one({'username': usuario})
        
        # Verificamos si existe y si la contraseña encriptada coincide
        if user_db and check_password_hash(user_db['password'], password):
            session['usuario'] = usuario # Guardamos la sesión
            return redirect(url_for('home'))
        else:
            flash('Usuario o contraseña incorrectos') # Mensaje de error
            
    return render_template('login.html')

@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form['nombre']
        correo = request.form['correo']
        usuario = request.form['username']
        password = request.form['password']
        
        # Encriptamos la contraseña (¡Dile a tu profa que es por ciberseguridad básica!)
        password_encriptada = generate_password_hash(password)
        
        # Guardamos en la base de datos
        usuarios_col.insert_one({
            'nombre': nombre,
            'correo': correo,
            'username': usuario,
            'password': password_encriptada,
            'progreso': {'productivo': 0, 'artistico': 0, 'jardineria': 0, 'cultural': 0}
        })
        return redirect(url_for('login'))
        
    return render_template('registro.html')

@app.route('/logout')
def logout():
    session.pop('usuario', None) # Borra la sesión actual
    return redirect(url_for('login'))

# ----------------- RUTAS DEL SISTEMA PRINCIPAL -----------------

@app.route('/home')
def home():
    # Si no hay sesión iniciada, lo regresamos al login
    if 'usuario' not in session:
        return redirect(url_for('login'))
    return render_template('home.html', usuario=session['usuario'])

@app.route('/cursos')
def cursos():
    if 'usuario' not in session:
        return redirect(url_for('login'))
    return render_template('cursos.html')

@app.route('/recuperar', methods=['GET', 'POST'])
def recuperar():
    if request.method == 'POST':
        # Paso 1: Recibir datos del formulario
        usuario = request.form['username']
        correo = request.form['correo']
        nueva_password = request.form['nueva_password']
        
        # Paso 2: Buscar si el usuario y el correo coinciden en la base de datos
        user_db = usuarios_col.find_one({'username': usuario, 'correo': correo})
        
        if user_db:
            # Paso 3: Encriptar la nueva contraseña
            password_encriptada = generate_password_hash(nueva_password)
            
            # Paso 4: Actualizar el documento en MongoDB
            usuarios_col.update_one(
                {'username': usuario}, 
                {'$set': {'password': password_encriptada}}
            )
            flash('¡Contraseña actualizada con éxito! Ya puedes iniciar sesión.')
            return redirect(url_for('login'))
        else:
            flash('El usuario o el correo no coinciden. Intenta de nuevo.')
            
    return render_template('recuperar.html')

@app.route('/enviar_quiz/<area>/<nivel>', methods=['POST'])
def enviar_quiz(area, nivel):
    if 'usuario' not in session:
        return redirect(url_for('login'))
        
    # Supongamos que tu quiz tiene 3 preguntas (q1, q2, q3)
    puntos_obtenidos = 0
    
    # Validamos las respuestas (esto es un ejemplo, tú pondrás las respuestas correctas de tus temas)
    if request.form.get('q1') == 'respuesta_correcta_1': puntos_obtenidos += 10
    if request.form.get('q2') == 'respuesta_correcta_2': puntos_obtenidos += 10
    if request.form.get('q3') == 'respuesta_correcta_3': puntos_obtenidos += 10
    
    # Actualizamos el progreso del usuario en MongoDB usando $inc (incrementar)
    # Ejemplo de 'area': 'productivo', 'artistico', etc.
    usuarios_col.update_one(
        {'username': session['usuario']},
        {'$inc': {f'progreso.{area}': puntos_obtenidos}}
    )
    
    # Redirigimos al progreso para que vea cómo subió su barra
    return redirect(url_for('progreso'))

@app.route('/progreso')
def progreso():
    if 'usuario' not in session: return redirect(url_for('login'))
    
    # Traemos todos los datos del usuario para ver su progreso actual
    datos_usuario = usuarios_col.find_one({'username': session['usuario']})
    return render_template('progreso.html', usuario=datos_usuario)

@app.route('/comunidad', methods=['GET', 'POST'])
def comunidad():
    if 'usuario' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        comentario = request.form['comentario']
        foto = request.files['foto']
        
        # Validar si subieron una foto
        if foto.filename != '':
            # Limpiamos el nombre del archivo por seguridad
            nombre_archivo = secure_filename(foto.filename)
            # Guardamos la foto en la carpeta 'static/uploads/'
            ruta_guardado = os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo)
            foto.save(ruta_guardado)
            
            # Guardamos el post en MongoDB
            comunidad_col.insert_one({
                'usuario': session['usuario'],
                'comentario': comentario,
                'foto': nombre_archivo
            })
            
        return redirect(url_for('comunidad'))
        
    # Traemos todas las publicaciones de MongoDB (las más recientes primero)
    publicaciones = list(comunidad_col.find().sort('_id', -1))
    
    return render_template('comunidad.html', publicaciones=publicaciones)

# Ruta para ver el contenido general de un área específica (ej. /curso/productivo)
@app.route('/curso/<area>')
def curso_detalle(area):
    if 'usuario' not in session:
        return redirect(url_for('login'))
    
    # Aquí le pasamos la variable 'area' al HTML para que sepas qué contenido cargar
    return render_template('curso_detalle.html', area=area)

# Ruta para ver el contenido de estudio de un nivel específico
@app.route('/nivel/<area>/<nivel>')
def nivel_detalle(area, nivel):
    if 'usuario' not in session:
        return redirect(url_for('login'))
        
    # Le pasamos el área y el número de nivel al HTML
    return render_template('nivel_detalle.html', area=area, nivel=nivel)

# Ruta para mostrar el panel del quiz de un nivel específico
@app.route('/quiz/<area>/<nivel>')
def mostrar_quiz(area, nivel):
    if 'usuario' not in session:
        return redirect(url_for('login'))
        
    return render_template('quiz.html', area=area, nivel=nivel)

if __name__ == '__main__':
    app.run(debug=True)