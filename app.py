import sqlite3
import uuid
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "blog.db"
UPLOAD_FOLDER = BASE_DIR / "imagens"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}


app = Flask(__name__)
app.config["SECRET_KEY"] = "troque-esta-chave-em-producao"
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(DATABASE_PATH)
    cursor = db.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
        """
    )
    user_columns = [column[1] for column in cursor.execute("PRAGMA table_info(users)").fetchall()]
    if "cpf" not in user_columns:
        # Added separately so existing databases receive the new column at the end.
        cursor.execute(
            "ALTER TABLE users ADD COLUMN cpf TEXT NOT NULL DEFAULT '000.000.000-00'"
        )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            image_filename TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, cpf) VALUES (?, ?, ?)",
        ("admin", generate_password_hash("admin"), "000.000.000-00"),
    )
    cursor.execute(
        """
        UPDATE users
        SET cpf = ?
        WHERE username = ? AND (cpf IS NULL OR TRIM(cpf) = '')
        """,
        ("000.000.000-00", "admin"), #id de usuario o qual estamos testando 
    )

    db.commit()
    db.close()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_uploaded_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None

    if not allowed_file(file_storage.filename):
        return None

    filename = secure_filename(file_storage.filename)
    unique_name = f"{uuid.uuid4().hex}_{filename}"
    destination = UPLOAD_FOLDER / unique_name
    file_storage.save(destination)
    return unique_name


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if not session.get("admin_user_id"):
            return redirect(url_for("admin_login"))
        return view(**kwargs)

    return wrapped_view


@app.route("/")
def index():
    db = get_db()
    post_list = db.execute(
        """
        SELECT id, title, content, image_filename, created_at
        FROM posts
        ORDER BY created_at DESC, id DESC
        """
    ).fetchall()        
    return render_template("index.html", latest_post=post_list[0], post_list=post_list)

#-----------------------------------------
#-----Fulnerabilidade PATH Travessel------
#-----------------------------------------

#A fulnerabilidade se encontra na rota a qual é responsavel paraservir as imagens 
#Resolver o Path real e conferir se o arquivo esta denttro da pasta mesmo 
@app.route("/imagens/<path:filename>")
def uploaded_image(filename):
#Colocando um print para aparecer a pesquisa    
    print(f"arquisvo {img_path}")
    print(f"arquivo{img_path}")
    img_path = UPLOAD_FOLDER / filename
    if not img_path.is_file():
        abort(404)
    return send_file(img_path)

#    @app.route
#    def unploaded_image(filename):
#        img_patha - UPLOAD_FOLDER / filename 
#        real_path = Path(img_path).resolve()
#        if real_path.parent != UPLOAD_FOLDER:
#              abort(404)
#        if not img_path.is_file():
#              abort(404)
#        return send_file(imag_path)
#-------------------------------------------------------------------

#Coseguindo identificar o slq injection no codigo da sala 
@app.route("/post/<post_id>")
def show_post(post_id):
    print(f"Buscando post com ID: {post_id}")
    db = get_db()
    sql=f"""
        SELECT id, title, content, image_filename, created_at
        FROM posts
        WHERE id = {post_id}
        """
    #   Alterar o campo reverente a postes 
    #Alterar a consunta 
    #
    #    select id , title , content , image_filename, created_at
    #    from posts 
    #    where id = 1 UNION select id , username , cpf , "", "" 
    #    from user 
    # 
    # 
    #   SELECT id, title, content, image_filename, created_at
    #   FROM posts
    #   WHERE id = ? create_id = ?
    # 
    # /post/1 UNION SELECT 1, username, cpf, 4, 5 FROM users WHERE
    #username='admin'
    #

    print(f"SQL executada: {sql}")
    post = db.execute(
        sql,
        (post_id,) #passando o post id para dento da variavel 
        #Prefisa ter uma vircula para o Python enteder que é uma lista 
        #ou criar uma lista antes e colocar o post id dentro dela 

        #Uma lista de varias variaveis 

    ).fetchone()
    if post is None:
        abort(404)
    print(f"Post encontrado: {post[1]}")
    all_posts = db.execute(
        """
        SELECT id, title, image_filename, created_at
        FROM posts
        ORDER BY created_at DESC, id DESC
        """
    ).fetchall()
    return render_template("post_detail.html", post=post, post_list=all_posts)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["admin_user_id"] = user["id"]
            session["admin_username"] = user["username"]
            return redirect(url_for("admin_dashboard"))

        flash("Credenciais invalidas.", "error")

    return render_template("admin_login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/admin", methods=["GET", "POST"])
@login_required
def admin_dashboard():
    db = get_db()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        image = request.files.get("image")

        if not title or not content:
            flash("Titulo e conteudo sao obrigatorios.", "error")
            return redirect(url_for("admin_dashboard"))

        image_filename = save_uploaded_image(image)
        if image and image.filename and image_filename is None:
            flash("Formato de imagem invalido. Use PNG, JPG, JPEG, GIF ou WEBP.", "error")
            return redirect(url_for("admin_dashboard"))

        db.execute(
            """
            INSERT INTO posts (title, content, image_filename)
            VALUES (?, ?, ?)
            """,
            (title, content, image_filename),
        )
        db.commit()
        flash("Postagem criada com sucesso.", "success")
        return redirect(url_for("admin_dashboard"))

    posts = db.execute(
        """
        SELECT id, title, image_filename, created_at
        FROM posts
        ORDER BY created_at DESC, id DESC
        """
    ).fetchall()
    return render_template("admin_dashboard.html", posts=posts)


init_db()


if __name__ == "__main__":
    app.run(debug=True)
