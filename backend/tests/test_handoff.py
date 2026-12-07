"""换管签收工作流测试：按梯交割、补件验证责任、权限隔离与监察复查。"""
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.store import store


class HandoffWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db_dir = tempfile.mkdtemp()
        os.environ["WORKBENCH_DB"] = str(Path(cls.db_dir) / "workbench.sqlite3")
        os.environ["DISPATCH_DB"] = str(Path(cls.db_dir) / "dispatch.sqlite3")
        # store 单例可能已被其他测试模块初始化，这里重新引导到独立数据库。
        store.path = Path(os.environ["WORKBENCH_DB"])
        store.bootstrap()

        from app.main import app
        cls.client = TestClient(app)

    def setUp(self):
        # 每个用例前恢复种子快照，保证用例之间互不污染。
        from app.seed import SEED_ROWS
        import json
        import sqlite3
        with sqlite3.connect(store.path) as db:
            db.execute("DELETE FROM modules")
            db.executemany(
                "INSERT INTO modules VALUES (?,?)",
                [(name, json.dumps(rows, ensure_ascii=False))
                 for name, rows in SEED_ROWS.items()],
            )

    # ------------------------------------------------------------ 辅助
    def apply(self, elevator, new_unit, items, mode, applicant="申请人甲", remark=""):
        return self.client.post("/api/handoff/applications", json={
            "电梯编号": elevator,
            "新使用单位": new_unit,
            "关联整改": items,
            "补件处理方式": mode,
            "申请人": applicant,
            "申请说明": remark,
        })

    def find_rect(self, rect_id):
        return self.client.get(f"/api/rectification/{rect_id}").json()

    # ------------------------------------------------------------ 申请校验
    def test_01_apply_must_bind_existing_elevator(self):
        resp = self.apply("TJ-NOPE-999", "城投物业公司", [], "接件待验")
        self.assertEqual(resp.status_code, 404)

    def test_02_apply_rejects_same_unit(self):
        resp = self.apply("TJ-20230002", "市中心医院", [], "接件待验")
        self.assertEqual(resp.status_code, 409)

    def test_03_apply_rejects_other_elevator_item_even_same_address(self):
        # 整改4属于同址另一台电梯 TJ-20240007，不能随 TJ-20240006 一起转移。
        resp = self.apply("TJ-20240006", "金街新物业", [4], "接件待验")
        self.assertEqual(resp.status_code, 409)
        self.assertIn("不能随", resp.json()["detail"])

    def test_04_apply_rejects_other_elevator_item(self):
        # 整改2属于 TJ-20230002，不能在 TJ-20240006 的申请中交接。
        resp = self.apply("TJ-20240006", "金街新物业", [2], "先验后交")
        self.assertEqual(resp.status_code, 409)
        self.assertIn("不能随", resp.json()["detail"])

    def test_04b_apply_rejects_closed_rectification_same_elevator(self):
        from app.services.handoff import HandoffService
        from app.store import store as data_store
        # 把整改3置为已结案（仍挂在 TJ-20240006 下），再申请交接应被拒绝。
        with data_store.edit("rectification"):
            item = data_store.find("rectification", 3)
            item["status"] = "已结案"
            item["pending"] = False
        with self.assertRaises(Exception) as ctx:
            HandoffService().apply(
                elevator_code="TJ-20240006", new_unit="金街新物业", item_ids=[3],
                mode="接件待验", applicant="申请人甲", remark="",
            )
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("已结案", ctx.exception.detail)

    def test_05_duplicate_application_conflicts(self):
        self.assertEqual(self.apply("TJ-20230002", "城投物业公司", [1, 2], "先验后交").status_code, 200)
        resp = self.apply("TJ-20230002", "城投物业公司", [1], "先验后交")
        self.assertEqual(resp.status_code, 409)

    # ------------------------------------------------------------ 先验后交
    def test_06_verify_first_mode_blocks_sign_with_pending_material(self):
        resp = self.apply("TJ-20230002", "城投物业公司", [1, 2], "先验后交")
        hand_id = resp.json()["entry"]["id"]
        sign = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "城投物业公司", "签收人": "新单位经办人",
        })
        self.assertEqual(sign.status_code, 409)
        self.assertIn("先验后交", sign.json()["detail"])

    def test_07_old_unit_verifies_then_handoff_completes(self):
        hand_id = self.apply("TJ-20230002", "城投物业公司", [1, 2], "先验后交").json()["entry"]["id"]

        # 签收生效前，旧单位可以先验收自己送达的待验补件。
        verify = self.client.post(
            "/api/handoff/rectifications/1/materials/MAT-2025-001/verify",
            json={"验收单位": "市中心医院", "验收结论": "合格"},
        )
        self.assertEqual(verify.status_code, 200)
        self.assertEqual(verify.json()["entry"]["当前材料状态"], "合格")

        sign = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "城投物业公司", "签收人": "新单位经办人",
        })
        self.assertEqual(sign.status_code, 200)
        entry = sign.json()["entry"]
        self.assertTrue(entry["签收回执编号"])
        self.assertEqual(entry["状态"], "已签收")

        # 电梯档案使用单位随签收生效；整改归属转移，原编号与原提交单位保留。
        elevator = self.client.get("/api/elevator/2").json()
        self.assertEqual(elevator["使用单位"], "城投物业公司")
        rect1 = self.find_rect(1)
        self.assertEqual(rect1["归属单位"], "城投物业公司")
        self.assertEqual(rect1["原提交单位"], "市中心医院")
        material = rect1["材料记录"][0]
        self.assertEqual(material["资料编号"], "MAT-2025-001")
        self.assertEqual(material["提交单位"], "市中心医院")
        self.assertEqual(material["验收单位"], "市中心医院")

    def test_08_recheck_uses_old_unit_accepted_material(self):
        hand_id = self.apply("TJ-20230002", "城投物业公司", [1, 2], "先验后交").json()["entry"]["id"]
        self.client.post(
            "/api/handoff/rectifications/1/materials/MAT-2025-001/verify",
            json={"验收单位": "市中心医院", "验收结论": "合格"},
        )
        receipt = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "城投物业公司", "签收人": "新单位经办人",
        }).json()["entry"]["签收回执编号"]

        # 原单位先验签：复查直接使用那次已受理补件，一次通过。
        recheck = self.client.post(f"/api/handoff/receipts/{receipt}/recheck", json={
            "值班员": "值班员陈刚", "复查结论": "通过", "复查说明": "接管范围与回执一致",
        })
        self.assertEqual(recheck.status_code, 200)
        supervise = [r for r in self.client.get("/api/supervise").json()["items"]
                     if r.get("关联回执") == receipt]
        self.assertEqual(len(supervise), 1)
        self.assertEqual(supervise[0]["原单位已受理补件"][0]["资料编号"], "MAT-2025-001")

    # ------------------------------------------------------------ 接件待验
    def test_09_take_over_mode_transfers_pending_material_with_clear_duty(self):
        hand_id = self.apply("TJ-20230002", "城投物业公司", [1, 2], "接件待验").json()["entry"]["id"]
        sign = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "城投物业公司", "签收人": "新单位经办人",
        })
        self.assertEqual(sign.status_code, 200)
        entry = sign.json()["entry"]
        # 未验补件被新单位接走，验证责任明确归新单位。
        self.assertEqual(entry["验证责任"]["RECT-2025-001"], "城投物业公司")
        rect1 = self.find_rect(1)
        self.assertEqual(rect1["材料记录"][0]["补交归属"], "城投物业公司")
        self.assertEqual(rect1["材料记录"][0]["材料状态"], "待验")

    def test_10_same_address_other_elevator_not_transferred(self):
        # 6、7号电梯同址；只签收6号，7号的使用单位与整改均不受影响。
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "金街新物业", "签收人": "物业经理",
        })
        self.assertEqual(self.client.get("/api/elevator/6").json()["使用单位"], "金街新物业")
        self.assertEqual(self.client.get("/api/elevator/7").json()["使用单位"], "金街商业管理公司")
        rect4 = self.find_rect(4)
        self.assertEqual(rect4["归属单位"], "金街商业管理公司")
        detail = self.client.get(f"/api/handoff/applications/{hand_id}").json()
        self.assertEqual(detail["同址不随转"], [])  # 7号电梯的整改4已结案，无未结事项被搭车

    def test_11_old_unit_loses_write_but_keeps_read(self):
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "金街新物业", "签收人": "物业经理",
        })
        # 旧单位对已交割的新办事项没有改动权限。
        denied = self.client.post("/api/handoff/rectifications/3/materials", json={
            "办理单位": "金街商业管理公司", "材料说明": "旧单位尝试补交",
        })
        self.assertEqual(denied.status_code, 403)
        # 但仍可查自己提交过的资料（整改3原提交单位是旧单位）。
        readable = self.client.get(
            "/api/handoff/rectifications/submitted",
            params={"unit": "金街商业管理公司"},
        )
        self.assertEqual(readable.status_code, 200)
        self.assertIn(3, [row["id"] for row in readable.json()])

    def test_12_new_unit_supplement_recorded_under_actual_owner(self):
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "金街新物业", "签收人": "物业经理",
        })
        resp = self.client.post("/api/handoff/rectifications/3/materials", json={
            "办理单位": "金街新物业", "材料说明": "蓄电池合格证明", "资料编号": "MAT-NEW-003",
        })
        self.assertEqual(resp.status_code, 200)
        material = resp.json()["entry"]["材料记录"][-1]
        self.assertEqual(material["资料编号"], "MAT-NEW-003")
        self.assertEqual(material["补交归属"], "金街新物业")

    def test_13_recheck_blocked_until_pending_material_verified(self):
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        receipt = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "金街新物业", "签收人": "物业经理",
        }).json()["entry"]["签收回执编号"]
        self.client.post("/api/handoff/rectifications/3/materials", json={
            "办理单位": "金街新物业", "材料说明": "蓄电池合格证明", "资料编号": "MAT-NEW-003",
        })
        blocked = self.client.post(f"/api/handoff/receipts/{receipt}/recheck", json={
            "值班员": "值班员陈刚", "复查结论": "通过", "复查说明": "",
        })
        self.assertEqual(blocked.status_code, 409)

        # 新单位据交接清单验证同一份材料并提交结论，复查随即通过。
        self.client.post(
            "/api/handoff/rectifications/3/materials/MAT-NEW-003/verify",
            json={"验收单位": "金街新物业", "验收结论": "合格"},
        )
        ok = self.client.post(f"/api/handoff/receipts/{receipt}/recheck", json={
            "值班员": "值班员陈刚", "复查结论": "通过", "复查说明": "补件验证责任已履行",
        })
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["entry"]["状态"], "已复查")

    def test_14_duplicate_sign_returns_single_confirmation(self):
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        payload = {"签收单位": "金街新物业", "签收人": "物业经理"}
        first = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json=payload).json()
        before = len(self.client.get("/api/rectification").json()["items"])
        second = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json=payload)
        after = len(self.client.get("/api/rectification").json()["items"])
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.json()["entry"]["重复签收"])
        self.assertEqual(
            second.json()["entry"]["签收回执编号"],
            first["entry"]["签收回执编号"],
        )
        self.assertEqual(before, after)  # 不产生重复未结整改

    def test_15_wrong_unit_cannot_sign(self):
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        resp = self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "路人单位", "签收人": "无关人员",
        })
        self.assertEqual(resp.status_code, 403)

    def test_16_close_right_belongs_to_single_current_owner(self):
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "金街新物业", "签收人": "物业经理",
        })
        self.client.post("/api/handoff/rectifications/3/materials", json={
            "办理单位": "金街新物业", "材料说明": "蓄电池合格证明", "资料编号": "MAT-NEW-003",
        })
        self.client.post(
            "/api/handoff/rectifications/3/materials/MAT-NEW-003/verify",
            json={"验收单位": "金街新物业", "验收结论": "合格"},
        )
        # 旧单位已无结案权。
        denied = self.client.post("/api/handoff/rectifications/3/close",
                                  json={"结案单位": "金街商业管理公司"})
        self.assertEqual(denied.status_code, 403)
        # 当前结案权只归一个单位。
        ok = self.client.post("/api/handoff/rectifications/3/close",
                              json={"结案单位": "金街新物业"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["entry"]["结案单位"], "金街新物业")

    def test_17_generic_module_and_intake_contracts(self):
        self.assertEqual(self.client.get("/api/handoff").status_code, 200)
        self.assertEqual(self.client.get("/api/rectification").status_code, 200)
        resp = self.client.post("/api/intake/rectification", json={
            "电梯编号": "TJ-20230003",
            "来源编号": "SUP-NEW-009",
            "整改要求": "新增整改事项",
            "归属单位": "恒隆商务中心",
        })
        self.assertEqual(resp.status_code, 201)
        entry = resp.json()["entry"]
        self.assertEqual(entry["原提交单位"], "恒隆商务中心")
        self.assertEqual(entry["当前材料状态"], "待补交")

    def test_18_audit_trail_records_application_and_sign(self):
        hand_id = self.apply("TJ-20240006", "金街新物业", [3], "接件待验").json()["entry"]["id"]
        self.client.post(f"/api/handoff/applications/{hand_id}/sign", json={
            "签收单位": "金街新物业", "签收人": "物业经理",
        })
        audits = self.client.get("/api/audit").json()["items"]
        self.assertTrue(any("换管申请" in row["操作对象"] for row in audits))
        self.assertTrue(any("换管签收" in row["操作对象"] for row in audits))


if __name__ == "__main__":
    unittest.main()
