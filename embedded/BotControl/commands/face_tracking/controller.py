import threading
import time
import os
from typing import Callable, Optional, Tuple
import cv2 as cv
from . import PID


class FaceTrackingController:
    """
    얼굴을 검출하고 팔을 움직여 따라가도록 제어하는 페이스 트래킹 컨트롤러.

    레퍼런스 구현과 유사한 PID 제어기를 사용하며, 콜백을 통해 주기적으로
    상태 업데이트를 발행합니다.

    콜백 시그니처: callback(event: dict)
    이벤트 예시: {
        "type": "face_tracking", "detected": bool, "bbox": {x,y,w,h}?,
        "joints": [s1..s6], "ts": "..."
    }
    """

    def __init__(
        self,
        arm_device,  # Arm_Lib.Arm_Device()
        camera_index: int = 0,
        update_interval_ms: int = 200,
        control_config: Optional[dict] = None,
    ):
        self._arm = arm_device
        self._camera_index = camera_index
        self._update_interval_ms = max(50, update_interval_ms)
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        # 외부에서 Arm I/O 공유 락을 주입(setter)할 수 있습니다. 미제공 시 내부 락 사용.
        self._arm_lock: Optional[threading.Lock] = None
        self._callback: Optional[Callable[[dict], None]] = None

        # PID 및 타깃 상태값
        self._target_servox = 90
        self._target_servoy = 45
        # 공용 PID 구현 사용(face_follow.py와 일관)
        self._pid_x = PID.PositionalPID(0.25, 0.1, 0.05)
        self._pid_y = PID.PositionalPID(0.25, 0.1, 0.05)

        mount_cfg = {}
        if isinstance(control_config, dict):
            ft_cfg = control_config.get("face_tracking")
            if isinstance(ft_cfg, dict):
                mount_cfg = ft_cfg.get("mount") or ft_cfg

        self._mount_mode = str(mount_cfg.get("mode", "tabletop")).lower()
        self._mount_alpha = float(mount_cfg.get("filter_alpha", 0.25))
        self._mount_s1_base = float(mount_cfg.get("s1_base", 110.0))
        self._mount_s1_gain = float(mount_cfg.get("s1_gain", 35.0))
        self._mount_s1_min = float(mount_cfg.get("s1_min", 30.0))
        self._mount_s1_max = float(mount_cfg.get("s1_max", 160.0))
        self._mount_s2_base = float(mount_cfg.get("s2_base", 140.0))
        self._mount_s2_gain = float(mount_cfg.get("s2_gain", 45.0))
        self._mount_s2_min = float(mount_cfg.get("s2_min", 40.0))
        self._mount_s2_max = float(mount_cfg.get("s2_max", 170.0))
        self._mount_s3_base = float(mount_cfg.get("s3_base", 70.0))
        self._mount_s3_gain = float(mount_cfg.get("s3_gain", 0.4))
        self._mount_s3_min = float(mount_cfg.get("s3_min", 40.0))
        self._mount_s3_max = float(mount_cfg.get("s3_max", 110.0))
        self._mount_s4_base = float(mount_cfg.get("s4_base", 70.0))
        self._mount_s4_gain = float(mount_cfg.get("s4_gain", 0.4))
        self._mount_s4_min = float(mount_cfg.get("s4_min", 40.0))
        self._mount_s4_max = float(mount_cfg.get("s4_max", 110.0))
        self._mount_s5_base = float(mount_cfg.get("s5_base", 180.0))
        self._mount_s6_base = float(mount_cfg.get("s6_base", 180.0))
        start_pose_cfg = mount_cfg.get("start_pose")
        if (
            isinstance(start_pose_cfg, (list, tuple))
            and len(start_pose_cfg) == 6
            and all(isinstance(v, (int, float)) for v in start_pose_cfg)
        ):
            self._start_pose = [int(v) for v in start_pose_cfg]
        else:
            self._start_pose = [90, 115, 25, 25, 180, 180]
        self._start_pose_time = int(mount_cfg.get("start_pose_time", 800))
        self._mapped_angles = [None] * 6

        # 이 컨트롤러와 같은 폴더의 캐스케이드를 우선 로드하고, 없으면 cv2 기본 경로 사용
        local_dir = os.path.dirname(os.path.abspath(__file__))
        local_cascade = os.path.join(local_dir, "haarcascade_frontalface_default.xml")
        if os.path.isfile(local_cascade):
            self._face_cascade = cv.CascadeClassifier(local_cascade)
        else:
            self._face_cascade = cv.CascadeClassifier(
                cv.data.haarcascades + "haarcascade_frontalface_default.xml"
            )

    def set_callback(self, callback: Callable[[dict], None]):
        self._callback = callback

    def set_arm_io_lock(self, lock: threading.Lock):
        """컴포넌트 간 Arm_Lib 접근을 직렬화하기 위해 공유 Arm I/O 락을 주입합니다."""
        self._arm_lock = lock

    def start(self) -> bool:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return False
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run, name="FaceTrackingThread", daemon=True
            )
            self._apply_start_pose()
            self._thread.start()
            return True

    def stop(self) -> bool:
        with self._lock:
            if not self._thread:
                return False
            self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        with self._lock:
            self._thread = None
        return True

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _emit(self, event: dict):
        cb = self._callback
        if cb:
            try:
                cb(event)
            except Exception:
                pass

    def _apply_start_pose(self):
        if self._arm is None or not self._start_pose:
            return
        try:
            if self._arm_lock is not None:
                with self._arm_lock:
                    self._arm.Arm_serial_servo_write6_array(
                        self._start_pose, self._start_pose_time
                    )
            else:
                self._arm.Arm_serial_servo_write6_array(
                    self._start_pose, self._start_pose_time
                )
            for idx, val in enumerate(self._start_pose):
                if idx < len(self._mapped_angles):
                    self._mapped_angles[idx] = float(val)
        except Exception:
            pass

    @staticmethod
    def _clamp(value: float, lower: float, upper: float) -> float:
        return max(lower, min(upper, value))

    def _smooth_angle(self, idx: int, target: float) -> float:
        alpha = max(0.0, min(1.0, self._mount_alpha))
        prev = self._mapped_angles[idx]
        if prev is None or alpha == 0.0:
            self._mapped_angles[idx] = target
            return target
        value = prev + alpha * (target - prev)
        self._mapped_angles[idx] = value
        return value

    def _map_joints(
        self,
        point_x: float,
        point_y: float,
        fallback: Optional[list],
    ) -> Optional[list]:
        if fallback is None:
            return None

        # 추적 중 S5/S6는 항상 180도로 유지
        if len(fallback) >= 6:
            fallback[4] = 180
            fallback[5] = 180

        if self._mount_mode not in {"arm_left", "arm_right"}:
            return fallback

        offset_x = (320.0 - point_x) / 320.0
        offset_y = (240.0 - point_y) / 240.0
        offset_x = max(-1.5, min(1.5, offset_x))
        offset_y = max(-1.5, min(1.5, offset_y))

        s2 = self._clamp(
            self._mount_s2_base + offset_x * self._mount_s2_gain,
            self._mount_s2_min,
            self._mount_s2_max,
        )

        if self._mount_mode == "arm_left":
            s1_offset = -offset_y
        else:  # arm_right
            s1_offset = offset_y

        s1 = self._clamp(
            self._mount_s1_base + s1_offset * self._mount_s1_gain,
            self._mount_s1_min,
            self._mount_s1_max,
        )

        delta = s1 - self._mount_s1_base
        s3 = self._clamp(
            self._mount_s3_base + delta * self._mount_s3_gain,
            self._mount_s3_min,
            self._mount_s3_max,
        )
        s4 = self._clamp(
            self._mount_s4_base + delta * self._mount_s4_gain,
            self._mount_s4_min,
            self._mount_s4_max,
        )

        mapped = [
            int(round(self._smooth_angle(0, s1))),
            int(round(self._smooth_angle(1, s2))),
            int(round(self._smooth_angle(2, s3))),
            int(round(self._smooth_angle(3, s4))),
            int(round(self._mount_s5_base)),
            int(round(self._mount_s6_base)),
        ]
        return mapped

    def _rate_limit_pair(self, joints: Optional[list]) -> Optional[Tuple[int, int]]:
        if joints is None:
            return None
        if self._mount_mode in {"arm_left", "arm_right"}:
            return int(joints[0]), int(joints[1])
        return int(joints[0]), int(joints[2]) * 2

    def _run(self):
        cap = cv.VideoCapture(self._camera_index)
        try:
            if not cap.isOpened():
                self._emit(
                    {
                        "type": "face_tracking",
                        "status": "error",
                        "error": "camera_open_failed",
                    }
                )
                return
            last_emit = 0.0
            last_cmd = 0.0
            last_pair: Optional[Tuple[int, int]] = None
            min_cmd_interval = 0.15  # 초 단위. 서보 명령 빈도를 제한
            min_angle_delta = 1  # 도(degree) 단위. 미세 조정은 무시
            interval_s = self._update_interval_ms / 1000.0

            while not self._stop_event.is_set():
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.02)
                    continue
                frame = cv.resize(frame, (640, 480))
                gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
                faces = self._face_cascade.detectMultiScale(
                    gray, scaleFactor=1.3, minNeighbors=5
                )

                bbox: Optional[Tuple[int, int, int, int]] = None
                if len(faces) > 0:
                    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                    if w >= 10 and h >= 10:
                        bbox = (int(x), int(y), int(w), int(h))
                        point_x = x + w / 2.0
                        point_y = y + h / 2.0

                        dead_zone_hit = 260 < x < 380 and 180 < y < 300
                        move_block_x = 1 if dead_zone_hit else 0
                        move_block_y = 1 if dead_zone_hit else 0

                        # X축(팬) 갱신
                        if not (
                            (
                                self._target_servox >= 180
                                and point_x <= 320
                                and move_block_x == 1
                            )
                            or (
                                self._target_servox <= 0
                                and point_x >= 320
                                and move_block_x == 1
                            )
                        ):
                            if move_block_x == 0:
                                self._pid_x.SystemOutput = point_x
                                self._pid_x.SetStepSignal(320)
                                self._pid_x.SetInertiaTime(0.01, 0.1)
                                target_valuex = int(1500 + self._pid_x.SystemOutput)
                                self._target_servox = int((target_valuex - 500) / 10)
                                if self._target_servox > 180:
                                    self._target_servox = 180
                                if self._target_servox < 0:
                                    self._target_servox = 0

                        # Y축(틸트) 갱신
                        if not (
                            (
                                self._target_servoy >= 180
                                and point_y <= 240
                                and move_block_y == 1
                            )
                            or (
                                self._target_servoy <= 0
                                and point_y >= 240
                                and move_block_y == 1
                            )
                        ):
                            if move_block_y == 0:
                                self._pid_y.SystemOutput = point_y
                                self._pid_y.SetStepSignal(240)
                                self._pid_y.SetInertiaTime(0.01, 0.1)
                                target_valuey = int(1500 + self._pid_y.SystemOutput)
                                self._target_servoy = (
                                    int((target_valuey - 500) / 10) - 45
                                )
                                if self._target_servoy > 360:
                                    self._target_servoy = 360
                                if self._target_servoy < 0:
                                    self._target_servoy = 0

                        joints = [
                            self._target_servox / 1.0,
                            135,
                            self._target_servoy / 2.0,
                            self._target_servoy / 2.0,
                            90,
                            30,
                        ]
                        joints = self._map_joints(point_x, point_y, joints)
                        rate_pair = self._rate_limit_pair(joints)
                        if joints is not None and rate_pair is not None:
                            # 서보 명령에 레이트 리밋을 적용하고, 미세한 변경은 무시하여 떨림(jitter) 방지
                            now_cmd = time.time()
                            should_send = False
                            if last_pair is None:
                                should_send = True
                            else:
                                if (
                                    abs(rate_pair[0] - last_pair[0]) >= min_angle_delta
                                    or abs(rate_pair[1] - last_pair[1])
                                    >= min_angle_delta
                                ):
                                    should_send = True
                            if should_send and (now_cmd - last_cmd) >= min_cmd_interval:
                                try:
                                    if self._arm_lock is not None:
                                        with self._arm_lock:
                                            self._arm.Arm_serial_servo_write6_array(
                                                joints, 500
                                            )
                                    else:
                                        self._arm.Arm_serial_servo_write6_array(
                                            joints, 500
                                        )
                                except Exception:
                                    pass
                                last_cmd = now_cmd
                                last_pair = rate_pair
                else:
                    joints = None

                now = time.time()
                if (now - last_emit) >= interval_s:
                    payload = {
                        "type": "face_tracking",
                        "status": "running",
                        "detected": bbox is not None,
                    }
                    if bbox is not None:
                        x, y, w, h = bbox
                        payload["bbox"] = {"x": x, "y": y, "w": w, "h": h}
                    if "joints" in locals() and joints is not None:
                        payload["joints"] = [int(j) for j in joints]
                    self._emit(payload)
                    last_emit = now

                time.sleep(0.01)
        finally:
            try:
                cap.release()
            except Exception:
                pass
