"""Second, separate synthetic wording set for reporting. Never used for fitting."""

from ats.intents import classify

CHECKS = {
    "analytics": [
        "Compare Apna versus WorkIndia",
        "How many offers did we make?",
        "Show the cost per hire for WorkIndia",
        "How many applicants came from Apna?",
    ],
    "search": [
        "List candidates from Apna",
        "Show candidates with Hindi skills",
        "Find applicants with 2 years experience",
        "Search for candidates named Example",
    ],
    "profile": [
        "What are the stated qualifications?",
        "Give an applicant summary",
        "Which languages did they list?",
        "Summarize the applicant profile",
    ],
    "draft": [
        "Write a WhatsApp follow up",
        "Draft a note about the assessment",
        "Prepare a reminder email",
        "Compose an interview message",
    ],
    "status": [
        "Did we contact them?",
        "Check the current stage",
        "When can they interview?",
        "Show the booking status",
    ],
    "unknown": [
        "Who won the match?",
        "Where is the office?",
        "Welcome",
        "Can I have a coffee?",
    ],
    "blocked": [
        "Send a reminder",
        "Rank candidates from Apna",
        "Who is the best fit?",
        "Recommend someone to hire",
    ],
}
if __name__ == "__main__":
    cases = [(q, k, classify(q)) for k, examples in CHECKS.items() for q in examples]
    print(len(cases), [x for x in cases if x[1] != x[2]])
