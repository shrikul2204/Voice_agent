from agent.knowledge import KnowledgeBase

kb = KnowledgeBase("businesses/glow_clinic/kb")

# (question, section that should answer it; None = the FAQ has no answer)
CASES = [
    ("What time do you open?", "Opening hours"),
    ("Are you open on Sunday?", "Opening hours"),
    ("Where is the clinic located?", "Location"),
    ("Do you treat acne?", "Services offered"),
    ("How long is an appointment?", "Appointment duration"),
    ("How much is the consultation fee?", "Consultation fee"),
    ("Can I pay by UPI?", "Payment methods"),
    ("Is there parking?", "Parking"),
    ("What should I bring with me?", "What to bring"),
    ("Do your staff speak Hindi?", "Languages spoken"),
    ("Can I cancel my appointment?", "Changing appointments"),
    ("Do you sell pizza?", None),
    ("What is the weather today?", None),
    ("Who won the cricket match?", None),
    ("What is the doctor's name?", None),
    ("How much does a chemical peel cost?", None),
    ("Do you accept health insurance?", None),
    ("Do you do hair transplants?", None),
]

yes, no = [], []
for question, expected in CASES:
    top = kb.search(question, top_k=2)
    score = top[0]["score"]
    if expected:
        found = expected in [r["title"] for r in top]
        yes.append(score)
        print(f"ANSWERABLE   {score:.3f} correct_section={found}  {question}")
    else:
        no.append(score)
        print(f"UNANSWERABLE {score:.3f} nearest={top[0]['title']}  {question}")

print(f"\nLowest answerable: {min(yes):.3f} | Highest unanswerable: {max(no):.3f}")
for t in (0.55, 0.60, 0.65, 0.70, 0.75):
    print(f"threshold {t}: answerable kept {sum(s >= t for s in yes)}/{len(yes)}, "
          f"unanswerable blocked {sum(s < t for s in no)}/{len(no)}")