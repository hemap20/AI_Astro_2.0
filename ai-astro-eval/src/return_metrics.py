"""Cheap regex metrics for the behaviours tied to users returning (production analysis, Nov 2026).

  python src/return_metrics.py i40_g3.8-flash n1_g3.8-flash
Targets from the best human chats: q/msg ~0.20, refusals ~0.06/chat, own-words ~42%.
"""

import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.sitara_orchestrator import RESULTS_ROOT

PAT = {
    "refusal": r"nahi bata (sakti|sakta|paungi|paunga)|nahi batati|nahi batata|pakka nahi|keh nahi sakti|keh nahi sakta",
    "dismiss": r"jawab de diya|bata (chuki|chuka) hoon|answer de diya",
    "lifestyle_q": r"(neend|sote|thak|gym|subah uth|routine|khana|exercise)[^.?!]*\?",
    "shani": r"shani|saturn|sade sati",
    "tum": r"\b(tum|tumhe|tumhara|tumhari|tumko)\b",
    "later": r"agli baar|next time|baad mein bata",
    "pakka": r"\bpakk[aie]\b",
    "remedy": r"\bom\b|daan|mantra|chalisa|vrat|upay",
    "recharge": r"recharge|time badha|extend|aage baat",
    "bookish": r"\b(sthiti|vivah|jeevansathi|sambhav|sambhavna|sambhavtah|prabal|sakaratmak|dhairya|mahatvapurn|purusharth|prabhav|kripa|avsar|shubh|sukhad|vistaar|spasht|nishchit|aamdani|tanav|vatavaran|mansik|arthik|pragati|badhotari|sthir|swabhav|kshetra|grahon|grah)\b",
    "hint": r"(ek (khas|khaas|aur|zaroori|badi) baat|kuch (khas|khaas|aur|ahem))[^.?!]*(hai|dikh)|abhi baaki|aage pata|batati hoon|bataungi|chhupa|ek aur cheez",
}
STOP = set("hai hain main mein aap aapka aapki aapke kya nahi bhi toh tha thi kar raha rahi ko ki ka ke se par aur ek yeh woh ye wo ho hoga hogi kab kaise kuch bahut bohot abhi ji haan mera meri mere".split())


def words(t):
    return {w for w in re.findall(r"[a-z]{4,}", t.lower()) if w not in STOP}


def chat_metrics(msgs):
    astro = [m for m in msgs if m["role"] == "ASTRO"]
    c = {k: sum(len(re.findall(p, m["text"], re.I)) for m in astro) for k, p in PAT.items()}
    c["msgs"] = len(astro)
    c["q"] = sum(m["text"].count("?") > 0 for m in astro)
    c["words"] = sum(len(m["text"].split()) for m in astro)
    seen, own = set(), 0
    hints = delivered = 0
    for i, m in enumerate(msgs):
        if m["role"] == "USER":
            seen |= words(m["text"])
        elif seen & words(m["text"]):
            own += 1
        if m["role"] == "ASTRO" and re.search(PAT["hint"], m["text"], re.I):
            hints += 1
            nxt = next((x for x in msgs[i + 1:] if x["role"] == "ASTRO"), None)
            delivered += bool(nxt and not re.search(PAT["hint"], nxt["text"], re.I) and "?" not in nxt["text"])
    c["own"], c["hints_delivered"] = own, delivered
    dates = re.findall(r"(?:jan|feb|march|april|may|june|july|aug|sep|oct|nov|dec)[a-z]* 20\d\d", " ".join(m["text"].lower() for m in astro))
    c["date_repeat"] = max([dates.count(d) for d in dates] or [0])
    return c


def summarise(version):
    rows = []
    for p in glob.glob(os.path.join(RESULTS_ROOT, version, "*", "*", "run_*", "session_*", "transcript.json")):
        with open(p) as f:
            rows.append(chat_metrics(json.load(f)))
    n, M = len(rows), sum(r["msgs"] for r in rows) or 1
    tot = lambda k: sum(r[k] for r in rows)
    return {
        "chats": n,
        "q per msg": round(tot("q") / M, 2),
        "own-words share": f"{tot('own') / M:.0%}",
        "words per msg": round(tot("words") / M, 1),
        "refusals/chat": round(tot("refusal") / n, 2),
        "dismiss/chat": round(tot("dismiss") / n, 2),
        "lifestyle q/chat": round(tot("lifestyle_q") / n, 2),
        "hints/chat": round(tot("hint") / n, 2),
        "hints delivered": f"{tot('hints_delivered')}/{tot('hint')}",
        "pakka/chat": round(tot("pakka") / n, 2),
        "remedy lines/chat": round(tot("remedy") / n, 2),
        "recharge lines/chat": round(tot("recharge") / n, 2),
        "max same-date repeats": round(tot("date_repeat") / n, 2),
        "bookish per 100 words": round(100 * tot("bookish") / (tot("words") or 1), 2),
        "shani": tot("shani"), "tum": tot("tum"), "later": tot("later"),
    }


if __name__ == "__main__":
    res = {v: summarise(v) for v in sys.argv[1:]}
    keys = list(next(iter(res.values())))
    print("| metric | " + " | ".join(res) + " |\n|---|" + "---|" * len(res))
    for k in keys:
        print(f"| {k} | " + " | ".join(str(res[v][k]) for v in res) + " |")
