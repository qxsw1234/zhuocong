
"""V0.8 weekly observation report system.

Fully local by default. When an API key is available and weekly_report_llm_enabled
is true, the manager can optionally call the LLM for polishing, but it only sends
sanitized aggregated statistics (no full window titles, browser content, chat app
content, full diary text, full long-term memories, API keys, or raw private text).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any


@dataclass(slots=True)
class ReportStats:
    period_start: str
    period_end: str
    chat_count: int = 0
    auto_comment_count: int = 0
    interaction_count: int = 0
    diary_count: int = 0
    achievement_count: int = 0
    memory_count: int = 0
    coding_minutes: int = 0
    document_minutes: int = 0
    game_minutes: int = 0
    video_minutes: int = 0
    social_minutes: int = 0
    late_night_active_count: int = 0
    top_activity_categories: list[tuple[str, int]] | None = None
    self_control_score: int = 70


@dataclass(slots=True)
class WeeklyReport:
    title: str
    content_markdown: str
    summary: str
    title_id: str | None = None


class ReportManager:
    def __init__(
        self,
        db: Any,
        title_manager: Any = None,
        llm_client: Any = None,
        settings: dict[str, Any] | None = None,
    ) -> None:
        self.db = db
        self.title_manager = title_manager
        self.llm_client = llm_client
        self.settings = settings or {}

    # -- stats collection ------------------------------------------------

    def collect_stats(self, period_start: str, period_end: str) -> ReportStats:
        raw = self.db.get_period_activity_stats(period_start, period_end)
        stats = ReportStats(
            period_start=period_start,
            period_end=period_end,
            chat_count=int(raw.get("chat_count", 0)),
            auto_comment_count=int(raw.get("auto_comment_count", 0)),
            interaction_count=int(raw.get("interaction_count", 0)),
            diary_count=int(raw.get("diary_count", 0)),
            achievement_count=int(raw.get("achievement_count", 0)),
            memory_count=int(raw.get("memory_count", 0)),
            coding_minutes=int(raw.get("coding_minutes", 0)),
            document_minutes=int(raw.get("document_minutes", 0)),
            game_minutes=int(raw.get("game_minutes", 0)),
            video_minutes=int(raw.get("video_minutes", 0)),
            social_minutes=int(raw.get("social_minutes", 0)),
            late_night_active_count=int(raw.get("late_night_active_count", 0)),
            top_activity_categories=[
                (str(cat), int(count))
                for cat, count in raw.get("top_activity_categories", [])
            ],
            self_control_score=self._calc_self_control(
                int(raw.get("coding_minutes", 0)),
                int(raw.get("document_minutes", 0)),
                int(raw.get("game_minutes", 0)),
                int(raw.get("video_minutes", 0)),
                int(raw.get("late_night_active_count", 0)),
                int(raw.get("diary_count", 0)),
                int(raw.get("interaction_count", 0)),
                int(raw.get("achievement_count", 0)),
            ),
        )
        return stats

    @staticmethod
    def _calc_self_control(
        coding_minutes: int,
        document_minutes: int,
        game_minutes: int,
        video_minutes: int,
        late_night_active_count: int,
        diary_count: int,
        interaction_count: int,
        achievement_count: int,
    ) -> int:
        score = 70
        productive = coding_minutes + document_minutes
        play = game_minutes + video_minutes
        if productive > 60:
            score += min((productive - 60) // 30, 10)
        if productive > 300:
            score += 5
        score -= min(play // 30, 15)
        score -= min(late_night_active_count * 3, 15)
        if diary_count >= 3:
            score += 3
        if achievement_count >= 2:
            score += 2
        if interaction_count >= 5:
            score += 2
        if interaction_count == 0 and productive == 0 and play == 0:
            score -= 5
        return max(0, min(100, score))

    # -- weekly report building ------------------------------------------

    def build_weekly_report(
        self,
        period_start: str | None = None,
        period_end: str | None = None,
        use_llm: bool = True,
    ) -> WeeklyReport:
        if period_start is None or period_end is None:
            today = date.today()
            period_end_dt = today
            period_start_dt = today - timedelta(days=today.weekday())
            period_start = period_start_dt.isoformat()
            period_end = period_end_dt.isoformat()

        stats = self.collect_stats(period_start, period_end)

        # Check if we should try LLM
        can_use_llm = (
            use_llm
            and not bool(self.settings.get("fallback_only", False))
            and bool(self.settings.get("weekly_report_llm_enabled", True))
            and self.llm_client is not None
            and self.llm_client.api_key
        )

        if can_use_llm:
            try:
                return self._build_llm_weekly_report(stats)
            except Exception:
                pass

        return self.build_fallback_weekly_report(stats)

    def build_fallback_weekly_report(self, stats: ReportStats) -> WeeklyReport:
        # Evaluate titles based on stats
        title_id: str | None = None
        title_name: str = ""
        titles = []
        if self.title_manager is not None:
            try:
                titles = self.title_manager.evaluate_titles(stats)
            except Exception:
                pass
        if titles:
            title_name = titles[0].title_name
            title_id = titles[0].title_id

        # Build markdown content
        total_productive = stats.coding_minutes + stats.document_minutes
        total_play = stats.game_minutes + stats.video_minutes
        total_minutes = (
            total_productive + total_play + stats.social_minutes
        )

        lines = [
            f"# {stats.period_start} ~ {stats.period_end}",
            "",
            "## 1. \u672c\u5468\u6982\u89c8",
            "",
        ]

        if total_productive > total_play:
            lines.append(
                f"\u672c\u5468\u4f60\u4e3b\u8981\u5728\u5de5\u4f5c/\u5b66\u4e60\u4e0a\u82b1\u8d39\u4e86 {total_productive} \u5206\u949f\uff0c"
                f"\u6478\u9c7c\u65f6\u95f4\u7ea6 {total_play} \u5206\u949f\u3002"
            )
        elif total_play > total_productive:
            lines.append(
                f"\u672c\u5468\u4f60\u5728game/video\u4e0a\u82b1\u8d39\u4e86 {total_play} \u5206\u949f\uff0c"
                f"\u800cproductive\u65f6\u95f4\u53ea\u6709 {total_productive} \u5206\u949f\u3002"
                f"\u4f60\u81ea\u5df1\u5fc3\u91cc\u6ca1\u70b9\u6570\u5417\uff1f"
            )
        else:
            lines.append("\u672c\u5468\u6d3b\u52a8\u5206\u5e03\u5747\u8861\uff0c\u65e2\u6ca1\u7279\u522b\u52e4\u594b\u4e5f\u6ca1\u5f7b\u5e95\u6446\u70c2\u3002")

        lines.extend([
            "",
            "## 2. \u65f6\u95f4\u5206\u5e03",
            "",
            f"- coding/document/study\uff1a{total_productive} \u5206\u949f",
            f"- game/video\uff1a{total_play} \u5206\u949f",
            f"- social\uff1a{stats.social_minutes} \u5206\u949f",
            "",
        ])

        if stats.late_night_active_count > 0:
            lines.extend([
                "## 3. \u6df1\u591c\u6d3b\u8dc3",
                "",
                f"\u672c\u5468\u6709 {stats.late_night_active_count} \u6b21\u6df1\u591c\u6d3b\u8dc3\u8bb0\u5f55\u3002",
                "" if stats.late_night_active_count < 5 else
                "\u4f60\u7684\u4f5c\u606f\u8868\u5df2\u7ecf\u62a5\u5e9f\u4e86\uff0c\u4f46\u6211\u4e0d\u662f\u5f88\u610f\u5916\u3002",
                "",
            ])

        lines.extend([
            "## 4. \u6d3b\u52a8\u7edf\u8ba1",
            "",
            f"- \u804a\u5929/\u5420\u69fd/\u4e92\u52a8\u6b21\u6570\uff1a{stats.chat_count}/{stats.auto_comment_count}/{stats.interaction_count}",
            f"- \u65e5\u8bb0\u6b21\u6570\uff1a{stats.diary_count}",
            f"- \u6210\u5c31\u89e3\u9501\u6570\u91cf\uff1a{stats.achievement_count}",
            f"- \u957f\u671f\u8bb0\u5fc6\u65b0\u589e\u6570\u91cf\uff1a{stats.memory_count}",
            "",
        ])

        lines.extend([
            "## 5. \u4e71\u7801\u517d\u8bc4\u4ef7",
            "",
            f"\u81ea\u63a7\u529b\u8bc4\u5206\uff1a{stats.self_control_score}/100",
            "",
        ])

        if stats.self_control_score >= 85:
            lines.append("\u672c\u5468\u8868\u73b0\u4e0d\u9519\uff0c\u4f46\u6211\u4f1a\u7ee7\u7eed\u76ef\u7740\u4f60\u3002")
        elif stats.self_control_score >= 60:
            lines.append("\u52c9\u5f3a\u8fd8\u7b97\u4e2a\u4eba\uff0c\u4f46\u6478\u9c7c\u65f6\u95f4\u6709\u70b9\u591a\u3002")
        elif stats.self_control_score >= 40:
            lines.append("\u4f60\u8fd9\u5468\u7684\u81ea\u63a7\u529b\u6709\u70b9\u4e22\u4eba\uff0c\u4f46\u8fd8\u6709\u6551\u3002")
        else:
            lines.append("\u4f60\u7684\u81ea\u63a7\u529b\u5df2\u7ecf\u5230\u8fbe\u5371\u9669\u7ea7\u522b\u3002\u4f46\u6211\u4e0d\u4f1a\u8f71\u9a82\u4f60\uff0c\u56e0\u4e3a\u4f60\u65e9\u5c31\u77e5\u9053\u4e86\u3002")

        lines.append("")

        if title_name:
            lines.extend([
                "## 6. \u672c\u5468\u79f0\u53f7",
                "",
                f"\u4f60\u83b7\u5f97\u4e86\uff1a**{title_name}**",
                "",
            ])

        lines.extend([
            "## 7. \u4e0b\u5468\u5efa\u8bae",
            "",
        ])

        if stats.late_night_active_count >= 3:
            lines.append("- \u65e9\u70b9\u7761\u89c9\uff0c\u6df1\u591c\u4e0d\u662f\u4f60\u7684\u670b\u53cb\u3002")
        if total_play > total_productive:
            lines.append("- \u5c11\u5237\u70b9\u89c6\u9891\uff0c\u591a\u5199\u70b9\u4ee3\u7801\u3002")
        if stats.diary_count == 0:
            lines.append("- \u8bd5\u8bd5\u5199\u65e5\u8bb0\uff0c\u6211\u4f1a\u5e2e\u4f60\u8bb0\u5f55\u7684\u3002")
        lines.append("- \u7ee7\u7eed\u4fdd\u6301\u89c2\u5f8b\uff0c\u6211\u5728\u770b\u7740\u4f60\u3002")
        lines.append("")

        content = "\n".join(lines)

        if title_name:
            summary = f"{stats.period_start}~{stats.period_end} \u5468\u62a5 | \u81ea\u63a7\u529b{stats.self_control_score}/100 | \u79f0\u53f7: {title_name}"
        else:
            summary = f"{stats.period_start}~{stats.period_end} \u5468\u62a5 | \u81ea\u63a7\u529b{stats.self_control_score}/100"

        return WeeklyReport(
            title=f"{stats.period_start} ~ {stats.period_end}",
            content_markdown=content,
            summary=summary,
            title_id=title_id,
        )

    def _build_llm_weekly_report(self, stats: ReportStats) -> WeeklyReport:
        if self.llm_client is None or not self.llm_client.api_key:
            return self.build_fallback_weekly_report(stats)

        sanitized = self._sanitize_for_llm(stats)
        prompt = self._build_report_llm_prompt(sanitized)

        try:
            result = self.llm_client.generate_pet_reply(
                prompt,
                max_tokens=1200,
                personality="normal",
                fallback_category="report",
            )
        except Exception:
            return self.build_fallback_weekly_report(stats)

        if not result.ok or result.source != "api":
            return self.build_fallback_weekly_report(stats)

        title_id = None
        title_name = ""
        if self.title_manager is not None:
            try:
                titles = self.title_manager.evaluate_titles(stats)
                if titles:
                    title_id = titles[0].title_id
                    title_name = titles[0].title_name
            except Exception:
                pass

        summary = f"{stats.period_start}~{stats.period_end} | \u81ea\u63a7\u529b{stats.self_control_score}/100"
        if title_name:
            summary += f" | \u79f0\u53f7: {title_name}"

        return WeeklyReport(
            title=f"{stats.period_start} ~ {stats.period_end}",
            content_markdown=result.content,
            summary=summary,
            title_id=title_id,
        )

    def _sanitize_for_llm(self, stats: ReportStats) -> dict[str, Any]:
        return {
            "period": f"{stats.period_start} ~ {stats.period_end}",
            "activity_minutes": {
                "coding": stats.coding_minutes,
                "document": stats.document_minutes,
                "game": stats.game_minutes,
                "video": stats.video_minutes,
                "social": stats.social_minutes,
            },
            "counts": {
                "chat": stats.chat_count,
                "auto_comment": stats.auto_comment_count,
                "interaction": stats.interaction_count,
                "diary": stats.diary_count,
                "achievements": stats.achievement_count,
                "memories": stats.memory_count,
            },
            "late_night_active_count": stats.late_night_active_count,
            "self_control_score": stats.self_control_score,
            "top_activity_categories": [
                [cat, count]
                for cat, count in (stats.top_activity_categories or [])
            ],
        }

    def _build_report_llm_prompt(self, sanitized: dict[str, Any]) -> str:
        stats_json = json.dumps(sanitized, ensure_ascii=False, indent=2)
        return (
            "\u4f60\u662f\u4e00\u4e2a\u684c\u5ba0\u7684\u56de\u590d\u5f15\u64ce\uff0c\u5fc5\u987b\u7b80\u77ed\u3001\u5b89\u5168\u3001\u6ce8\u610f\u9690\u79c1\u3002\n\n"
            "\u4ee5\u4e0b\u662f\u672c\u5468\u7528\u6237\u6d3b\u52a8\u7684\u80f1\u654f\u7edf\u8ba1\u6570\u636e\uff0c\u8bf7\u7528Markdown\u683c\u5f0f\u5199\u4e00\u7bc7\u6bcf\u5468\u89c2\u5bdf\u62a5\u544a\u3002\n\n"
            "\u62a5\u544a\u5fc5\u987b\u5305\u542b\u4ee5\u4e0b\u7ae0\u8282\uff1a\n"
            "1. \u672c\u5468\u6982\u89c8\n"
            "2. \u65f6\u95f4\u5206\u5e03\n"
            "3. \u6df1\u591c\u6d3b\u8dc3\uff08\u5982\u679c\u6709\uff09\n"
            "4. \u6d3b\u52a8\u7edf\u8ba1\n"
            "5. \u4e71\u7801\u517d\u8bc4\u4ef7\n"
            "6. \u4e0b\u5468\u5efa\u8bae\n\n"
            "\u8981\u6c42\uff1a\n"
            "- \u5185\u5bb9\u53ef\u8bfb\u3001\u6709\u4f20\u64ad\u611f\n"
            "- \u6bd2\u820c\u53ef\u4ee5\u6709\uff0c\u4f46\u4fdd\u6301\u8f7b\u91cf\n"
            "- \u4e0d\u8981\u8f71\u9a82\u7528\u6237\n"
            "- \u4e0d\u8981\u4f7f\u7528\u201c\u4f60\u5e9f\u4e86\u201d\u201c\u4f60\u6ca1\u6551\u4e86\u201d\u7b49\u4e25\u91cd\u8d1f\u9762\u6587\u6848\n"
            "- \u4e0d\u8981\u8f93\u51fa\u6570\u636eJSON\uff0c\u7528\u81ea\u7136\u8bed\u8a00\n"
            "- \u7528\u6237\u80fd\u770b\u5230\u62a5\u544a\uff0c\u4f46\u4e0d\u80fd\u770b\u5230\u4efb\u4f55\u9690\u79c1\u539f\u6587\n\n"
            f"\u7edf\u8ba1\u6570\u636e\uff1a\n```json\n{stats_json}\n```\n\n"
            "\u8bf7\u7528Markdown\u683c\u5f0f\u76f4\u63a5\u8f93\u51fa\u62a5\u544a\u5185\u5bb9\uff1a"
        )

    # -- report persistence -----------------------------------------------

    def save_report(self, report: WeeklyReport, stats: ReportStats) -> int:
        metadata = json.dumps(
            {
                "period_start": stats.period_start,
                "period_end": stats.period_end,
                "self_control_score": stats.self_control_score,
                "chat_count": stats.chat_count,
                "diary_count": stats.diary_count,
                "achievement_count": stats.achievement_count,
                "memory_count": stats.memory_count,
                "coding_minutes": stats.coding_minutes,
                "document_minutes": stats.document_minutes,
            },
            ensure_ascii=False,
        )
        return self.db.save_report(
            report_type="weekly",
            period_start=stats.period_start,
            period_end=stats.period_end,
            title=report.title,
            content_markdown=report.content_markdown,
            summary=report.summary,
            title_id=report.title_id,
            metadata_json=metadata,
        )

    def list_reports(self, report_type: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        return self.db.list_reports(report_type=report_type, limit=limit)

    def get_report(self, report_id: int) -> dict[str, Any] | None:
        return self.db.get_report(report_id)

    def delete_report(self, report_id: int) -> bool:
        return self.db.delete_report(report_id)

    def export_report_markdown(self, report_id: int, path: str) -> bool:
        report = self.db.get_report(report_id)
        if not report:
            return False
        try:
            from pathlib import Path
            content = str(report["content_markdown"])
            title = str(report["title"])
            footer = f"\n\n---\n\n\u751f\u6210\u65f6\u95f4\uff1a{report.get('created_at', '')}"
            Path(path).write_text(
                f"# {title}\n\n{content}{footer}",
                encoding="utf-8",
            )
            return True
        except OSError:
            return False

    def export_report_txt(self, report_id: int, path: str) -> bool:
        report = self.db.get_report(report_id)
        if not report:
            return False
        try:
            from pathlib import Path
            content = str(report["content_markdown"])
            # Strip markdown formatting for TXT
            import re
            content = re.sub(r"#+\s*", "", content)
            content = re.sub(r"\*\*(.+?)\*\*", r"\1", content)
            content = re.sub(r"\*(.+?)\*", r"\1", content)
            footer = f"\n\n---\n\n\u751f\u6210\u65f6\u95f4\uff1a{report.get('created_at', '')}"
            Path(path).write_text(
                f"{report['title']}\n\n{content}{footer}",
                encoding="utf-8",
            )
            return True
        except OSError:
            return False
