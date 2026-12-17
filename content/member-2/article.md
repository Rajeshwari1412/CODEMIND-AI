# Designing Memory Replay Lab & Decision Intelligence for CodeMind AI

**Author**: `[Member 2 Name]` (`[GitHub / LinkedIn Profile Link]`)  
**Role**: Frontend Architecture, UX Design & Visual Intelligence Modules  
**Project**: CodeMind AI — *Every Code Review Makes the Next One Smarter*

> *Note: Before publishing, verify final word count, formatting, tags, and submission links against the official hackathon organizer's Content Guide.*

---

## Moving Beyond Generic AI Chat Interfaces

When we designed the frontend for **CodeMind AI** in React, TypeScript, Vite, and Tailwind CSS, our biggest rule was simple: **do not build another generic chatbot UI**. Code review is a structured engineering workflow that demands line-level evidence, transparent provenance, and clear separation between confirmed static-analysis rules and AI suggestions.

## Building the Signature Feature: Memory Replay Lab

Judges and engineering leads naturally ask: *"How do I know persistent memory actually improved this review?"*

To answer that visually and quantitatively, I built the **Memory Replay Lab** (`frontend/src/pages/MemoryReplayLabPage.tsx`). With one click, a reviewer runs the same Python snippet or Git diff through:
- **Mode A (Without Memory)**: Baseline Ruff/Bandit + LLM review without team history.
- **Mode B (With Hindsight Memory)**: Identical static analysis + recalled Hindsight memories + active Team DNA conventions.

The UI renders both results side-by-side and displays a **Measured Difference Analysis** computed directly from the real backend diff (`recommendations_added`, `recommendations_changed`, and retrieved Hindsight memory citations).

## Visual Engineering Intelligence

Across our 17-page developer dashboard—including Monaco Editor code intake, Team DNA governance, Developer Mistake DNA, an interactive SVG Decision Memory Graph, Convention Conflict Detector, and Review Risk Radar—every metric is queried from real PostgreSQL and Hindsight records, with clear loading, empty, and degraded-service banners whenever an external provider is unavailable.
