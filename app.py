
from dotenv import load_dotenv
load_dotenv()

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    send_from_directory,
    jsonify
)

from werkzeug.utils import secure_filename

from pypdf import PdfReader
from docx import Document
from pptx import Presentation
from PIL import Image, ImageOps, ImageFilter
import pytesseract

import os
import logging

from api import api
from api.quiz_engine import (
    generate_quiz_from_material,
    generate_flashcards
)


# --------------------------------------------------
# APP CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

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
    "pdf",
    "docx",
    "pptx",
    "png",
    "jpg",
    "jpeg"
}

os.makedirs(
    app.config["UPLOAD_FOLDER"],
    exist_ok=True
)

logging.basicConfig(level=logging.INFO)

app.register_blueprint(api)


# --------------------------------------------------
# FILE VALIDATION
# --------------------------------------------------

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


# --------------------------------------------------
# UNIVERSAL TEXT EXTRACTION ENGINE
# --------------------------------------------------

def extract_material_text(file_path):

    extension = os.path.splitext(file_path)[1].lower()

    text = ""

    # PDF EXTRACTION
    if extension == ".pdf":

        reader = PdfReader(file_path)

        if reader.is_encrypted:
            raise ValueError(
                "This PDF is password-protected."
            )

        extracted = []

        for page in reader.pages:
            extracted.append(
                page.extract_text() or ""
            )

        text = "\n".join(extracted)

    # WORD DOCUMENT EXTRACTION
    elif extension == ".docx":

        document = Document(file_path)

        extracted = []

        for paragraph in document.paragraphs:

            if paragraph.text.strip():
                extracted.append(paragraph.text)

        for table in document.tables:

            for row in table.rows:

                extracted.append(
                    " | ".join(
                        cell.text for cell in row.cells
                    )
                )

        text = "\n".join(extracted)

    # POWERPOINT EXTRACTION
    elif extension == ".pptx":

        presentation = Presentation(file_path)

        extracted = []

        for slide in presentation.slides:

            for shape in slide.shapes:

                if shape.has_text_frame:
                    extracted.append(shape.text)

                if shape.has_table:

                    for row in shape.table.rows:

                        extracted.append(
                            " | ".join(
                                cell.text
                                for cell in row.cells
                            )
                        )

        text = "\n".join(extracted)

    # IMAGE OCR
    elif extension in [".png", ".jpg", ".jpeg"]:

        try:

            with Image.open(file_path) as image:

                image = ImageOps.exif_transpose(image)

                image = image.convert("RGB")

                # Resize extremely large images.
                max_dimension = 2500

                if max(image.size) > max_dimension:

                    image.thumbnail(
                        (max_dimension, max_dimension),
                        Image.Resampling.LANCZOS
                    )

                # Improve OCR readability.
                image = ImageOps.grayscale(image)

                image = ImageOps.autocontrast(image)

                image = image.filter(
                    ImageFilter.SHARPEN
                )

                text = pytesseract.image_to_string(
                    image,
                    config="--psm 6"
                )

        except Exception as error:

            app.logger.exception(
                "Image OCR failed."
            )

            raise ValueError(
                "Could not read text from this image."
            ) from error

    else:

        raise ValueError(
            "This file format is not supported."
        )

    if not text or not text.strip():

        raise ValueError(
            "No readable text was found in this file."
        )

    text = text.replace("\x00", "").strip()

    app.logger.info(
        "Material extracted successfully. "
        "Extension: %s | Characters: %s",
        extension,
        len(text)
    )

    return text[:30000]


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.route("/health", methods=["GET"])
def health():

    response = jsonify({
        "status": "ok",
        "service": "NeuroCyte"
    })

    response.headers[
        "Access-Control-Allow-Origin"
    ] = "*"

    return response


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.route("/")
def home():

    return render_template("index.html")


# --------------------------------------------------
# STUDY LIBRARY
# --------------------------------------------------

@app.route(
    "/study-materials",
    methods=["GET", "POST"]
)
def study_materials():

    upload_folder = app.config["UPLOAD_FOLDER"]

    if request.method == "POST":

        if "files" not in request.files:

            flash("No files were selected.")

            return redirect(
                url_for("study_materials")
            )

        files = request.files.getlist("files")

        uploaded_count = 0

        for file in files:

            if file.filename == "":
                continue

            filename = secure_filename(file.filename)

            if not allowed_file(filename):
                continue

            save_path = os.path.join(
                upload_folder,
                filename
            )

            base, extension = os.path.splitext(filename)

            counter = 1

            while os.path.exists(save_path):

                filename = f"{base}_{counter}{extension}"

                save_path = os.path.join(
                    upload_folder,
                    filename
                )

                counter += 1

            file.save(save_path)

            uploaded_count += 1

        if uploaded_count:

            flash(
                f"{uploaded_count} file(s) uploaded successfully!"
            )

        else:

            flash("No valid files were uploaded.")

        return redirect(
            url_for("study_materials")
        )

    materials = []

    for filename in os.listdir(upload_folder):

        file_path = os.path.join(
            upload_folder,
            filename
        )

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


# --------------------------------------------------
# OPEN STUDY MATERIAL
# --------------------------------------------------

@app.route(
    "/study-materials/open/<filename>"
)
def open_study_material(filename):

    safe_filename = secure_filename(filename)

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        safe_filename,
        as_attachment=False
    )


# --------------------------------------------------
# GENERATE QUIZ FROM STUDY MATERIAL
# --------------------------------------------------

@app.route(
    "/study-materials/generate-quiz/<filename>",
    methods=["POST"]
)
def generate_material_quiz(filename):

    safe_filename = secure_filename(filename)

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        safe_filename
    )

    if not os.path.isfile(file_path):

        flash("Study material not found.")

        return redirect(
            url_for("study_materials")
        )

    try:

        material_text = extract_material_text(file_path)

        grade = request.form.get(
            "grade",
            "Grade 8"
        )

        valid_grades = [
            f"Grade {i}"
            for i in range(1, 13)
        ]

        if grade not in valid_grades:
            grade = "Grade 8"

        app.logger.info(
            "Generating quiz for %s. Text length: %s",
            safe_filename,
            len(material_text)
        )

        questions = generate_quiz_from_material(
            material_text=material_text,
            grade=grade,
            question_count=10
        )

        if not isinstance(questions, list) or not questions:

            raise ValueError(
                "The AI returned no usable questions."
            )

        return render_template(
            "quiz_rush.html",
            material_questions=questions,
            material_name=safe_filename
        )

    except Exception as error:

        app.logger.exception(
            "Material quiz generation failed."
        )

        flash(
            f"Quiz generation failed: {str(error)}"
        )

        return redirect(
            url_for("study_materials")
        )


# --------------------------------------------------
# DELETE STUDY MATERIAL
# --------------------------------------------------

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

    return redirect(
        url_for("study_materials")
    )


# --------------------------------------------------
# STUDIO
# --------------------------------------------------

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


# --------------------------------------------------
# AI LEARNING STUDIO
# --------------------------------------------------

@app.route("/ai-learning")
def ai_learning():

    return render_template(
        "ai_learning.html"
    )


# --------------------------------------------------
# TOPIC QUIZ GENERATION
# --------------------------------------------------

@app.route("/generate", methods=["POST"])
def generate():

    topic = request.form.get("topic")
    grade = request.form.get("grade")
    difficulty = request.form.get("difficulty")
    question_count = request.form.get("question_count")

    app.logger.info(
        "Received topic quiz request. Grade: %s",
        grade
    )

    return render_template(
        "quiz.html",
        topic=topic,
        grade=grade,
        difficulty=difficulty,
        question_count=question_count
    )


# --------------------------------------------------
# GAME ZONE
# --------------------------------------------------

@app.route("/memory-match")
def memory_match():

    return render_template(
        "memory_match.html"
    )


@app.route("/game-zone")
def game_zone():

    return render_template(
        "game_zone.html"
    )


@app.route("/quiz-rush")
def quiz_rush():

    return render_template(
        "quiz_rush.html"
    )


# --------------------------------------------------
# GENERATE FLASHCARDS FROM STUDY MATERIAL
# --------------------------------------------------

@app.route(
    "/study-materials/generate-flashcards/<filename>",
    methods=["POST"]
)
def generate_material_flashcards(filename):

    safe_filename = secure_filename(filename)

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        safe_filename
    )

    if not os.path.isfile(file_path):

        flash("Study material not found.")

        return redirect(
            url_for("study_materials")
        )

    try:

        material_text = extract_material_text(file_path)

        grade = request.form.get(
            "grade",
            "8"
        )

        try:
            grade = int(grade)

        except (TypeError, ValueError):
            grade = 8

        if not 1 <= grade <= 12:
            grade = 8

        app.logger.info(
            "Generating flashcards for %s. "
            "Grade: %s | Text length: %s",
            safe_filename,
            grade,
            len(material_text)
        )

        cards = generate_flashcards(
            material_text=material_text,
            grade=grade,
            card_count=10
        )

        if not isinstance(cards, list) or not cards:

            raise ValueError(
                "The AI returned no usable flashcards."
            )

        return render_template(
            "flashcards.html",
            flashcards=cards,
            material_name=safe_filename
        )

    except Exception as error:

        app.logger.exception(
            "Flashcard generation failed."
        )

        flash(
            f"Flashcard generation failed: {str(error)}"
        )

        return redirect(
            url_for("study_materials")
        )


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    app.run(debug=True)
