"""WASD rover teleoperation for an interactive Isaac Sim Kit session.

The saved scene continues to own the ROS /cmd_vel subscriber. This helper is
installed by the launcher, publishes only while a drive key is held, and
refuses to compete with a joystick or Nav2 /cmd_vel publisher.
"""

from __future__ import annotations

import time


LINEAR_SPEED = 0.15  # m/s
ANGULAR_SPEED = 0.35  # rad/s
ACCELERATE_FACTOR = 2.0
PUBLISH_INTERVAL = 0.05  # 20 wall Hz
SOURCE_CHECK_INTERVAL = 0.25
KEY_NAMES = ("W", "A", "S", "D", "SPACE")
NODE_NAME = "aiaa_keyboard_drive"


def command_from_keys(keys: set[str]) -> tuple[float, float]:
    """Map simultaneous keys to planar Twist components; opposites cancel."""
    linear_factor = ACCELERATE_FACTOR if "SPACE" in keys else 1.0
    linear = (int("W" in keys) - int("S" in keys)) * LINEAR_SPEED * linear_factor
    angular = (int("A" in keys) - int("D" in keys)) * ANGULAR_SPEED
    return linear, angular


class KeyboardDrive:
    def __init__(self) -> None:
        import carb.input
        import omni.appwindow
        import omni.kit.app
        import omni.timeline
        from omni.kit.hotkeys.core import KeyCombination, get_hotkey_registry
        import rclpy
        from rclpy.context import Context
        from rclpy.node import Node

        self._carb_input = carb.input
        self._window = omni.appwindow.get_default_app_window()
        if self._window is None:
            raise RuntimeError("Keyboard drive needs an interactive Kit window")
        self._input = carb.input.acquire_input_interface()
        self._keyboard = self._window.get_keyboard()
        self._keys = {name: getattr(carb.input.KeyboardInput, name) for name in KEY_NAMES}
        self._pressed: set[str] = set()
        self._last_event: str | None = None
        self._timeline = omni.timeline.get_timeline_interface()
        self._context = Context()
        rclpy.init(context=self._context)
        self._rclpy = rclpy
        self._node = Node(NODE_NAME, context=self._context)
        self._publisher = None
        self._last_publish = 0.0
        self._last_source_check = 0.0
        self._source_blocked = False
        self._warned = False
        self._hotkey_registry = get_hotkey_registry()
        self._play_hotkeys = []
        self._space_combination = KeyCombination(carb.input.KeyboardInput.SPACE)
        self._last_hotkey_check = 0.0
        # Kit binds Space to Play/Pause. Remove only that live binding while
        # keyboard drive is installed; restore it in stop().
        self._suppress_play_hotkey()
        self._key_subscription = self._input.subscribe_to_keyboard_events(
            self._keyboard, self._on_keyboard_event
        )
        self._update_subscription = (
            omni.kit.app.get_app().get_update_event_stream()
            .create_subscription_to_pop(self._on_update, name="aiaa_wasd_drive")
        )
        print("AIAA_KEYBOARD_DRIVE ready: W/S forward/reverse, A/D turn, hold Space to accelerate; click Play first", flush=True)

    def _suppress_play_hotkey(self) -> None:
        # The toolbar may register after the scene hook on a fresh GUI launch.
        for hotkey in self._hotkey_registry.get_all_hotkeys_for_key(
                self._space_combination):
            if (hotkey.hotkey_ext_id == "omni.kit.widget.toolbar"
                    and hotkey.action and hotkey.action.id == "toolbar::play"
                    and self._hotkey_registry.deregister_hotkey(hotkey)):
                self._play_hotkeys.append(hotkey)

    def _on_keyboard_event(self, event, *_) -> bool:
        # Consume these keys during Play so Space does not pause the timeline
        # and W does not switch to the move gizmo.
        if not self._timeline.is_playing() or event.input not in self._keys.values():
            return False
        name = next(name for name, key in self._keys.items() if key == event.input)
        self._last_event = f"{name}:{event.type.name}"
        if event.type in (self._carb_input.KeyboardEventType.KEY_PRESS,
                          self._carb_input.KeyboardEventType.KEY_REPEAT):
            self._pressed.add(name)
        elif event.type == self._carb_input.KeyboardEventType.KEY_RELEASE:
            self._pressed.discard(name)
        else:
            return True
        self._send_current(time.monotonic())
        return True

    def _other_command_source(self, now: float) -> bool:
        if now - self._last_source_check < SOURCE_CHECK_INTERVAL:
            return self._source_blocked
        self._last_source_check = now
        publishers = self._node.get_publishers_info_by_topic("/cmd_vel")
        self._source_blocked = any(item.node_name != NODE_NAME for item in publishers)
        if self._source_blocked and not self._warned:
            names = sorted({item.node_name for item in publishers if item.node_name != NODE_NAME})
            print(f"AIAA_KEYBOARD_DRIVE blocked: /cmd_vel already has publisher(s) {names}", flush=True)
            self._warned = True
        elif not self._source_blocked:
            self._warned = False
        return self._source_blocked

    def _publish(self, linear: float, angular: float) -> None:
        from geometry_msgs.msg import Twist

        if self._publisher is None:
            self._publisher = self._node.create_publisher(Twist, "/cmd_vel", 10)
        message = Twist()
        message.linear.x = linear
        message.angular.z = angular
        self._publisher.publish(message)

    def _release(self) -> None:
        if self._publisher is not None:
            self._publish(0.0, 0.0)
            self._node.destroy_publisher(self._publisher)
            self._publisher = None

    def _send_current(self, now: float) -> None:
        linear, angular = command_from_keys(self._pressed)
        if not linear and not angular:
            self._release()
            return
        if self._other_command_source(now):
            self._release()
            return
        self._publish(linear, angular)
        self._last_publish = now

    def _on_update(self, _event) -> None:
        now = time.monotonic()
        if now - self._last_hotkey_check >= 1.0:
            self._last_hotkey_check = now
            self._suppress_play_hotkey()
        if now - self._last_publish < PUBLISH_INTERVAL:
            return
        self._last_publish = now
        if not self._timeline.is_playing() or not self._window.is_focused():
            self._pressed.clear()
            self._release()
            return
        self._pressed = {
            name for name, key in self._keys.items()
            if self._input.get_keyboard_value(self._keyboard, key) > 0.0
        }
        self._send_current(now)

    def stop(self) -> None:
        self._release()
        if self._update_subscription is not None:
            self._update_subscription.unsubscribe()
            self._update_subscription = None
        if self._key_subscription is not None:
            self._input.unsubscribe_to_keyboard_events(self._keyboard, self._key_subscription)
            self._key_subscription = None
        for hotkey in self._play_hotkeys:
            self._hotkey_registry.register_hotkey(hotkey)
        self._play_hotkeys.clear()
        self._node.destroy_node()
        self._rclpy.shutdown(context=self._context)


_active_drive: KeyboardDrive | None = None


def start() -> KeyboardDrive:
    """Start once per Kit process; useful from the launcher or the MCP console."""
    global _active_drive
    if _active_drive is None:
        _active_drive = KeyboardDrive()
    return _active_drive


def stop() -> None:
    global _active_drive
    if _active_drive is not None:
        _active_drive.stop()
        _active_drive = None
