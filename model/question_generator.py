import fitz
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import torch
import random
from transformers import T5Tokenizer

tokenizer = T5Tokenizer.from_pretrained("mrm8488/t5-base-finetuned-question-generation-ap", use_fast=False)

model = AutoModelForSeq2SeqLM.from_pretrained("mrm8488/t5-base-finetuned-question-generation-ap")

def extract_text_from_pdf(path):
    doc = fitz.open(path)
    full_text = ""
    for page in doc:
        full_text += page.get_text()
    return full_text

def generate_question_answer(sentence):
    input_text = f"generate question: {sentence.strip()}"
    input_ids = tokenizer.encode(input_text, return_tensors="pt", max_length=512, truncation=True)
    output = model.generate(input_ids, max_length=64, num_beams=4, early_stopping=True)
    question = tokenizer.decode(output[0], skip_special_tokens=True)

    # Use full sentence as answer (can be improved with answer extraction later)
    answer = sentence.strip().split('.')[0]
    return question, answer

def generate_distractors(correct_answer, n=3):
    distractors = set()
    words = correct_answer.split()
    common = ["encryption", "firewall", "phishing", "spoofing", "malware", "authentication", "hacking"]

    while len(distractors) < n:
        fake = correct_answer
        for w in random.sample(words, min(2, len(words))):
            fake = fake.replace(w, random.choice(common), 1)
        if fake != correct_answer:
            distractors.add(fake)
    return list(distractors)
