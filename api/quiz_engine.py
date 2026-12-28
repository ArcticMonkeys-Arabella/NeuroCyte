
import os
import json

from google import genai
from google.genai import types


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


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
# RESPONSE VALIDATION
# --------------------------------------------------

def validate_questions(response, question_count):
    """Parse and validate Gemini's generated questions."""

    if not response or not response.text:
        raise ValueError("Gemini returned an empty response.")

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError as error:
        raise ValueError("Gemini returned invalid JSON.") from error

    if not isinstance(result, dict):
        raise ValueError("Invalid response format.")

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
            raise ValueError(f"Question {index} has an invalid format.")

        question_text = question.get("question")
        options = question.get("options")
        answer = question.get("answer")
        explanation = question.get("explanation")

        if not isinstance(question_text, str) or not question_text.strip():
            raise ValueError(f"Question {index} is missing its text.")

        if not isinstance(options, list) or len(options) != 4:
            raise ValueError(f"Question {index} must have four options.")

        if not all(isinstance(option, str) and option.strip() for option in options):
            raise ValueError(f"Question {index} has invalid options.")

        if len(set(options)) != 4:
            raise ValueError(f"Question {index} has duplicate options.")

        if answer not in options:
            raise ValueError(f"Question {index} has an invalid answer.")

        if not isinstance(explanation, str) or not explanation.strip():
            raise ValueError(f"Question {index} is missing its explanation.")

    return questions


# --------------------------------------------------
# SHARED QUIZ GENERATOR
# --------------------------------------------------

def generate_questions(prompt, question_count):
    """Send a prompt to Gemini and return validated questions."""

    if not isinstance(question_count, int) or not 1 <= question_count <= 20:
        raise ValueError("Question count must be between 1 and 20.")

    client = get_client()

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.4
        )
    )

    return validate_questions(response, question_count)


# --------------------------------------------------
# TOPIC-BASED QUIZ GENERATION
# --------------------------------------------------

def generate_quiz(topic, grade, difficulty, question_count):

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

    return generate_questions(prompt, question_count)


# --------------------------------------------------
# UPLOADED MATERIAL QUIZ GENERATION
# --------------------------------------------------

def generate_quiz_from_material(
    material_text,
    grade,
    question_count=10
):

    if not isinstance(material_text, str) or not material_text.strip():
        raise ValueError("The uploaded material contains no readable text.")

    # Prevent excessively large prompts.
    material_text = material_text[:50000]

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

    return generate_questions(prompt, question_count)



# --------------------------------------------------
# AI FLASHCARD GENERATION
# --------------------------------------------------

def generate_flashcards(material_text, grade, card_count=10):
    """Generate flashcards strictly from uploaded study material."""

    if not isinstance(material_text, str) or not material_text.strip():
        raise ValueError("No readable study material provided.")

    if not isinstance(card_count, int) or not 5 <= card_count <= 20:
        raise ValueError("Card count must be between 5 and 20.")

    material_text = material_text[:30000]

    prompt = f"""
You are NeuroCyte, an educational flashcard generator.

Create {card_count} useful flashcards for a Grade {grade} student.

Use ONLY the information in the supplied study material.
Do not invent facts or introduce unsupported information.
Keep questions clear and answers concise.
Avoid duplicate cards.
Match vocabulary to the student's grade.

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

    client = get_client()

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.4
        )
    )

    if not response or not response.text:
        raise ValueError("Gemini returned an empty response.")

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError as error:
        raise ValueError("Gemini returned invalid JSON.") from error

    cards = result.get("flashcards") if isinstance(result, dict) else None

    if not isinstance(cards, list) or len(cards) != card_count:
        raise ValueError("Invalid flashcard response.")

    for card in cards:
        if not isinstance(card, dict):
            raise ValueError("Invalid flashcard format.")

        if not isinstance(card.get("question"), str) or not card["question"].strip():
            raise ValueError("A flashcard is missing its question.")

        if not isinstance(card.get("answer"), str) or not card["answer"].strip():
            raise ValueError("A flashcard is missing its answer.")

    return cards
