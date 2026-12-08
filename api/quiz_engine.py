
import os
import json
from google import genai
from google.genai import types


MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")


def get_client():
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("Gemini API key is not configured.")

    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=120000,
            retry_options=types.HttpRetryOptions(
                attempts=1
            )
        )
    )


def validate_questions(response, question_count):

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    result = json.loads(response.text)
    questions = result.get("questions", [])

    if not isinstance(questions, list):
        raise ValueError("Gemini returned an invalid question list.")

    if len(questions) != question_count:
        raise ValueError("AI returned an incorrect number of questions.")

    for question in questions:

        if not isinstance(question, dict):
            raise ValueError("An invalid question was returned.")

        if not isinstance(question.get("options"), list):
            raise ValueError("Invalid answer options.")

        if len(question["options"]) != 4:
            raise ValueError("Each question must have four options.")

        if question.get("answer") not in question["options"]:
            raise ValueError("Invalid correct answer.")

        if not question.get("question") or not question.get("explanation"):
            raise ValueError("Question information is incomplete.")

    return questions


def generate_quiz(topic, grade, difficulty, question_count):

    if not isinstance(question_count, int) or not 1 <= question_count <= 20:
        raise ValueError("Question count must be between 1 and 20.")

    client = get_client()

    prompt = f"""
    Create exactly {question_count} educational multiple-choice questions.

    Topic: {topic}
    Student's academic level: {grade}
    Difficulty: {difficulty}

    IMPORTANT:
    - Adapt every question to the selected grade level.
    - Use vocabulary, concepts and explanations appropriate for {grade}.
    - Do not make questions unnecessarily advanced or too elementary.
    - Match the requested difficulty while staying within the student's grade-level curriculum.
    - Test understanding and application, not just memorisation.

    Return a JSON object with this structure:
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

    Rules:
    - Exactly four options per question.
    - Only one correct answer.
    - The answer must exactly match one of the options.
    - Questions must be factually accurate.
    - Match the requested difficulty.
    - Keep explanations short and understandable.
    - Do not include markdown or text outside the JSON.
    """

    print("GEMINI MODEL IN USE:", MODEL_NAME)

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.4
        )
    )

    return validate_questions(response, question_count)


def generate_quiz_from_material(material_text, grade, question_count=10):

    if not isinstance(question_count, int) or not 1 <= question_count <= 20:
        raise ValueError("Question count must be between 1 and 20.")

    if not material_text or not material_text.strip():
        raise ValueError("The PDF does not contain readable text.")

    # Limit PDF content to reduce request size.
    material_text = material_text[:12000]

    print("PDF TEXT LENGTH:", len(material_text))
    print("GEMINI MODEL IN USE:", MODEL_NAME)

    client = get_client()

    prompt = f"""
    You are generating a study quiz from an uploaded educational document.

    Student's academic level: {grade}
    Number of questions required: {question_count}

    DOCUMENT CONTENT:
    ---
    {material_text}
    ---

    IMPORTANT RULES:
    - Use the document as the sole source of factual information.
    - Do not introduce facts that are not supported by the document.
    - Do not invent information if the document is unclear.
    - Adapt the vocabulary to the student's academic level.
    - Test understanding and application, not just memorisation.
    - Avoid duplicate or repetitive questions.

    Return a JSON object with this structure:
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

    RULES:
    - Generate exactly {question_count} questions.
    - Exactly four options per question.
    - Only one correct answer.
    - The answer must exactly match one option.
    - Keep explanations short and understandable.
    - Return JSON only.
    """

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.4
        )
    )

    return validate_questions(response, question_count)
