"""Seed finished hospital inquiries on the local Seoul rehearsal server."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sys
import time
from urllib.request import ProxyHandler, build_opener

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP.parent), str(APP)]
from seoul_demo import load_catalog
from server import db, service


FIXTURE = "finished-hospital-history-v1"
# Number, age, symptom, simulated priority, hospitals, question and answer.
CASES = (
    ("01", 34, "계단에서 접질린 오른쪽 발목 통증", 1, ["H01", "H03"],
     "다친 쪽과 다친 시각을 확인해 주세요.", "오른쪽 발목이고, 30분 전에 다쳤습니다."),
    ("02", 8, "발열과 기침", 2, ["H02", "H06"],
     "마지막으로 잰 체온이 몇 도인가요?", "출발 전 측정한 체온은 38.2도입니다."),
    ("03", 67, "보행 중 어지럼과 메스꺼움", 2, ["H01", "H06"],
     "현재 의사소통이 가능한가요?", "의식이 명료하고 질문에 대답합니다."),
    ("04", 46, "유리 파편에 베인 왼쪽 손", 1, ["H03", "H02"],
     "현장에서 어떤 처치를 했나요?", "상처 부위를 압박하고 드레싱했습니다."),
)


def rehearsal_database(port):
    opener = build_opener(ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{port}/api/team-runtime", timeout=5) as response:
        info = json.load(response)
    database = info.get("database", {})
    if (info.get("synthetic") is not True or info.get("external_hospital_messages") is not False
            or info.get("travel_provider") != "synthetic" or database.get("valid") is not True):
        raise ValueError("서울 시연용 합성 서버를 확인할 수 없습니다.")
    path = Path(database["path"]).resolve(strict=True)
    allowed = [APP / ".local" / subdir for subdir in ("team-chat", "test-runs")]
    if not any(path.is_relative_to(directory.resolve()) for directory in allowed):
        raise ValueError("현재 체크아웃의 시연 DB만 사용할 수 있습니다.")
    return path


def seed_finished(path):
    catalog = load_catalog()
    origin = catalog["origin"]
    start = int(time.time()) - 86400
    created = 0
    # Publish only complete cases. A failed or concurrent run never leaves a pending example.
    with closing(db.connect(path)) as conn, db.transaction(conn):
        names = dict(conn.execute("SELECT id,name FROM hospitals WHERE source='synthetic'"))
        expected_names = {h["id"]: h.get("display_name", h["name"]) for h in catalog["hospitals"]}
        if names != expected_names:
            raise ValueError("서울 시연 병원 목록이 일치하지 않습니다.")
        for index, (number, age, symptom, priority, hospitals, question, answer) in enumerate(CASES):
            pid = "Q119-TEST-HISTORY-" + number
            existing = conn.execute("SELECT state,extra FROM patients WHERE id=?", (pid,)).fetchone()
            if existing:
                if json.loads(existing["extra"]).get("demo_set") != FIXTURE or existing["state"] != "CANCELLED":
                    raise ValueError(f"기존 기록과 예시 ID가 겹칩니다: {pid}")
                continue
            at = start + index * 600
            service.create_patient(conn, at, pid, dict(
                reporter_role="transporter", consent=True, age=age, symptoms=symptom,
                consciousness="alert", breathing="normal", priority_source="expert", priority=priority,
                lat=origin["lat"], lon=origin["lon"], extra={"synthetic_fixture": True, "demo_set": FIXTURE},
            ), actor="시연 구급대")
            patient = service.send_inquiries(conn, at + 30, pid, hospitals, actor="시연 구급대")
            for inquiry in patient["inquiries"]:
                service.respond(conn, at + 60, inquiry["id"], "question", "시연 담당자", question=question)
                service.answer_question(conn, at + 90, pid, inquiry["id"], answer, actor="시연 구급대")
            service.cancel_patient(conn, at + 120, pid, "시연 예시 문의 종료", actor="시연 구급대")
            created += 1
    return created


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18033, help="로컬 합성 팀 서버 포트")
    args = parser.parse_args()
    print(f"종료된 예시 환자 {seed_finished(rehearsal_database(args.port))}건 추가")
