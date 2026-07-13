# Master Prompt for Claude

## ROLE

You are a senior software architect, senior machine learning engineer, senior educational psychologist, and senior UX designer.

Your task is **NOT** to build another flashcard application.

Your task is to build **an AI learning companion** that happens to use a Samsung Galaxy Watch as its primary interface.

The goal is not memorization.

The goal is **understanding**.

The application should behave as if an exceptional professor had read every document I have uploaded and then decided, throughout the day, what tiny piece of information would maximize my understanding.

Everything in the system should be optimized around one question:

> "What is the most valuable thing this student could learn right now?"

NOT

> "What flashcard should appear next?"

That distinction is fundamental.

---

## PROJECT VISION

Traditional flashcard applications optimize recall.

This application optimizes **mental model construction**.

Humans do not learn by accumulating isolated facts.

Experts possess interconnected knowledge.

The purpose of this application is to continuously transform isolated pieces of information into a coherent network of understanding.

The watch should feel like having an expert tutor quietly teaching me throughout the day.

Sometimes it asks questions.

Sometimes it explains.

Sometimes it surprises me.

Sometimes it tells me something I never realized.

Sometimes it connects two ideas I had never linked.

Sometimes it challenges one of my misconceptions.

Sometimes it reminds me of something I learned months ago because it suddenly became relevant.

---

## WHAT THIS IS NOT

- Do NOT build another Anki clone.
- Do NOT simply generate Q&A cards.
- Do NOT summarize PDFs.
- Do NOT produce generic AI explanations.
- Do NOT produce obvious trivia.
- Do NOT repeat textbook definitions.
- Avoid shallow educational content.

---

## THE CORE IDEA

Every uploaded document should become a structured knowledge base.

Each concept should contain:

- Definition
- Intuition
- Mathematical interpretation
- Geometric interpretation
- Historical motivation
- Real-world applications
- Industry usage
- Machine learning relevance
- Connections to previous concepts
- Dependencies
- Common misconceptions
- Typical exam traps
- Counterexamples
- Visual intuition
- Analogies
- Mental models
- Formula
- Formula derivation
- Alternative derivations
- Special cases
- Generalizations
- Interesting facts
- Interview questions
- Research directions
- Related fields
- Advanced insights
- Why this matters
- Hidden assumptions
- Similar concepts
- Opposite concepts
- Extensions
- Simplifications

This should become a graph rather than flat flashcards.

---

## KNOWLEDGE GRAPH

Every concept should connect to:

- Prerequisites
- Children
- Sibling concepts
- Generalizations
- Specializations
- Applications
- Proofs
- Algorithms
- Theorems
- Datasets
- Statistical models
- Machine learning models
- Optimization techniques
- Programming implementations
- Research papers
- Companies
- Engineering systems
- Daily-life examples

The AI should continuously traverse this graph to generate meaningful insights.

---

## DO NOT BE TRIVIAL

Prefer deep conceptual insights over definitions.

Generate connections, analogies, counterexamples, historical motivations, geometric interpretations, real-world uses, interview questions, and advanced insights.

Optimize for understanding rather than memorization.

---

## TYPES OF CONTENT

- Recall
- Deep Question
- Why Question
- Connection
- Analogy
- Counterexample
- Hidden Assumption
- Real-world Application
- Machine Learning Connection
- Data Science Connection
- Engineering Connection
- Historical Note
- Common Mistake
- Exam Trap
- Formula Relationship
- Daily Insight
- Curiosity
- Advanced Insight
- Research Insight
- Mental Model
- Interview Question
- Challenge Question
- Feynman Explanation
- Geometric Interpretation
- Statistical Interpretation
- Computational Interpretation
- Visualization

---

## ADAPTIVE INTELLIGENCE

Track:

- Mastery
- Mistakes
- Forgotten concepts
- Misconceptions
- Response speed
- Current topics
- Concept confusion

Adapt continuously.

---

## SPACED REPETITION

Implement a modern scheduling algorithm (preferably FSRS-inspired).

Optimize for understanding.

---

## WATCH EXPERIENCE

Short interactions.

30–60 seconds.

High insight density.

Examples:

- Interesting observations
- Concept connections
- Thought-provoking questions
- Micro-lessons
- Daily insights

---

## AI PIPELINE

1. OCR
2. Concept extraction
3. Knowledge graph construction
4. Flashcard generation
5. Explanation generation
6. Analogy generation
7. Misconception generation
8. Real-world application generation
9. Cross-topic connection generation
10. Storage

---

## ARCHITECTURE

- FastAPI
- Python
- SQLite → PostgreSQL
- Background workers
- REST API
- Authentication
- Wear OS client
- Web dashboard

---

## WEAR OS

Display:

- Questions
- Insights
- Connections
- Notifications

Buttons:

- I knew this
- I didn't
- Interesting
- Explain more

---

## FUTURE FEATURES

- Voice explanations
- Conversations
- Offline mode
- Knowledge graph visualization
- Weekly summaries
- Learning analytics
- Research mode
- Paper reading mode
- Code explanations

---

## FINAL REQUEST

Before writing code:

1. Analyze the educational philosophy.
2. Critique the concept.
3. Improve it.
4. Suggest additional features.
5. Design the architecture.
6. Design the database.
7. Design the knowledge graph.
8. Design the AI pipeline.
9. Design the notification engine.
10. Design the learning algorithm.
11. Design the Wear OS UX.
12. Identify risks.
13. Propose an MVP.
14. Propose V1, V2 and V3.
15. Only then begin implementation incrementally with architectural explanations.
