
const gameGrid = document.getElementById("mm-grid");
const movesDisplay = document.getElementById("mm-moves");
const timerDisplay = document.getElementById("mm-timer");
const restartButton = document.getElementById("mm-restart");
const winMessage = document.getElementById("mm-win");

const symbols = [
    "🚀", "🧠", "🎮", "⚡",
    "🌙", "💎", "🎯", "🪐"
];

let cards = [];
let flippedCards = [];
let matchedPairs = 0;
let moves = 0;
let seconds = 0;
let timerInterval = null;
let gameStarted = false;
let lockBoard = false;

function startTimer() {
    if (gameStarted) return;

    gameStarted = true;

    timerInterval = setInterval(() => {
        seconds++;

        const minutes = Math.floor(seconds / 60);
        const remainingSeconds = seconds % 60;

        timerDisplay.textContent =
            `${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(2, "0")}`;
    }, 1000);
}

function createCards() {
    cards = [...symbols, ...symbols]
        .sort(() => Math.random() - 0.5);

    gameGrid.innerHTML = "";

    cards.forEach((symbol, index) => {
        const card = document.createElement("button");

        card.className = "mm-card";
        card.type = "button";
        card.dataset.symbol = symbol;
        card.dataset.index = index;
        card.textContent = "?";
        card.setAttribute("aria-label", "Hidden card");

        card.addEventListener("click", () => flipCard(card));

        gameGrid.appendChild(card);
    });
}

function flipCard(card) {
    if (
        lockBoard ||
        card.classList.contains("mm-flipped") ||
        card.classList.contains("mm-matched")
    ) {
        return;
    }

    startTimer();

    card.classList.add("mm-flipped");
    card.textContent = card.dataset.symbol;
    card.setAttribute("aria-label", card.dataset.symbol);

    flippedCards.push(card);

    if (flippedCards.length === 2) {
        moves++;
        movesDisplay.textContent = moves;

        checkMatch();
    }
}

function checkMatch() {
    const [first, second] = flippedCards;

    if (first.dataset.symbol === second.dataset.symbol) {
        first.classList.add("mm-matched");
        second.classList.add("mm-matched");

        matchedPairs++;
        flippedCards = [];

        if (matchedPairs === symbols.length) {
            endGame();
        }

        return;
    }

    lockBoard = true;

    setTimeout(() => {
        flippedCards.forEach(card => {
            card.classList.remove("mm-flipped");
            card.textContent = "?";
            card.setAttribute("aria-label", "Hidden card");
        });

        flippedCards = [];
        lockBoard = false;
    }, 850);
}

function endGame() {
    clearInterval(timerInterval);

    winMessage.hidden = false;
    winMessage.textContent =
        `YOU WON! ${moves} MOVES · ${timerDisplay.textContent}`;
}

function restartGame() {
    clearInterval(timerInterval);

    flippedCards = [];
    matchedPairs = 0;
    moves = 0;
    seconds = 0;
    gameStarted = false;
    lockBoard = false;

    movesDisplay.textContent = "0";
    timerDisplay.textContent = "00:00";

    winMessage.hidden = true;
    winMessage.textContent = "";

    createCards();
}

restartButton.addEventListener("click", restartGame);

createCards();
