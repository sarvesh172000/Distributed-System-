import json
import time
import argparse
from datetime import datetime
from typing import Dict, Any, List, Optional

try:
    from langchain_ollama import ChatOllama  
except Exception:
    from langchain_community.chat_models import ChatOllama  

from langchain.prompts import ChatPromptTemplate
from langchain.schema.output_parser import StrOutputParser


# ---------- Prompts ----------

planner_prompt = ChatPromptTemplate.from_template(
    """
You are a blog post analyzer.

Return a JSON object with:
- "thought": one short sentence describing what the post is fundamentally about.
- "message": one friendly sentence summarizing your intent (e.g., what you produced).
- "data": an object with:
   - "tags": array of exactly 3 relevant tags (short, lowercase where natural).
   - "summary": a detailed but concise summary of the post, at most 25 words.
   - "issues": always include this array (start empty).

Blog Title: {title}
Blog Content: {content}

Only return the raw JSON object.
""".strip()
)

reviewer_prompt = ChatPromptTemplate.from_template(
    """
You are a critical reviewer creating an alternate take.

Return a JSON object with:
- "thought": one short sentence explaining your angle on the content.
- "message": one sentence describing what you produced (an alternate set).
- "data": an object with:
   - "tags": array of exactly 3 specific, relevant tags (avoid duplicates of each other).
   - "summary": a detailed summary, at most 25 words, faithful to the content.
   - "issues": always include this array (start empty).

Original Blog Content:
---
{content}
---

Only return the raw JSON object.
""".strip()
)

# NOTE: Escape literal braces with {{ }} so LangChain doesn't treat them as variables
finalizer_prompt = ChatPromptTemplate.from_template(
    """
You are a final editor. Choose the better of two candidate JSON analyses
(Planner and Reviewer) and output the final JSON in the SAME SCHEMA:

{{
  "thought": "...",
  "message": "...",
  "data": {{
    "tags": ["...", "...", "..."],
    "summary": "...",
    "issues": []
  }}
}}

Rules:
- Exactly 3 tags.
- Summary ≤ 25 words.
- Preserve faithfulness to the content. If both are good, lightly refine the better one.

Original Blog Content:
---
{content}
---

Planner JSON:
---
{planner_output}
---

Reviewer JSON:
---
{reviewer_output}
---

Return only the final JSON object.
""".strip()
)


# ---------- Helpers ----------

def _safe_json_loads(s: str) -> Dict[str, Any]:
    """Load the first JSON object found in a string."""
    try:
        return json.loads(s)
    except Exception:
        start = s.find("{")
        end = s.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(s[start:end + 1])
        raise

def _word_count(text: str) -> int:
    return len([w for w in text.strip().split() if w])

def _validate_and_augment(payload: Dict[str, Any], strict: bool) -> Dict[str, Any]:
    """
    Normalize schema and, if strict=True, populate data['issues'] with any violations:
      - tags is an array of exactly 3 non-empty, distinct strings
      - tags are reasonably short (≤ 3 words each)
      - summary is non-empty and ≤ 25 words
    """
    payload.setdefault("thought", "")
    payload.setdefault("message", "")
    payload.setdefault("data", {})
    data = payload["data"]
    data.setdefault("tags", [])
    data.setdefault("summary", "")
    data.setdefault("issues", [])
    issues: List[str] = []

    # --- Validate tags ---
    tags = data.get("tags", [])
    if not isinstance(tags, list):
        issues.append("`tags` must be an array.")
        tags = []
    if len(tags) != 3:
        issues.append(f"`tags` must contain exactly 3 items (found {len(tags)}).")

    clean_tags: List[str] = []
    for i, t in enumerate(tags):
        if not isinstance(t, str):
            issues.append(f"`tags[{i}]` must be a string.")
            continue
        cleaned = t.strip()
        if not cleaned:
            issues.append(f"`tags[{i}]` must be non-empty.")
            continue
        if len(cleaned.split()) > 3:
            issues.append(f"`tags[{i}]` should be concise (≤ 3 words).")
        clean_tags.append(cleaned)

    # distinctness
    if len(clean_tags) == 3 and len({ct.lower() for ct in clean_tags}) != 3:
        issues.append("`tags` must be distinct (case-insensitive).")

    # --- Validate summary ---
    summary = data.get("summary", "")
    if not isinstance(summary, str) or not summary.strip():
        issues.append("`summary` must be a non-empty string.")
    elif _word_count(summary) > 25:
        issues.append("`summary` must be ≤ 25 words.")

    if strict:
        data["issues"].extend(issues)

    data["tags"] = clean_tags if clean_tags else tags
    data["summary"] = summary if isinstance(summary, str) else ""

    return payload


def _pretty_section(title: str, elapsed_ms: float, body: Dict[str, Any]) -> None:
    print(f"--- {title} ({int(round(elapsed_ms))} ms) ---")
    print(json.dumps(body, indent=2, ensure_ascii=False))
    print()


# ---------- Flow ----------

def run_agentic_flow(title: str, content: str, model: str, strict: bool, email: Optional[str] = None):
    llm_json = ChatOllama(model=model, format="json", temperature=0.0)

    planner_chain = planner_prompt | llm_json | StrOutputParser()
    reviewer_chain = reviewer_prompt | llm_json | StrOutputParser()
    finalizer_chain = finalizer_prompt | llm_json | StrOutputParser()

    # 1) Planner
    t0 = time.perf_counter()
    planner_raw = planner_chain.invoke({"title": title, "content": content})
    t1 = time.perf_counter()
    planner_json = _validate_and_augment(_safe_json_loads(planner_raw), strict)
    _pretty_section("Planner", (t1 - t0) * 1000, planner_json)

    # 2) Reviewer
    t0 = time.perf_counter()
    reviewer_raw = reviewer_chain.invoke({"content": content})
    t1 = time.perf_counter()
    reviewer_json = _validate_and_augment(_safe_json_loads(reviewer_raw), strict)
    _pretty_section("Reviewer", (t1 - t0) * 1000, reviewer_json)

    # 3) Finalizer
    t0 = time.perf_counter()
    final_raw = finalizer_chain.invoke({
        "content": content,
        "planner_output": json.dumps(planner_json, ensure_ascii=False),
        "reviewer_output": json.dumps(reviewer_json, ensure_ascii=False),
    })
    t1 = time.perf_counter()
    final_json = _validate_and_augment(_safe_json_loads(final_raw), strict)

    print("--- Finalized Output (Published JSON) ---")
    print(json.dumps(final_json, indent=2, ensure_ascii=False))
    print("-" * 50)

    # --- Publish Package assembly ---
    package = {
        "title": title,
        "email": email or "",
        "content": content,
        "agents": [
            {"role": "Planner", "content": planner_json.get("message", "")},
            {"role": "Reviewer", "content": reviewer_json.get("message", "")},
        ],
        "final": final_json.get("data", {}),
        "submissionDate": datetime.utcnow().isoformat() + "Z",
    }

    print("=== Publish Package ===")
    print(json.dumps(package, indent=2, ensure_ascii=False))
    print("-" * 50)

    if email:
        print(f"Run by: {email}")


# ---------- CLI ----------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run a Planner-Reviewer agentic flow on a blog post."
    )
    parser.add_argument("--title", type=str, required=True, help="The title of the blog post.")
    parser.add_argument("--content", type=str, required=True, help="The content of the blog post.")
    parser.add_argument(
        "--model",
        type=str,
        default="phi3:mini",
        help="Ollama model to use (default: phi3:mini)."
    )
    parser.add_argument(
        "--email",
        type=str,
        default=None,
        help="Optional email to annotate the run."
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Validate output and populate data.issues for any violations."
    )
    args = parser.parse_args()

    run_agentic_flow(
        title=args.title,
        content=args.content,
        model=args.model,
        strict=args.strict,
        email=args.email,
    )
