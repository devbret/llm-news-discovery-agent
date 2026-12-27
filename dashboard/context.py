import re
from typing import Any, Dict, List, Tuple

from dashboard.config import MAX_FOCUS_ARTICLES, MAX_SUPER_HOT_IN_CONTEXT


def snippet(article: Dict[str, Any], limit: int) -> str:
    text = (article.get("description") or article.get("content") or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text[:limit] + ("..." if len(text) > limit else "")


def build_context(payload: Dict[str, Any], budget: int, focus_ids: List[int]) -> Tuple[str, Dict[str, Any]]:
    t = payload["totals"]
    arts = payload["articles"]
    parts: List[str] = []

    multi = len(payload["runs"]) > 1
    if multi:
        run_lines = [f'- "{r["root_keyword"]}" started {r["started_at"]} (UTC), {r["searches"]} searches' for r in payload["runs"]]
        overview_head = "Runs combined in this view:\n" + "\n".join(run_lines) + "\n"
    else:
        overview_head = f"Root keyword: {payload['root_keyword']}\nRun started (UTC): {payload['started_at']}\n"
    parts.append(
        "RUN OVERVIEW\n"
        + overview_head
        + f"Searches: {t['searches']} | Unique articles: {t['unique_articles']} | "
        f"Super-hot stories: {t['super_hot_unique']} | Sources: {t['unique_sources']} | "
        f"Keywords judged hot: {t['hot_keywords']} of {t['searches']}\n"
        f"Suggested but not searched: {', '.join(payload['unsearched_keywords']) or 'none'}"
    )

    summary = payload.get("summary")
    if summary:
        parts.append("PREVIOUSLY GENERATED BRIEFING\n" + summary["text"][:3000])

    kw_lines = ["KEYWORD DECISIONS (in search order):"]
    for k in payload["keywords"]:
        verdict = "HOT" if k["is_hot"] else "not hot"
        nxt = ", ".join(k["related_keywords"]) or "none"
        run_tag = f' (run "{payload["runs"][k["run"]]["root_keyword"]}")' if multi else ""
        kw_lines.append(
            f'{k["order"] + 1}. "{k["keyword"]}"{run_tag} [{verdict}] {k["article_count"]} articles, '
            f'{k["super_hot_count"]} super-hot. Reason: {k["reason"] or "n/a"} Suggested next: {nxt}'
        )
    parts.append("\n".join(kw_lines))

    hot = payload["super_hot"][:MAX_SUPER_HOT_IN_CONTEXT]
    sh_lines = ["SUPER-HOT STORIES:"]
    for h in hot:
        a = arts[h["article_id"]]
        sh_lines.append(
            f'- "{a["title"]}" ({a["source"]}, {a["published_at"]}) found via "{h["keyword"]}". '
            f'Why: {h["reason"] or "n/a"} Snippet: {snippet(a, 160)}'
        )
    if len(payload["super_hot"]) > len(hot):
        sh_lines.append(f"... {len(payload['super_hot']) - len(hot)} more super-hot flags omitted.")
    parts.append("\n".join(sh_lines))

    focused = 0
    if focus_ids:
        f_lines = ["ARTICLES THE USER IS FOCUSING ON (full available text):"]
        for aid in focus_ids[:MAX_FOCUS_ARTICLES]:
            if not isinstance(aid, int) or aid < 0 or aid >= len(arts):
                continue
            a = arts[aid]
            focused += 1
            f_lines.append(
                f'- "{a["title"]}" ({a["source"]}, {a["published_at"]}, by {a["author"] or "unknown"}) '
                f'keywords: {", ".join(a["keywords"])}\n  Description: {a["description"] or "n/a"}\n'
                f'  Content: {a["content"] or "n/a"}\n  URL: {a["url"]}'
            )
        if focused:
            parts.append("\n".join(f_lines))

    fixed = "\n\n".join(parts)
    remaining = budget - len(fixed) - 200
    head_lines = ["ALL HEADLINES (title | source | published | found via keywords):"]
    used, shown = 0, 0
    for a in arts:
        line = f'- {a["title"]} | {a["source"]} | {a["published_at"]} | {", ".join(a["keywords"])}'
        if used + len(line) + 1 > remaining:
            break
        head_lines.append(line)
        used += len(line) + 1
        shown += 1
    if shown < len(arts):
        head_lines.append(f"... {len(arts) - shown} more headlines omitted to fit the context window.")
    parts.append("\n".join(head_lines))

    context = "\n\n".join(parts)
    meta = {
        "keywords": len(payload["keywords"]),
        "super_hot_included": len(hot),
        "super_hot_total": len(payload["super_hot"]),
        "headlines_included": shown,
        "headlines_total": len(arts),
        "focused_articles": focused,
        "has_summary": bool(summary),
        "context_chars": len(context),
    }
    return context, meta