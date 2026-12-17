"""Memoria de Ava: cuaderno, historial, tareas y progreso de speaking."""

from __future__ import annotations

import datetime as _dt
import json
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    role       TEXT NOT NULL,
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS speaking_attempts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    challenge_id    TEXT NOT NULL,
    challenge_title TEXT NOT NULL,
    level           TEXT NOT NULL,
    transcript      TEXT NOT NULL,
    scores_json     TEXT NOT NULL,
    feedback_json   TEXT NOT NULL,
    duration        REAL NOT NULL DEFAULT 0,
    wpm             INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lesson_attempts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id    TEXT NOT NULL,
    correct      INTEGER NOT NULL DEFAULT 0,
    total        INTEGER NOT NULL DEFAULT 0,
    xp           INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS language_content (
    lang       TEXT NOT NULL,
    kind       TEXT NOT NULL,
    key        TEXT NOT NULL,
    payload    TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (lang, kind, key)
);
"""


class Memory:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self.conn = sqlite3.connect(str(db_path), timeout=30, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ---------- cuaderno ----------

    def remember(self, key: str, value: str) -> None:
        key = " ".join(key.strip().split())[:200]
        value = value.strip()[:10000]
        now = _dt.datetime.now().isoformat(timespec="seconds")
        self.conn.execute(
            """
            INSERT INTO memories (key, value, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, value, now, now),
        )
        self.conn.commit()

    def recall(self, query: str = "", limit: int = 100) -> list[dict[str, Any]]:
        query = query.strip()
        if query:
            terms = [term for term in query.split() if len(term) >= 2]
            if not terms:
                terms = [query]
            clause = " OR ".join("(key LIKE ? OR value LIKE ?)" for _ in terms)
            params: list[Any] = []
            for term in terms:
                like = f"%{term}%"
                params.extend([like, like])
            params.append(limit)
            rows = self.conn.execute(
                f"SELECT key, value, updated_at FROM memories "
                f"WHERE {clause} ORDER BY updated_at DESC LIMIT ?",
                params,
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT key, value, updated_at FROM memories ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def forget(self, key: str) -> bool:
        cur = self.conn.execute("DELETE FROM memories WHERE key = ?", (key.strip(),))
        self.conn.commit()
        return cur.rowcount > 0

    def memory_text(self, limit: int = 40) -> str:
        rows = self.recall(limit=limit)
        if not rows:
            return "(the notebook is empty — save useful vocabulary with the remember tool)"
        lines: list[str] = []
        total = 0
        for row in rows:
            value = " ".join(row["value"].split())
            if len(value) > 240:
                value = value[:240] + "…"
            line = f"- {row['key']}: {value}"
            if total + len(line) > 3200:
                lines.append("- … (more entries in the notebook)")
                break
            lines.append(line)
            total += len(line)
        return "\n".join(lines)

    # ---------- historial ----------

    def add_message(self, role: str, content: str) -> None:
        content = (content or "").strip()
        if not content:
            return
        self.conn.execute(
            "INSERT INTO messages (role, content, created_at) VALUES (?, ?, ?)",
            (role, content[:50000], _dt.datetime.now().isoformat(timespec="seconds")),
        )
        self.conn.commit()

    def recent_messages(self, limit: int = 12) -> list[dict[str, str]]:
        rows = self.conn.execute(
            "SELECT role, content FROM messages "
            "WHERE role IN ('user', 'assistant') AND content != '' "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def history(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT id, role, content, created_at FROM messages "
            "WHERE role IN ('user', 'assistant') AND content != '' "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def clear_history(self) -> None:
        self.conn.execute("DELETE FROM messages")
        self.conn.commit()

    # ---------- tareas de estudio ----------

    def task_add(self, title: str) -> int:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            "INSERT INTO tasks (title, done, created_at) VALUES (?, 0, ?)",
            (title.strip()[:500], now),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def task_list(self, include_done: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT id, title, done, created_at FROM tasks"
        if not include_done:
            sql += " WHERE done = 0"
        sql += " ORDER BY done ASC, id ASC"
        return [dict(r) for r in self.conn.execute(sql).fetchall()]

    def task_done(self, task_id: int) -> bool:
        cur = self.conn.execute("UPDATE tasks SET done = 1 WHERE id = ?", (task_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def task_set_done(self, task_id: int, done: bool) -> bool:
        cur = self.conn.execute(
            "UPDATE tasks SET done = ? WHERE id = ?", (1 if done else 0, task_id)
        )
        self.conn.commit()
        return cur.rowcount > 0

    def task_delete(self, task_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def task_text(self, include_done: bool = False) -> str:
        rows = self.task_list(include_done=include_done)
        if not rows:
            return "(no pending study tasks)"
        lines = []
        for row in rows:
            mark = "x" if row["done"] else " "
            lines.append(f"[{mark}] #{row['id']} {row['title']}")
        return "\n".join(lines[:60])

    # ---------- progreso de speaking ----------

    def add_attempt(self, challenge: dict, transcript: str, result: dict, duration: float) -> int:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        scores = result.get("scores") or {}
        cur = self.conn.execute(
            """
            INSERT INTO speaking_attempts
                (challenge_id, challenge_title, level, transcript, scores_json,
                 feedback_json, duration, wpm, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(challenge.get("id", "")),
                str(challenge.get("title", "")),
                str(challenge.get("level", "")),
                transcript.strip()[:20000],
                json.dumps(scores, ensure_ascii=False),
                json.dumps(result, ensure_ascii=False),
                float(duration or 0),
                int(result.get("wpm") or 0),
                now,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def attempts(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM speaking_attempts ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        attempts = []
        for row in rows:
            item = dict(row)
            try:
                item["scores"] = json.loads(item.pop("scores_json"))
            except Exception:
                item["scores"] = {}
                item.pop("scores_json", None)
            try:
                item["feedback"] = json.loads(item.pop("feedback_json"))
            except Exception:
                item["feedback"] = {}
                item.pop("feedback_json", None)
            feedback = item.get("feedback") or {}
            item["words"] = int(feedback.get("words") or len(str(item.get("transcript", "")).split()))
            item["wpm"] = int(feedback.get("wpm") or item.get("wpm") or 0)
            item["overall"] = feedback.get("overall") or 0
            attempts.append(item)
        return attempts

    def attempt_stats(self) -> dict[str, Any]:
        rows = self.attempts(limit=500)
        total = len(rows)
        if not total:
            return {
                "total": 0,
                "average": 0,
                "best": 0,
                "streak": 0,
                "minutes": 0,
                "by_level": {"B2": 0, "C1": 0},
                "skills": {"task": 0, "fluency": 0, "vocabulary": 0, "grammar": 0},
                "last_attempt": None,
            }

        skill_totals = {"task": 0.0, "fluency": 0.0, "vocabulary": 0.0, "grammar": 0.0}
        skill_counts = {key: 0 for key in skill_totals}
        overalls: list[float] = []
        by_level = {"B2": 0, "C1": 0}
        minutes = 0.0
        for row in rows:
            scores = row.get("scores") or {}
            row_values = []
            for key in skill_totals:
                try:
                    value = float(scores.get(key))
                except (TypeError, ValueError):
                    continue
                if value > 0:
                    skill_totals[key] += value
                    skill_counts[key] += 1
                    row_values.append(value)
            if row_values:
                overalls.append(sum(row_values) / len(row_values))
            level = str(row.get("level", ""))
            if level in by_level:
                by_level[level] += 1
            minutes += float(row.get("duration") or 0) / 60

        skills = {
            key: round(skill_totals[key] / skill_counts[key], 1) if skill_counts[key] else 0
            for key in skill_totals
        }
        average = round(sum(overalls) / len(overalls), 1) if overalls else 0
        best = round(max(overalls), 1) if overalls else 0
        streak = self._streak([str(row.get("created_at", ""))[:10] for row in rows])
        return {
            "total": total,
            "average": average,
            "best": best,
            "streak": streak,
            "minutes": round(minutes, 1),
            "by_level": by_level,
            "skills": skills,
            "last_attempt": rows[0].get("created_at") if rows else None,
        }

    @staticmethod
    def _streak(dates: list[str]) -> int:
        unique = sorted({date for date in dates if date}, reverse=True)
        if not unique:
            return 0
        today = _dt.date.today()
        try:
            latest = _dt.date.fromisoformat(unique[0])
        except ValueError:
            return 0
        if (today - latest).days > 1:
            return 0
        streak = 1
        previous = latest
        for raw in unique[1:]:
            try:
                current = _dt.date.fromisoformat(raw)
            except ValueError:
                continue
            if (previous - current).days == 1:
                streak += 1
                previous = current
            elif (previous - current).days > 1:
                break
        return streak

    # ---------- progreso de lecciones ----------

    def add_lesson_attempt(self, lesson_id: str, correct: int, total: int, xp: int) -> int:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            "INSERT INTO lesson_attempts (lesson_id, correct, total, xp, created_at) VALUES (?, ?, ?, ?, ?)",
            (lesson_id, int(correct), int(total), int(xp), now),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def lesson_attempts(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT id, lesson_id, correct, total, xp, created_at "
            "FROM lesson_attempts ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]

    def lesson_best_scores(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT lesson_id, MAX(CASE WHEN total > 0 THEN ROUND(100.0 * correct / total) ELSE 0 END) AS best "
            "FROM lesson_attempts GROUP BY lesson_id"
        ).fetchall()
        return {str(row["lesson_id"]): int(row["best"] or 0) for row in rows}

    def completed_lesson_ids(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT lesson_id FROM lesson_attempts ORDER BY lesson_id"
        ).fetchall()
        return [str(row["lesson_id"]) for row in rows]

    def lesson_stats(self) -> dict[str, Any]:
        attempts = self.lesson_attempts(limit=1000)
        total_xp = sum(int(row.get("xp") or 0) for row in attempts)
        completed = sorted({str(row["lesson_id"]) for row in attempts})
        dates = [str(row.get("created_at", ""))[:10] for row in attempts]
        streak = self._streak(dates)
        today = _dt.date.today().isoformat()
        today_xp = sum(int(row.get("xp") or 0) for row in attempts if str(row.get("created_at", "")).startswith(today))
        level = 1 + total_xp // 100
        return {
            "total_xp": total_xp,
            "streak": streak,
            "today_xp": today_xp,
            "daily_goal": 30,
            "level": level,
            "level_progress": total_xp % 100,
            "lessons_completed": len(completed),
            "completed": completed,
            "attempts": len(attempts),
        }

    # ---------- contenido generado por idioma ----------

    def get_language_content(self, lang: str, kind: str, key: str) -> Any:
        row = self.conn.execute(
            "SELECT payload FROM language_content WHERE lang = ? AND kind = ? AND key = ?",
            (str(lang), str(kind), str(key)),
        ).fetchone()
        if row is None:
            return None
        try:
            return json.loads(row["payload"])
        except Exception:
            return None

    def set_language_content(self, lang: str, kind: str, key: str, payload: Any) -> None:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        self.conn.execute(
            """
            INSERT INTO language_content (lang, kind, key, payload, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(lang, kind, key) DO UPDATE SET
                payload = excluded.payload,
                updated_at = excluded.updated_at
            """,
            (
                str(lang),
                str(kind),
                str(key),
                json.dumps(payload, ensure_ascii=False),
                now,
            ),
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
