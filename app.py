from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import *
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'clave_secreta_muy_segura_para_el_parcial'

# Inicializar base de datos al iniciar la aplicación
with app.app_context():
    init_db()

# Decorador para verificar autenticación
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Por favor, inicia sesión para acceder a esta página.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Rutas de autenticación
@app.route('/')
def index():
    """Página principal que muestra todos los posts"""
    posts = get_all_posts()
    return render_template('index.html', posts=posts)

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Registro de nuevos usuarios"""
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        
        # Validaciones
        if not username or not password:
            flash('Todos los campos son obligatorios.', 'error')
            return render_template('register.html')
        
        if len(username) < 3:
            flash('El nombre de usuario debe tener al menos 3 caracteres.', 'error')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('La contraseña debe tener al menos 6 caracteres.', 'error')
            return render_template('register.html')
        
        # Crear nuevo usuario
        hashed_password = generate_password_hash(password)
        
        if create_user(username, hashed_password):
            flash('Registro exitoso. Ahora puedes iniciar sesión.', 'success')
            return redirect(url_for('login'))
        else:
            flash('El nombre de usuario ya existe.', 'error')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Inicio de sesión de usuarios"""
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        
        user = get_user_by_username(username)
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash('Inicio de sesión exitoso. ¡Bienvenido de vuelta!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Credenciales incorrectas. Por favor, verifica tu usuario y contraseña.', 'error')
            # Mantener el username en el formulario para corrección
            return render_template('login.html', username=username)
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Cierre de sesión"""
    session.clear()
    flash('Sesión cerrada exitosamente.', 'success')
    return redirect(url_for('index'))

# Rutas del blog
@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard del usuario con sus posts"""
    user_posts = get_user_posts(session['user_id'])
    return render_template('dashboard.html', posts=user_posts)

@app.route('/create_post', methods=['GET', 'POST'])
@login_required
def create_post():
    """Crear nuevo post"""
    if request.method == 'POST':
        title = request.form['title'].strip()
        content = request.form['content'].strip()
        
        if not title or not content:
            flash('Todos los campos son obligatorios.', 'error')
            return render_template('create_post.html')
        
        if len(title) < 3:
            flash('El título debe tener al menos 3 caracteres.', 'error')
            return render_template('create_post.html')
        
        if len(content) < 10:
            flash('El contenido debe tener al menos 10 caracteres.', 'error')
            return render_template('create_post.html')
        
        create_post(title, content, session['user_id'])
        flash('Post creado exitosamente.', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('create_post.html')

@app.route('/edit_post/<int:post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    """Editar post existente"""
    # Verificar que el post existe y pertenece al usuario
    if not check_post_ownership(post_id, session['user_id']):
        flash('No tienes permisos para editar este post.', 'error')
        return redirect(url_for('dashboard'))
    
    post = get_post_by_id(post_id)
    
    if not post:
        flash('El post no existe.', 'error')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        title = request.form['title'].strip()
        content = request.form['content'].strip()
        
        if not title or not content:
            flash('Todos los campos son obligatorios.', 'error')
            return render_template('edit_post.html', post=post)
        
        if len(title) < 3:
            flash('El título debe tener al menos 3 caracteres.', 'error')
            return render_template('edit_post.html', post=post)
        
        if len(content) < 10:
            flash('El contenido debe tener al menos 10 caracteres.', 'error')
            return render_template('edit_post.html', post=post)
        
        update_post(post_id, title, content)
        flash('Post actualizado exitosamente.', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('edit_post.html', post=post)

@app.route('/delete_post/<int:post_id>')
@login_required
def delete_post(post_id):
    """Eliminar post"""
    # Verificar que el post existe y pertenece al usuario
    if not check_post_ownership(post_id, session['user_id']):
        flash('No tienes permisos para eliminar este post.', 'error')
        return redirect(url_for('dashboard'))
    
    delete_post(post_id)
    flash('Post eliminado exitosamente.', 'success')
    return redirect(url_for('dashboard'))

# Ruta para ver posts individuales (opcional)
@app.route('/post/<int:post_id>')
def view_post(post_id):
    """Ver un post individual"""
    post = get_post_by_id(post_id)
    if not post:
        flash('El post no existe.', 'error')
        return redirect(url_for('index'))
    
    return render_template('view_post.html', post=post)

# Manejo de errores
@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    flash('Error interno del servidor. Por favor, intenta nuevamente.', 'error')
    return redirect(url_for('index'))

# Context processor para hacer disponible el username en todos los templates
@app.context_processor
def inject_user():
    return dict(username=session.get('username'))

if __name__ == '__main__':
    app.run(debug=True)