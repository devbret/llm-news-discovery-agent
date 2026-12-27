import os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from dashboard.config import MAX_HOURLY_SPAN_DAYS, TOP_SOURCES
from dashboard.paths import run_path


def normalize_keyword(keyword: Any) -> str:
    return str(keyword or "").strip().lower()


def is_placeholder(article: Dict[str, Any]) -> bool:
    title = str(article.get("title") or "").strip()
    url = str(article.get("url") or "")
    return title == "[Removed]" or url.startswith("https://removed.com")


def parse_iso(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def fill_buckets(counter: Counter, hot: Counter, start: datetime, end: datetime,
                 step: timedelta, fmt: str) -> List[Dict[str, Any]]:
    out = []
    cur = start
    while cur <= end:
        key = cur.strftime(fmt)
        out.append({"bucket": key, "count": counter.get(key, 0), "super_hot": hot.get(key, 0)})
        cur += step
    return out


def build_tree(ks: List[Dict[str, Any]], labels: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], set]:
    searched_index: Dict[str, Dict[str, Any]] = {}
    for k in ks:
        searched_index.setdefault(normalize_keyword(k["keyword"]), k)
    parent_of: Dict[str, str] = {}
    children: Dict[str, List[str]] = defaultdict(list)
    suggested: set = set()

    for k in ks:
        parent_norm = normalize_keyword(k["keyword"])
        for rel in k["related_keywords"]:
            rel_norm = normalize_keyword(rel)
            if not rel_norm:
                continue
            suggested.add(rel_norm)
            labels.setdefault(rel_norm, rel)
            target = searched_index.get(rel_norm)
            if target is None:
                if rel_norm not in children[parent_norm]:
                    children[parent_norm].append(rel_norm)
            elif target["order"] > k["order"] and rel_norm not in parent_of:
                parent_of[rel_norm] = parent_norm
                children[parent_norm].append(rel_norm)

    if not ks:
        return None, suggested
    root_norm = normalize_keyword(ks[0]["keyword"])
    for k in ks:
        norm = normalize_keyword(k["keyword"])
        if norm != root_norm and norm not in parent_of:
            parent_of[norm] = root_norm
            children[root_norm].append(norm)

    def build_node(norm: str, seen: set) -> Dict[str, Any]:
        k = searched_index.get(norm)
        node = {
            "keyword": labels.get(norm, norm),
            "searched": k is not None,
            "order": k["order"] if k else None,
            "is_hot": k["is_hot"] if k else None,
            "article_count": k["article_count"] if k else 0,
            "super_hot_count": k["super_hot_count"] if k else 0,
            "children": [],
        }
        if k is not None and norm not in seen:
            seen.add(norm)
            node["children"] = [build_node(c, seen) for c in children.get(norm, [])]
        return node

    return build_node(root_norm, set()), suggested


def build_payload(view_id: str, loaded: List[Tuple[str, Dict[str, Any]]]) -> Dict[str, Any]:
    runs: List[Dict[str, Any]] = []
    tagged: List[Tuple[int, Dict[str, Any]]] = []
    for ri, (run_id, log) in enumerate(loaded):
        s_list = [s for s in (log.get("searches") or []) if isinstance(s, dict)]
        root = str(log.get("root_keyword") or (s_list[0].get("keyword") if s_list else "") or "")
        started = log.get("timestamp")
        started_iso = None
        if isinstance(started, (int, float)):
            started_iso = datetime.fromtimestamp(float(started), tz=timezone.utc).isoformat()
        runs.append({
            "run_id": run_id,
            "root_keyword": root,
            "started_at": started_iso,
            "file": os.path.basename(run_path(run_id)),
            "searches": len(s_list),
            "quota_used": log.get("quota_used"),
        })
        tagged.extend((ri, s) for s in s_list)

    articles: List[Dict[str, Any]] = []
    by_url: Dict[str, Dict[str, Any]] = {}
    keywords: List[Dict[str, Any]] = []
    super_hot: List[Dict[str, Any]] = []
    source_counter: Counter = Counter()
    removed_total = 0

    for order, (ri, s) in enumerate(tagged):
        kw = str(s.get("keyword") or "").strip()
        decision = s.get("llm_decision") if isinstance(s.get("llm_decision"), dict) else {}
        raw_articles = [a for a in (s.get("articles") or []) if isinstance(a, dict)]
        kept_articles = [a for a in raw_articles if not is_placeholder(a)]
        removed_total += len(raw_articles) - len(kept_articles)
        raw_articles = kept_articles
        reason = str(decision.get("reason") or "").strip()
        related = []
        for r in decision.get("related_keywords") or []:
            if isinstance(r, str) and r.strip() and normalize_keyword(r) not in {normalize_keyword(x) for x in related}:
                related.append(r.strip())

        for i, a in enumerate(raw_articles):
            url = a.get("url") or f"missing-url:{order}:{i}"
            rec = by_url.get(url)
            if rec is None:
                rec = {
                    "id": len(articles),
                    "title": (a.get("title") or "").strip() or "(untitled)",
                    "source": (a.get("source") or "").strip() or "Unknown",
                    "author": a.get("author"),
                    "description": a.get("description") or "",
                    "content": a.get("content") or "",
                    "url": a.get("url"),
                    "published_at": a.get("publishedAt"),
                    "keywords": [],
                    "runs": [],
                    "super_hot": [],
                }
                by_url[url] = rec
                articles.append(rec)
                source_counter[rec["source"]] += 1
            if kw and kw not in rec["keywords"]:
                rec["keywords"].append(kw)
            if ri not in rec["runs"]:
                rec["runs"].append(ri)

        batch_hot = [h for h in (s.get("super_hot_articles") or []) if isinstance(h, dict)]
        for h in batch_hot:
            rec = by_url.get(h.get("url"))
            if rec is None:
                continue
            entry = {
                "keyword": kw,
                "run": ri,
                "reason": str(h.get("super_hot_reason") or "").strip(),
                "rank": h.get("super_hot_rank"),
                "search_order": order,
            }
            rec["super_hot"].append(entry)
            super_hot.append({**entry, "article_id": rec["id"]})

        keywords.append({
            "order": order,
            "run": ri,
            "keyword": kw,
            "article_count": len(raw_articles),
            "is_hot": bool(decision.get("is_hot")),
            "reason": reason,
            "related_keywords": related,
            "super_hot_count": len(batch_hot),
            "llm_failed": reason.startswith("Local LLM"),
        })

    labels: Dict[str, str] = {normalize_keyword(k["keyword"]): k["keyword"] for k in keywords}
    trees: List[Dict[str, Any]] = []
    suggested: set = set()
    for ri in range(len(runs)):
        tree, sug = build_tree([k for k in keywords if k["run"] == ri], labels)
        suggested |= sug
        if tree is not None:
            trees.append({"run": ri, "tree": tree})
    searched_norms = {normalize_keyword(k["keyword"]) for k in keywords}
    unsearched = sorted({labels[n] for n in suggested if n not in searched_norms}, key=str.lower)

    day_counter: Counter = Counter()
    hour_counter: Counter = Counter()
    day_hot: Counter = Counter()
    hour_hot: Counter = Counter()
    times: List[datetime] = []
    for rec in articles:
        dt = parse_iso(rec["published_at"])
        if dt is None:
            continue
        times.append(dt)
        d, h = dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m-%dT%H:00")
        day_counter[d] += 1
        hour_counter[h] += 1
        if rec["super_hot"]:
            day_hot[d] += 1
            hour_hot[h] += 1

    by_day: List[Dict[str, Any]] = []
    by_hour: List[Dict[str, Any]] = []
    if times:
        lo, hi = min(times), max(times)
        by_day = fill_buckets(day_counter, day_hot,
                              lo.replace(hour=0, minute=0, second=0, microsecond=0),
                              hi, timedelta(days=1), "%Y-%m-%d")
        if (hi - lo) <= timedelta(days=MAX_HOURLY_SPAN_DAYS):
            by_hour = fill_buckets(hour_counter, hour_hot,
                                   lo.replace(minute=0, second=0, microsecond=0),
                                   hi, timedelta(hours=1), "%Y-%m-%dT%H:00")

    top_sources = [{"source": name, "count": n} for name, n in source_counter.most_common(TOP_SOURCES)]
    rest = sum(source_counter.values()) - sum(x["count"] for x in top_sources)
    if rest > 0:
        top_sources.append({"source": "Other", "count": rest, "other_count": len(source_counter) - TOP_SOURCES})

    super_hot.sort(key=lambda h: (h["search_order"], h["rank"] if isinstance(h["rank"], int) else 999))

    totals = {
        "runs": len(runs),
        "searches": len(keywords),
        "quota_used": sum(r["quota_used"] for r in runs if isinstance(r["quota_used"], int)),
        "article_hits": sum(k["article_count"] for k in keywords),
        "unique_articles": len(articles),
        "super_hot_flags": len(super_hot),
        "super_hot_unique": len({h["article_id"] for h in super_hot}),
        "unique_sources": len(source_counter),
        "removed_articles": removed_total,
        "hot_keywords": sum(1 for k in keywords if k["is_hot"]),
        "llm_failures": sum(1 for k in keywords if k["llm_failed"]),
        "suggested_keywords": len(suggested),
        "unsearched_keywords": len(unsearched),
        "earliest_published": min(times).isoformat() if times else None,
        "latest_published": max(times).isoformat() if times else None,
    }

    started_values = [r["started_at"] for r in runs if r["started_at"]]
    return {
        "view_id": view_id,
        "run_id": view_id,
        "runs": runs,
        "root_keyword": " + ".join(r["root_keyword"] for r in runs),
        "started_at": min(started_values) if started_values else None,
        "totals": totals,
        "keywords": keywords,
        "trees": trees,
        "unsearched_keywords": unsearched,
        "sources": top_sources,
        "timeline": {"by_day": by_day, "by_hour": by_hour},
        "super_hot": super_hot,
        "articles": articles,
    }
