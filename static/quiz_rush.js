
const QUESTION_TIME = 15;

let questions = [];
let totalQuestions = 10;
let currentQuestion = 0;
let score = 0;
let xp = 0;
let streak = 0;
let timer = null;
let timeLeft = QUESTION_TIME;
let gameActive = false;

const materialQuestions = window.materialQuiz;
const isMaterialMode = Array.isArray(materialQuestions) &&
    materialQuestions.length > 0;

const roundText = document.getElementById("roundText");
const xpText = document.getElementById("xpText");
const streakText = document.getElementById("streakText");
const progressFill = document.getElementById("progressFill");
const timerText = document.getElementById("timerText");
const questionText = document.getElementById("questionText");
const optionsContainer = document.getElementById("optionsContainer");
const feedbackText = document.getElementById("feedbackText");
const startButton = document.getElementById("startButton");

// Prepare PDF mode
if (isMaterialMode) {
    questions = materialQuestions;
    totalQuestions = questions.length;

    const topicInput = document.getElementById("topicInput");
    const gradeInput = document.getElementById("gradeInput");

    if (topicInput) topicInput.style.display = "none";
    if (gradeInput) gradeInput.style.display = "none";

    startButton.textContent = "START PDF QUIZ →";
    questionText.textContent = "Your PDF challenge is ready!";
    feedbackText.textContent = window.materialName
        ? `Source: ${window.materialName}`
        : "Ready when you are!";
}

// Start or restart a quiz
async function startGame() {
    startButton.disabled = true;
    startButton.textContent = "LOADING...";

    feedbackText.textContent = "Preparing your challenge...";
    questionText.textContent = "Getting your questions ready...";

    try {
        if (isMaterialMode) {
            questions = materialQuestions;
        } else {
            const topic = document.getElementById("topicInput").value.trim();
            const grade = document.getElementById("gradeInput").value;

            if (!topic) {
                feedbackText.textContent = "Please enter a topic first!";
                startButton.disabled = false;
                startButton.textContent = "START RUSH →";
                return;
            }

            const response = await fetch("/api/generate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    topic: topic,
                    grade: grade,
                    difficulty: "Medium",
                    question_count: 10
                })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(data.error || "Could not generate questions.");
            }

            questions = data.quiz.questions;
        }

        if (!Array.isArray(questions) || questions.length === 0) {
            throw new Error("No questions were received.");
        }

        totalQuestions = questions.length;

        currentQuestion = 0;
        score = 0;
        xp = 0;
        streak = 0;
        gameActive = true;

        startButton.disabled = false;
        startButton.textContent = "PLAY AGAIN →";

        updateHUD();
        showQuestion();

    } catch (error) {
        console.error("Quiz Rush error:", error);

        questionText.textContent = "Oops! Something went wrong.";
        feedbackText.textContent = error.message;

        startButton.disabled = false;
        startButton.textContent = "TRY AGAIN →";
    }
}

// Display current question
function showQuestion() {
    clearInterval(timer);

    if (currentQuestion >= totalQuestions) {
        endGame();
        return;
    }

    const question = questions[currentQuestion];

    roundText.textContent =
        `${String(currentQuestion + 1).padStart(2, "0")} / ${totalQuestions}`;

    document.querySelector(".qr-question-label").textContent =
        `QUESTION ${String(currentQuestion + 1).padStart(2, "0")}`;

    questionText.textContent = question.question;
    feedbackText.textContent = "Choose your answer!";

    progressFill.style.width =
        `${(currentQuestion / totalQuestions) * 100}%`;

    optionsContainer.innerHTML = "";

    question.options.forEach((option, index) => {
        const button = document.createElement("button");
        button.className = "qr-option";
        button.dataset.option = option;

        const letter = document.createElement("span");
        letter.textContent = ["A", "B", "C", "D"][index];

        button.appendChild(letter);
        button.appendChild(document.createTextNode(` ${option}`));

        button.addEventListener("click", () => {
            selectAnswer(option, button);
        });

        optionsContainer.appendChild(button);
    });

    timeLeft = QUESTION_TIME;
    timerText.textContent = timeLeft;

    gameActive = true;
    startTimer();
}

// Countdown timer
function startTimer() {
    timer = setInterval(() => {
        timeLeft--;
        timerText.textContent = timeLeft;

        if (timeLeft <= 0) {
            clearInterval(timer);
            handleTimeout();
        }
    }, 1000);
}

// Check selected answer
function selectAnswer(selectedOption, selectedButton) {
    if (!gameActive) return;

    clearInterval(timer);
    gameActive = false;

    const question = questions[currentQuestion];
    const buttons = optionsContainer.querySelectorAll(".qr-option");

    buttons.forEach(button => {
        button.disabled = true;

        if (button.dataset.option === question.answer) {
            button.classList.add("correct");
        }
    });

    if (selectedOption === question.answer) {
        score++;
        streak++;
        xp += 10;

        selectedButton.classList.add("correct");
        feedbackText.textContent = "CORRECT! +10 XP ⚡";
    } else {
        streak = 0;
        selectedButton.classList.add("wrong");
        feedbackText.textContent =
            `Not quite! ${question.explanation}`;
    }

    updateHUD();
    setTimeout(nextQuestion, 1800);
}

// Handle unanswered questions
function handleTimeout() {
    if (!gameActive) return;

    gameActive = false;
    streak = 0;

    const question = questions[currentQuestion];
    const buttons = optionsContainer.querySelectorAll(".qr-option");

    buttons.forEach(button => {
        button.disabled = true;

        if (button.dataset.option === question.answer) {
            button.classList.add("correct");
        }
    });

    feedbackText.textContent =
        `TIME'S UP! ${question.explanation}`;

    updateHUD();
    setTimeout(nextQuestion, 1800);
}

// Move to next question
function nextQuestion() {
    currentQuestion++;
    showQuestion();
}

// Update XP, streak and score
function updateHUD() {
    xpText.textContent = String(xp).padStart(3, "0");
    streakText.textContent = `${streak} 🔥`;

    progressFill.style.width =
        `${(currentQuestion / totalQuestions) * 100}%`;
}

// Display final results
function endGame() {
    gameActive = false;
    clearInterval(timer);

    progressFill.style.width = "100%";
    questionText.textContent = "RUSH COMPLETE!";

    optionsContainer.innerHTML = "";

    feedbackText.textContent =
        `You scored ${score}/${totalQuestions} and earned ${xp} XP!`;

    timerText.textContent = "DONE";

    startButton.disabled = false;
    startButton.textContent = "PLAY AGAIN →";
}

// Connect start button
startButton.addEventListener("click", startGame);
