import streamlit as st
import os
from dotenv import load_dotenv
from PyPDF2 import PdfReader
import google.generativeai as genai
import re
import random

# Load environment variables
load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# Function to extract PDF text
def extract_text_from_pdf(pdf_file):
    reader = PdfReader(pdf_file)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text
    return text

# Function to generate quiz using Gemini
def generate_quiz(text, num_quizzes):
    model = genai.GenerativeModel("gemini-2.5-flash")
    quizzes = []
    unique_questions = set()

    while len(quizzes) < num_quizzes:
        context = text[:3000]  # can expand if needed

        prompt = f"""
        Based on the following context, generate ONE multiple-choice quiz question with 4 options.
        
        STRICT Response Format:
        Question: [Q]
        A) [Option A]
        B) [Option B]
        C) [Option C]
        D) [Option D]
        Correct Answer: [A/B/C/D]
        
        Context: {context}
        """

        response = model.generate_content(prompt).text
        lines = response.split("\n")

        question = ""
        options = {}
        correct = ""

        for line in lines:
            line = line.strip()
            if line.startswith("Question:"):
                question = line.replace("Question:", "").strip()
            elif re.match(r"^[A-D]\)", line):
                options[line[0]] = line[3:].strip()
            elif line.startswith("Correct Answer:"):
                correct = line.replace("Correct Answer:", "").strip().upper()

        # Skip if format wrong or duplicate
        if not question or len(options) < 4 or correct not in options or question in unique_questions:
            continue

        # Shuffle options + remap correct answer
        items = list(options.items())
        random.shuffle(items)

        new_options = {}
        new_correct = ""

        # Reassign letters A-D after shuffle
        for new_letter, (old_letter, text) in zip(["A", "B", "C", "D"], items):
            new_options[new_letter] = text
            if old_letter == correct:
                new_correct = new_letter

        quizzes.append({"question": question, "options": new_options, "correct": new_correct})
        unique_questions.add(question)

    return quizzes


st.title("PDF Quiz Generator 📝")

uploaded_file = st.file_uploader("Upload PDF", type="pdf")
num_quizzes = st.number_input("Number of questions:", 1, 30, 5)

# 🔹 Initialize session state
if "quizzes" not in st.session_state:
    st.session_state.quizzes = None
if "submitted" not in st.session_state:
    st.session_state.submitted = False
if "score" not in st.session_state:
    st.session_state.score = 0
if "user_answers" not in st.session_state:
    st.session_state.user_answers = []

if st.button("Generate Quiz"):
    if uploaded_file is not None:
        text = extract_text_from_pdf(uploaded_file)
        st.session_state.quizzes = generate_quiz(text, num_quizzes)
        st.session_state.submitted = False
        st.session_state.score = 0
        st.session_state.user_answers = [None] * num_quizzes
    else:
        st.error("Please upload a PDF first")

quizzes = st.session_state.quizzes

# ✏️ Quiz Answering Interface
if quizzes and not st.session_state.submitted:
    with st.form("quiz_form"):
        for i, quiz in enumerate(quizzes):
            st.write(f"### Q{i+1}. {quiz['question']}")
            opt_values = [f"{k}) {quiz['options'][k]}" for k in quiz["options"].keys()]
            
            selection = st.radio("Choose:", opt_values, key=f"q_{i}")
            st.session_state.user_answers[i] = selection[0]

        if st.form_submit_button("Submit"):
            score = sum(
                1 for i, q in enumerate(quizzes)
                if st.session_state.user_answers[i] == q["correct"]
            )
            st.session_state.score = score
            st.session_state.submitted = True
            st.experimental_rerun()

# ✅ Show Results
if quizzes and st.session_state.submitted:
    st.subheader("✅ Results:")
    st.write(f"**Score: {st.session_state.score}/{len(quizzes)}**")

    for i, quiz in enumerate(quizzes):
        st.write(f"### Q{i+1}. {quiz['question']}")
        for letter, text in quiz["options"].items():
            display = f"{letter}) {text}"
            if letter == quiz["correct"]:
                st.markdown(f"<span style='color:green'>{display}</span>", unsafe_allow_html=True)
            elif letter == st.session_state.user_answers[i]:
                st.markdown(f"<span style='color:red'>{display}</span>", unsafe_allow_html=True)
            else:
                st.write(display)

    if st.button("Try Again"):
        st.session_state.submitted = False
        st.session_state.quizzes = None
        st.session_state.score = 0
        st.experimental_rerun()
