"""ID7 – Xếp lịch học bằng CSP: quay lui (backtracking) + heuristic MRV.

Biến      : từng buổi học cần xếp, vd ("Toan", 1), ("Toan", 2), ("Ly", 1)...
Miền      : các khung giờ nằm trong buổi rảnh người dùng chọn (ngày, giờ bắt đầu, giờ kết thúc)
Ràng buộc : - các buổi không chồng lên nhau
            - tối đa MAX_PER_DAY buổi mỗi ngày
            - một môn tối đa 1 buổi mỗi ngày
Thứ tự    : MRV chọn buổi còn ÍT khung hợp lệ nhất (hòa thì môn ưu tiên trước);
            khung có xác suất hoàn thành CAO NHẤT (từ logistic regression) được thử
            trước, môn ưu tiên được cộng PRIORITY_BONUS vào điểm khung.
"""
import unicodedata
from dataclasses import dataclass

DAY_NAMES = ["Thu 2", "Thu 3", "Thu 4", "Thu 5", "Thu 6", "Thu 7", "Chu nhat"]
PRIORITY_BONUS = 0.1
# Buổi trong ngày; ngày rảnh mà không chọn buổi nào thì tính cả ngày (FULL_DAY)
PARTS = {"sang": ("07:00", "11:30"), "chieu": ("13:00", "17:30"), "toi": ("18:30", "22:30")}
FULL_DAY = ("07:00", "22:30")


def norm(name):
    """So tên môn không phân biệt hoa/thường, có dấu/không dấu: "Hóa học" == "hoa hoc"."""
    s = unicodedata.normalize("NFD", str(name or "")).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").strip().lower()


def to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def to_hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@dataclass(frozen=True)
class Slot:
    day: int
    start: int   # phút tính từ 0:00
    end: int


def overlap(a, b):
    return a.day == b.day and a.start < b.end and b.start < a.end


def free_windows(free_days):
    """free_days: mỗi phần tử là số thứ (0 = Thứ 2 ... 6 = CN) -> cả ngày,
    hoặc {"day": 0, "parts": ["sang", "toi"]}; "parts" rỗng/thiếu -> cả ngày.
    Trả về [(day, phút bắt đầu, phút kết thúc)]. Sai thứ hoặc sai buổi -> ValueError."""
    windows = []
    for item in free_days:
        day, parts = (item, []) if not isinstance(item, dict) else (item.get("day"), item.get("parts") or [])
        day = int(day)
        if not 0 <= day <= 6:
            raise ValueError(f"Thu khong hop le: {day}")
        if not parts:
            windows.append((day, to_min(FULL_DAY[0]), to_min(FULL_DAY[1])))
            continue
        for p in parts:
            key = norm(p)
            if key not in PARTS:
                raise ValueError(f"Buoi khong hop le: {p}")
            windows.append((day, to_min(PARTS[key][0]), to_min(PARTS[key][1])))
    return windows


def build_slots(windows, session_min, step=30):
    """Tạo các khung (dài session_min, cách nhau step phút) nằm trọn trong từng buổi rảnh."""
    slots = []
    for day, w_start, w_end in windows:
        t = w_start
        while t + session_min <= w_end:
            slots.append(Slot(day, t, t + session_min))
            t += step
    return list(dict.fromkeys(slots))   # bỏ trùng nếu cùng ngày được gửi 2 lần


def solve(subjects, slots, score_fn, max_per_day=3, node_limit=200000, priority=""):
    """subjects: [{"name": "Toan", "sessions": 2}, ...]
    score_fn(slot) -> xác suất hoàn thành 0..1.
    priority: tên môn ưu tiên (có thể rỗng).
    Trả về (dict biến -> Slot) hoặc None nếu không xếp được."""
    variables = [(s["name"], k) for s in subjects for k in range(int(s["sessions"]))]
    scores = {sl: score_fn(sl) for sl in slots}
    pri = norm(priority)

    def is_pri(var):
        return bool(pri) and norm(var[0]) == pri

    def value(var, slot):
        return scores[slot] + (PRIORITY_BONUS if is_pri(var) else 0.0)
    assign = {}
    nodes = 0

    def consistent(var, slot):
        same_day = [sl for sl in assign.values() if sl.day == slot.day]
        if len(same_day) >= max_per_day:
            return False
        if any(overlap(slot, sl) for sl in assign.values()):
            return False
        if any(v[0] == var[0] and sl.day == slot.day for v, sl in assign.items()):
            return False
        return True

    def legal_values(var):
        return [sl for sl in slots if consistent(var, sl)]

    def backtrack():
        nonlocal nodes
        nodes += 1
        if nodes > node_limit:
            return False
        unassigned = [v for v in variables if v not in assign]
        if not unassigned:
            return True
        # MRV: chọn biến còn ít giá trị hợp lệ nhất; hòa thì môn ưu tiên chọn trước
        var = min(unassigned, key=lambda v: (len(legal_values(v)), not is_pri(v)))
        # Thử khung có điểm (xác suất + thưởng ưu tiên) cao nhất trước
        for slot in sorted(legal_values(var), key=lambda sl: -value(var, sl)):
            assign[var] = slot
            if backtrack():
                return True
            del assign[var]
        return False

    return (dict(assign) if backtrack() else None), scores
