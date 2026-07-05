from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPoint, QTimer

from logger import get_behavior_logger, get_error_logger


class ActionManager:
    def __init__(self, window) -> None:
        self.window = window
        self.is_playing = False
        self.current_action = "idle"
        self._timers: list[QTimer] = []
        self._origin = QPoint()
        self._origin_opacity = 1.0
        self._origin_emoji = "\U0001f47e"

    def play_action(self, action_name: str, reason: str = "") -> bool:
        if self.is_playing and action_name != "idle":
            print(f"[ActionManager] Skip action={action_name}; busy={self.current_action}")
            get_behavior_logger().info(
                f"skip action={action_name}; busy={self.current_action}"
            )
            return False
        if not self._can_play():
            return False

        try:
            self.stop(restore=False)
            self.is_playing = action_name != "idle"
            self.current_action = action_name
            self._origin = self.window.get_window_position()
            self._origin_opacity = float(self.window.windowOpacity())
            self._origin_emoji = self.window.get_pet_emoji()
            print(f"[ActionManager] Play action={action_name}, reason={reason}")
            get_behavior_logger().info(f"play action={action_name}, reason={reason}")

            actions: dict[str, Callable[[], None]] = {
                "idle": self._play_idle,
                "jump": lambda: self._play_motion("jump", [0, 0, 0, 0, 0], [0, -16, -24, -12, 0], "\U0001f47e"),
                "shake": lambda: self._play_motion("shake", [0, 8, -8, 6, -6, 0], [0, 0, 0, 0, 0, 0], "\U0001f47e"),
                "angry_shake": lambda: self._play_motion("angry_shake", [0, 14, -14, 12, -12, 8, -8, 0], [0] * 8, "\U0001f4a2"),
                "happy_bounce": lambda: self._play_motion("happy_bounce", [0, 0, 0, 0, 0, 0], [0, -18, -8, -22, -6, 0], "\U0001f47e"),
                "sleep": self._play_sleep,
                "cold_freeze": self._play_cold_freeze,
                "crazy_spin": self._play_crazy_spin,
                "notice_user": self._play_notice_user,
            }
            actions.get(action_name, self._play_idle)()
            return True
        except Exception as exc:
            print(f"[ActionManager] Action failed: {type(exc).__name__}: {exc}")
            get_error_logger().error(
                f"action failed: action={action_name}, type={type(exc).__name__}, error={exc}"
            )
            self._finish_action()
            return False

    def stop(self, restore: bool = True) -> None:
        for timer in self._timers:
            timer.stop()
            timer.deleteLater()
        self._timers.clear()
        self.is_playing = False
        self.current_action = "idle"
        if restore and self._can_play():
            self._restore()

    def _can_play(self) -> bool:
        return (
            self.window is not None
            and not getattr(self.window, "is_exiting", False)
            and self.window.isVisible()
        )

    def _play_idle(self) -> None:
        self.window.set_pet_emoji("\U0001f47e")
        self.window.setWindowOpacity(1.0)
        self.is_playing = False
        self.current_action = "idle"

    def _play_sleep(self) -> None:
        self.window.set_pet_emoji("\U0001f634")
        self.window.show_bubble("\u672c\u517d\u8fdb\u5165\u4f4e\u529f\u8017\u6028\u5ff5\u6a21\u5f0f\u3002")
        self.window.setWindowOpacity(0.72)
        self._schedule_finish(2200)

    def _play_cold_freeze(self) -> None:
        self.window.set_pet_emoji("\U0001f9ca")
        self.window.show_bubble("\u51b7\u6218\u4e2d\u3002")
        self.window.setWindowOpacity(0.58)
        self._schedule_finish(1800)

    def _play_notice_user(self) -> None:
        self.window.set_pet_emoji("\U0001f47e")
        self.window.show_bubble("\u5582\uff0c\u522b\u628a\u672c\u517d\u667e\u6210\u684c\u9762\u6807\u672c\u3002")
        self._play_motion("notice_user", [0, 0, 0, 0], [0, -10, 0, -8], "\U0001f47e", interval_ms=110)

    def _play_crazy_spin(self) -> None:
        self.window.set_pet_emoji("\U0001f92f")
        offsets = [(0, 0), (12, -8), (-10, 10), (14, 6), (-12, -6), (8, 12), (0, 0)]
        self._play_offsets(offsets, interval_ms=65)

    def _play_motion(
        self,
        action_name: str,
        x_offsets: list[int],
        y_offsets: list[int],
        emoji: str,
        interval_ms: int = 80,
    ) -> None:
        self.window.set_pet_emoji(emoji)
        offsets = []
        max_len = max(len(x_offsets), len(y_offsets))
        for index in range(max_len):
            x = x_offsets[index] if index < len(x_offsets) else 0
            y = y_offsets[index] if index < len(y_offsets) else 0
            offsets.append((x, y))
        self._play_offsets(offsets, interval_ms=interval_ms)

    def _play_offsets(self, offsets: list[tuple[int, int]], interval_ms: int) -> None:
        index = {"value": 0}
        timer = QTimer(self.window)
        self._timers.append(timer)

        def step() -> None:
            if not self._can_play():
                self.stop(restore=False)
                return
            if index["value"] >= len(offsets):
                self._finish_action()
                return
            dx, dy = offsets[index["value"]]
            self.window.safe_move_to(self._origin.x() + dx, self._origin.y() + dy)
            index["value"] += 1

        timer.timeout.connect(step)
        timer.start(interval_ms)
        step()

    def _schedule_finish(self, delay_ms: int) -> None:
        timer = QTimer(self.window)
        timer.setSingleShot(True)
        timer.timeout.connect(self._finish_action)
        self._timers.append(timer)
        timer.start(delay_ms)

    def _restore(self) -> None:
        self.window.safe_move_to(self._origin.x(), self._origin.y())
        self.window.setWindowOpacity(self._origin_opacity)
        self.window.set_pet_emoji(self._origin_emoji or "\U0001f47e")

    def _finish_action(self) -> None:
        self.stop(restore=True)
