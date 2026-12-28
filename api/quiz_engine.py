
import os
import json
import time
import logging
import re

from google import genai
from google.genai import types


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

logger = logging.getLogger(__name__)

MAX_MATERIAL_CHARS = 30000
MAX_RETRIES = 3

RETRYABLE_ERRORS = (
    "429",
    "500",
    "502",
    "503",
    "504",
    "RESOURCE_EXHAUSTED",
    "UNAVAILABLE",
    "INTERNAL",
)


# --------------------------------------------------
# GEMINI CLIENT
# --------------------------------------------------

def get_client():
    """Create and return the Gemini API client."""

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing.")

    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=120000
        )
    )


# --------------------------------------------------
# TEXT CLEANING
# --------------------------------------------------

def clean_material_text(material_text):
    """Clean and limit extracted study material."""

    if not isinstance(material_text, str):
        raise ValueError("Study material must be text.")

    material_text = material_text.replace("\x00", "")
    material_text = re.sub(r"[ \t]+", " ", material_text)
    material_text = re.sub(r"\n{3,}", "\n\n", material_text)
    material_text = material_text.strip()

    if not material_text:
        raise ValueError(
            "The uploaded material contains no readable text."
        )

    return material_text[:MAX_MATERIAL_CHARS]


# --------------------------------------------------
# GEMINI REQUEST WITH RETRIES
# --------------------------------------------------

def generate_with_retry(prompt):
    """Generate content and retry temporary Gemini failures."""

    client = get_client()

    for attempt in range(MAX_RETRIES):

        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.4
                )
            )

            if not response or not response.text:
                raise ValueError(
                    "Gemini returned an empty response."
                )

            return response

        except Exception as error:

            error_message = str(error).upper()

            retryable = any(
                code in error_message
                for code in RETRYABLE_ERRORS
            )

            if not retryable or attempt == MAX_RETRIES - 1:
                logger.exception(
                    "Gemini generation failed."
                )
                raise

            wait_time = 2 ** (attempt + 1)

            logger.warning(
                "Temporary Gemini error. "
                "Retrying in %s seconds. Attempt %s/%s.",
                wait_time,
                attempt + 1,
                MAX_RETRIES
            )

            time.sleep(wait_time)

    raise RuntimeError("Gemini generation failed.")


# --------------------------------------------------
# JSON PARSING
# --------------------------------------------------

def parse_json_response(response):

    if not response or not response.text:
        raise ValueError("Gemini returned an empty response.")

    try:
        return json.loads(response.text)

    except json.JSONDecodeError as error:
        raise ValueError(
            "Gemini returned invalid JSON."
        ) from error


# --------------------------------------------------
# QUIZ RESPONSE VALIDATION
# --------------------------------------------------

def validate_questions(response, question_count):

    result = parse_json_response(response)

    if not isinstance(result, dict):
        raise ValueError("Invalid quiz response format.")

    questions = result.get("questions")

    if not isinstance(questions, list):
        raise ValueError("Invalid question list.")

    if len(questions) != question_count:
        raise ValueError(
            f"Expected {question_count} questions, "
            f"but received {len(questions)}."
        )

    for index, question in enumerate(questions, start=1):

        if not isinstance(question, dict):
            raise ValueError(
                f"Question {index} has an invalid format."
            )

        question_text = question.get("question")
        options = question.get("options")
        answer = question.get("answer")
        explanation = question.get("explanation")

        if not isinstance(question_text, str) or not question_text.strip():
            raise ValueError(
                f"Question {index} is missing its text."
            )

        if not isinstance(options, list) or len(options) != 4:
            raise ValueError(
                f"Question {index} must have four options."
            )

        if not all(
            isinstance(option, str) and option.strip()
            for option in options
        ):
            raise ValueError(
                f"Question {index} has invalid options."
            )

        if len(set(options)) != 4:
            raise ValueError(
                f"Question {index} has duplicate options."
            )

        if answer not in options:
            raise ValueError(
                f"Question {index} has an invalid answer."
            )

        if not isinstance(explanation, str) or not explanation.strip():
            raise ValueError(
                f"Question {index} is missing its explanation."
            )

    return questions


# --------------------------------------------------
# SHARED QUIZ GENERATOR
# --------------------------------------------------

def generate_questions(prompt, question_count):

    if (
        not isinstance(question_count, int)
        or not 1 <= question_count <= 20
    ):
        raise ValueError(
            "Question count must be between 1 and 20."
        )

    response = generate_with_retry(prompt)

    return validate_questions(
        response,
        question_count
    )


# --------------------------------------------------
# TOPIC-BASED QUIZ GENERATION
# --------------------------------------------------

def generate_quiz(
    topic,
    grade,
    difficulty,
    question_count
):

    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("Please enter a valid quiz topic.")

    prompt = f"""
You are an educational quiz generator.

Generate a quiz for a student in grade {grade}.

Topic: {topic}
Difficulty: {difficulty}
Number of questions: {question_count}

RULES:
- Generate exactly {question_count} multiple-choice questions.
- Match the difficulty to the student's grade and selected level.
- Each question must have exactly four distinct options.
- Only one option must be correct.
- The answer must exactly match one of the four options.
- Include a short, accurate explanation.
- Avoid repeated questions.
- Make questions educational and meaningful.
- Return valid JSON only.

Use this exact JSON structure:

{{
    "questions": [
        {{
            "question": "Question text",
            "options": [
                "Option A",
                "Option B",
                "Option C",
                "Option D"
            ],
            "answer": "Exact correct option",
            "explanation": "Short explanation"
        }}
    ]
}}
"""

    return generate_questions(
        prompt,
        question_count
    )


# --------------------------------------------------
# QUIZ FROM UPLOADED MATERIAL
# --------------------------------------------------

def generate_quiz_from_material(
    material_text,
    grade,
    question_count=10
):

    material_text = clean_material_text(material_text)

    prompt = f"""
You are an educational quiz generator.

Create a quiz using the uploaded study material.

Student grade: {grade}
Number of questions: {question_count}

DOCUMENT CONTENT:
-----------------
{material_text}
-----------------

IMPORTANT RULES:
- Use the document as the sole source of factual information.
- Do not introduce unsupported facts.
- Do not invent information if the document is unclear.
- Match the vocabulary to the student's grade.
- Test understanding and application, not just memorisation.
- Avoid duplicate or repetitive questions.
- Generate exactly {question_count} questions.
- Each question must have exactly four distinct options.
- Only one option must be correct.
- The answer must exactly match one of the options.
- Include a short explanation based on the document.
- Return valid JSON only.

Use this exact JSON structure:

{{
    "questions": [
        {{
            "question": "Question text",
            "options": [
                "Option A",
                "Option B",
                "Option C",
                "Option D"
            ],
            "answer": "Exact correct option",
            "explanation": "Short explanation based on the document"
        }}
    ]
}}
"""

    return generate_questions(
        prompt,
        question_count
    )


# --------------------------------------------------
# FLASHCARD RESPONSE VALIDATION
# --------------------------------------------------

def validate_flashcards(response, card_count):

    result = parse_json_response(response)

    if not isinstance(result, dict):
        raise ValueError(
            "Invalid flashcard response format."
        )

    cards = result.get("flashcards")

    if not isinstance(cards, list):
        raise ValueError(
            "Gemini did not return a valid flashcard list."
        )

    if len(cards) != card_count:
        raise ValueError(
            f"Expected {card_count} flashcards, "
            f"but received {len(cards)}."
        )

    for index, card in enumerate(cards, start=1):

        if not isinstance(card, dict):
            raise ValueError(
                f"Flashcard {index} has an invalid format."
            )

        question = card.get("question")
        answer = card.get("answer")

        if not isinstance(question, str) or not question.strip():
            raise ValueError(
                f"Flashcard {index} is missing its question."
            )

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError(
                f"Flashcard {index} is missing its answer."
            )

    return cards


# --------------------------------------------------
# AI FLASHCARD GENERATION
# --------------------------------------------------

def generate_flashcards(
    material_text,
    grade,
    card_count=10
):
    """Generate flashcards strictly from uploaded material."""

    material_text = clean_material_text(material_text)

    if (
        not isinstance(card_count, int)
        or not 5 <= card_count <= 20
    ):
        raise ValueError(
            "Card count must be between 5 and 20."
        )

    try:
        grade = int(grade)
    except (TypeError, ValueError):
        grade = 8

    if not 1 <= grade <= 12:
        grade = 8

    prompt = f"""
You are NeuroCyte, an educational flashcard generator.

Create exactly {card_count} useful flashcards
for a Grade {grade} student.

Use ONLY the information in the supplied study material.
Do not invent facts or introduce unsupported information.
Keep questions clear and answers concise.
Avoid duplicate cards.
Match vocabulary to the student's grade.
Make each card test one important concept.

STUDY MATERIAL:
----------------
{material_text}
----------------

Return valid JSON only, using this exact structure:

{{
    "flashcards": [
        {{
            "question": "A clear question",
            "answer": "A concise, accurate answer"
        }}
    ]
}}
"""

    response = generate_with_retry(prompt)

    return validate_flashcards(
        response,
        card_count
    )
