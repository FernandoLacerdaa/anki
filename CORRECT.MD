```markdown
# UX & STABILITY SPRINT
## Production Polish for the Wear OS Experience

# ROLE

You are joining a mature AI learning platform with a stable architecture, extensive automated tests, and a functional Wear OS application.

This is **not** a feature sprint.

This is a **quality, usability, and stability sprint**.

Assume the core architecture is correct.

Your responsibility is to refine the existing implementation until it feels like a polished production application.

Do not redesign the system.

Do not introduce unnecessary abstractions.

Do not increase complexity without a measurable benefit.

Whenever possible, simplify the implementation.

Every modification should improve one or more of the following:

- usability
- maintainability
- educational quality
- responsiveness
- reliability

---

# ENGINEERING PRINCIPLE

Before implementing **any** change:

1. Identify the real root cause.
2. Verify your hypothesis by inspecting the implementation.
3. Fix the underlying problem.
4. Only then implement the solution.

Do **not** patch symptoms.

Do **not** stack additional layers of logic on top of existing code.

Do **not** introduce workarounds if the underlying issue can be fixed properly.

Whenever possible:

- simplify the code
- reduce state complexity
- eliminate duplicated logic
- remove obsolete code
- improve maintainability

Prefer clean engineering over clever engineering.

---

# PRODUCT PHILOSOPHY

The application should feel like a premium educational product.

The watch should never feel cluttered.

Every interaction should have a clear educational purpose.

If a feature does not significantly improve learning,

remove it.

Less is better.

---

# TASK 1 — REMOVE UNNECESSARY INTERACTIONS

Remove the following actions completely:

• Too Easy

• Too Difficult

• Save For Later

These controls increase cognitive load without providing enough educational value.

Remove:

- UI components
- callbacks
- ViewModel logic
- state
- backend endpoints (if no longer needed)
- tests related exclusively to these features

Clean the implementation rather than simply hiding the buttons.

Review the rest of the interface and identify any additional interactions that no longer justify their existence.

Favor simplicity.

---

# TASK 2 — FIX MATHEMATICAL RENDERING

This is currently one of the most important usability problems.

Mathematical expressions are not rendered correctly.

LaTeX is often displayed as raw text or partially broken.

This makes mathematical content difficult or impossible to read.

Investigate the complete rendering pipeline.

Determine exactly where mathematical notation is being degraded.

Possible causes include:

- parsing
- escaping
- markdown rendering
- JSON serialization
- API formatting
- Compose rendering
- text preprocessing

Do not assume the problem is in the UI.

Find the real source.

The application should correctly display:

- inline equations
- display equations
- fractions
- superscripts
- subscripts
- Greek symbols
- summations
- matrices
- vectors
- limits
- integrals
- optimization notation
- probability notation
- statistical notation
- piecewise equations

Use an appropriate rendering strategy compatible with Wear OS.

Avoid heavy dependencies unless absolutely necessary.

If rendering results can be cached,

cache them.

The solution should remain lightweight.

---

# TASK 3 — FIX STUDY SPACE NAVIGATION

There is a reproducible navigation bug.

Current behavior:

Open app

↓

Open Study Space

↓

Return to Library

↓

Open another Study Space

↓

Nothing happens

This is incorrect.

Investigate the root cause.

Potential areas include:

- Navigation Compose
- NavController
- ViewModel lifecycle
- remember
- rememberSaveable
- state restoration
- coroutine lifecycle
- shared ViewModels
- repository caching
- state synchronization

Do not implement a workaround.

Fix the architectural cause.

The user should be able to switch between Study Spaces indefinitely without restarting the application.

---

# TASK 4 — REVIEW THE ENTIRE WEAR EXPERIENCE

While implementing the fixes above,

perform a complete usability review.

Search for opportunities to improve:

- scrolling
- spacing
- typography
- touch targets
- loading states
- animations
- readability
- information density
- navigation clarity
- battery usage
- network efficiency

Implement only improvements that provide measurable value.

Avoid feature creep.

---

# TASK 5 — PERFORMANCE

Performance is a product requirement.

The watch should always feel responsive.

Review the implementation looking for unnecessary work.

Prefer:

- caching
- lazy loading
- memoization
- background processing
- lightweight payloads
- efficient recomposition
- minimal allocations

Avoid:

- repeated parsing
- repeated rendering
- unnecessary LLM requests
- blocking UI threads
- duplicate state
- unnecessary recompositions
- expensive graph traversals during interaction

If a simpler implementation is also faster,

prefer it.

---

# TASK 6 — CODEBASE CLEANUP

Treat this sprint as an opportunity to improve the implementation.

Look for:

- dead code
- obsolete classes
- duplicated logic
- unused state
- unnecessary abstractions
- poor naming
- unnecessary complexity

Remove technical debt whenever it can be done safely.

Leave the codebase cleaner than you found it.

---

# TASK 7 — TESTING

Before considering the sprint complete:

Add automated tests covering:

- mathematical rendering
- repeated Study Space navigation
- removed UI actions
- regression scenarios

Run the entire test suite.

All previous tests must continue to pass.

No regressions are acceptable.

---

# FINAL REVIEW

Before finishing implementation,

perform one final engineering review.

Ask yourself:

- Is this solution simpler than before?
- Is it easier to maintain?
- Did I solve the root cause instead of masking symptoms?
- Is there any unnecessary complexity that can still be removed?
- Would another experienced engineer consider this implementation clean?

If the answer to any of these questions is "no",

refactor before considering the task complete.

---

# SUCCESS CRITERIA

The application should feel polished, reliable and intentionally minimal.

Navigation should be seamless.

Mathematical expressions should be clear and pleasant to read.

The UI should expose only interactions that genuinely improve learning.

The implementation should be cleaner, simpler and more maintainable than before.

The user should feel that they are using a carefully engineered educational product rather than a prototype.
```
