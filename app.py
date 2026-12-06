
from dotenv import load_dotenv

load_dotenv()

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    send_from_directory
)
from werkzeug.utils import secure_filename
from pypdf import PdfReader

import os

from api import api
from api.quiz_engine import generate_quiz_from_material


app = Flask(__name__)

# -------------------------------
# STUDY LIBRARY CONFIGURATION
# -------------------------------

app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path,
    "uploads",
    "study_materials"
)

app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "neurocyte-local-dev"
)

ALLOWED_EXTENSIONS = {
    "pdf", "doc", "docx", "ppt", "pptx",
    "png", "jpg", "jpeg"
}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# Register API
app.register_blueprint(api)


# -------------------------------
# HOME
# -------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# -------------------------------
# STUDY LIBRARY
# -------------------------------

@app.route("/study-materials", methods=["GET", "POST"])
def study_materials():

    upload_folder = app.config["UPLOAD_FOLDER"]

    if request.method == "POST":

        if "files" not in request.files:
            flash("No files were selected.")
            return redirect(url_for("study_materials"))

        files = request.files.getlist("files")
        uploaded_count = 0

        for file in files:

            if file.filename == "":
                continue

            filename = secure_filename(file.filename)

            extension = (
                filename.rsplit(".", 1)[-1].lower()
                if "." in filename else ""
            )

            if extension not in ALLOWED_EXTENSIONS:
                continue

            file.save(os.path.join(upload_folder, filename))
            uploaded_count += 1

        if uploaded_count:
            flash(f"{uploaded_count} file(s) uploaded successfully!")
        else:
            flash("No valid files were uploaded.")

        return redirect(url_for("study_materials"))

    materials = []

    for filename in os.listdir(upload_folder):

        file_path = os.path.join(upload_folder, filename)

        if os.path.isfile(file_path):

            materials.append({
                "filename": filename,
                "extension": (
                    filename.rsplit(".", 1)[-1].upper()
                    if "." in filename else "FILE"
                )
            })

    materials.sort(
        key=lambda item: item["filename"].lower()
    )

    return render_template(
        "study_library.html",
        materials=materials
    )


# -------------------------------
# OPEN STUDY MATERIAL
# -------------------------------

@app.route("/study-materials/open/<filename>")
def open_study_material(filename):

    safe_filename = secure_filename(filename)

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        safe_filename,
        as_attachment=False
    )


# -------------------------------
# GENERATE QUIZ FROM PDF
# -------------------------------

@app.route(
    "/study-materials/generate-quiz/<filename>",
    methods=["POST"]
)
def generate_material_quiz(filename):

    safe_filename = secure_filename(filename)

    if not safe_filename.lower().endswith(".pdf"):
        flash("Only PDF files can be used to generate quizzes.")
        return redirect(url_for("study_materials"))

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        safe_filename
    )

    if not os.path.isfile(file_path):
        flash("Study material not found.")
        return redirect(url_for("study_materials"))

    try:

        # Read PDF
        reader = PdfReader(file_path)

        if reader.is_encrypted:
            flash("This PDF is password-protected.")
            return redirect(url_for("study_materials"))

        # Extract text
        material_text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

        if not material_text.strip():
            flash("No readable text found in this PDF.")
            return redirect(url_for("study_materials"))

        # Limit source text
        material_text = material_text[:50000]

        # Get selected grade
        grade = request.form.get("grade", "Grade 8")

        valid_grades = [
            f"Grade {i}" for i in range(1, 13)
        ]

        if grade not in valid_grades:
            grade = "Grade 8"

        # Generate questions using Gemini
        questions = generate_quiz_from_material(
            material_text=material_text,
            grade=grade,
            question_count=10
        )

        # Open Quiz Rush with PDF questions
        return render_template(
            "quiz_rush.html",
            material_questions=questions,
            material_name=safe_filename
        )

    except RuntimeError:
        flash("Gemini API key is not configured.")

    except Exception:
        app.logger.exception(
            "Document quiz generation failed"
        )
        flash("Could not generate a quiz from this PDF.")

    return redirect(url_for("study_materials"))


# -------------------------------
# DELETE STUDY MATERIAL
# -------------------------------

@app.route(
    "/study-materials/delete/<filename>",
    methods=["POST"]
)
def delete_study_material(filename):

    safe_filename = secure_filename(filename)

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        safe_filename
    )

    if os.path.isfile(file_path):
        os.remove(file_path)
        flash("Material deleted successfully!")
    else:
        flash("File not found.")

    return redirect(url_for("study_materials"))


# -------------------------------
# STUDIO
# -------------------------------

@app.route("/studio")
def studio():

    avatar_files = [
        "01_star_girl.png",
        "02_headphone_boy.png",
        "03_bow_girl.png",
        "04_varsity_boy.png",
        "05_book_girl.png",
        "06_dark_coat_boy.png",
        "07_pink_headphone_girl.png",
        "08_glasses_student.png",
        "09_lavender_dress_girl.png",
        "10_cap_boy.png"
    ]

    return render_template(
        "studio.html",
        avatar_files=avatar_files
    )


# -------------------------------
# GENERATE
# -------------------------------

@app.route("/generate", methods=["POST"])
def generate():

    topic = request.form.get("topic")
    grade = request.form.get("grade")
    difficulty = request.form.get("difficulty")
    question_count = request.form.get("question_count")

    print("RECEIVED GRADE:", repr(grade))

    return render_template(
        "quiz.html",
        topic=topic,
        grade=grade,
        difficulty=difficulty,
        question_count=question_count
    )


# -------------------------------
# GAMES
# -------------------------------

@app.route("/memory-match")
def memory_match():
    return render_template("memory_match.html")


@app.route("/game-zone")
def game_zone():
    return render_template("game_zone.html")


@app.route("/quiz-rush")
def quiz_rush():
    return render_template("quiz_rush.html")


# -------------------------------
# RUN APPLICATION
# -------------------------------

if __name__ == "__main__":
    app.run(debug=True)
