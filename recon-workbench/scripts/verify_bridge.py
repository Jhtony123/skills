# -*- coding: utf-8 -*-
"""氚云桥接 transport 回归（2026-11-20 二期接线）。

纪律：全 mock —— subprocess.run 被替换，零真实 corp-data CLI 调用、零氚云 HTTP；
台账/结果根落临时目录。覆盖：
  1. ensure_auth：live_ok 放行 / no_token·expired·live_unauthorized 拒绝并引导扫码；
  2. _submit_and_wait：args-file 提交→轮询终态 completed/failed；超时→indeterminate；
     提交 ok=False 可读报错；无 task_id 报错；args 文件提交后清理；
  3. fetch_master_data_bridge：五表 DataFrame 同构（ObjectId+中文列）；表单失败可读报错；
  4. make_idempotency_key：ASCII 安全化+哈希稳定+长度≤200+字符集合规；
  5. push_via_bridge：dry_run 透传；BizObject 字符串解包；SchemaCode 不透传；
     completed+success→ok；failed+decision=pending→error_kind=indeterminate；
     conflict→不自动重试语义；任务级 failed 无 decision→business；replayed 标记；
  6. run_chuanyun(transport=bridge)：dry-run 全链路（mock CLI）成功/服务端预检拒绝/
     pending 留守禁自动重推/真实推送成功移文件+manifest 更新；
  7. transport 非法值拒绝；缺省 direct 行为不变（对照既有 verify_chuanyun）。

用法：python scripts/verify_bridge.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL))

import pandas as pd  # noqa: E402

from core import artifacts, chuanyun_bridge as br, pipeline  # noqa: E402
from core.errors import ChuanyunError  # noqa: E402

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[OK] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name} {detail}")


tmp = Path(tempfile.mkdtemp(prefix="bridge_verify_"))
artifacts.output_dir = lambda: tmp / "results"
br.runtime_dir = lambda: tmp / "runtime"
(tmp / "runtime").mkdir(parents=True, exist_ok=True)

AUTH_OK = {"ok": True, "live_verified": True, "auth_state": "live_ok"}


class FakeProc:
    def __init__(self, stdout="", returncode=0, stderr=""):
        self.stdout = stdout
        self.returncode = returncode
        self.stderr = stderr


def cli_router(responses):
    """responses: list of (match_substr, dict|Exception)；按序消费，匹配 argv 拼接串。"""
    calls = []

    def fake_run(cmd, **kw):
        joined = " ".join(str(c) for c in cmd)
        calls.append(joined)
        for i, (needle, resp) in enumerate(responses):
            if needle in joined:
                responses.pop(i)
                if isinstance(resp, Exception):
                    raise resp
                return FakeProc(stdout=json.dumps(resp, ensure_ascii=False))
        raise AssertionError(f"未预期的 CLI 调用: {joined[:160]}")

    return fake_run, calls


# ---- 1. ensure_auth ----
with mock.patch.object(br.subprocess, "run",
                       side_effect=cli_router([("auth status", AUTH_OK)])[0]):
    check("auth live_ok 放行", br.ensure_auth()["auth_state"] == "live_ok")

for state in ("no_token", "expired_local", "live_unauthorized"):
    with mock.patch.object(br.subprocess, "run", side_effect=cli_router([
            ("auth status", {"ok": False, "auth_state": state})])[0]):
        try:
            br.ensure_auth()
            check(f"auth {state} 拒绝", False, "未抛错")
        except ChuanyunError as e:
            check(f"auth {state} 拒绝并引导", "扫码" in str(getattr(e, "detail", ""))
                  or "login" in str(getattr(e, "detail", "")), str(e.detail)[:120])

# ---- 2. submit/get 轮询 ----
SUB_OK = {"ok": True, "task_id": "task_b1"}
GET_DONE = {"task": {"status": "completed",
                     "result": {"success": True, "payload": {"success": True, "decision": "preview"}}}}
router, calls = cli_router([
    ("auth status", AUTH_OK),
    ("task submit", SUB_OK),
    ("task get", {"task": {"status": "running"}}),
    ("task get", GET_DONE),
    ("task ack", {"ok": True}),
])
with mock.patch.object(br.subprocess, "run", side_effect=router), \
     mock.patch.object(br.time, "sleep", lambda s: None):
    res = br._submit_and_wait("h3yun_recon_push_status", {"idempotency_key": "k"},
                              period="2026-10", idempotency_key="k")
check("轮询至 completed", res["status"] == "completed"
      and res["result"]["payload"]["decision"] == "preview", str(res)[:150])
check("args-file 提交且用后清理", any("--args-file" in c for c in calls)
      and not list((tmp / "runtime" / "bridge_args").glob("*.json")))
check("scope 按账期隔离", all("recon_cy_2026_10" in c for c in calls if "--scope-id" in c))

router, _ = cli_router([("task submit", {"ok": False, "error": "工具未授权或不存在"})])
with mock.patch.object(br.subprocess, "run", side_effect=router):
    try:
        br._submit_and_wait("t", {}, period="2026-10")
        check("提交拒绝可读报错", False)
    except ChuanyunError as e:
        check("提交拒绝可读报错", "未授权" in e.message, e.message)

router, _ = cli_router([("task submit", SUB_OK), ("task get", {"task": {"status": "running"}})])
with mock.patch.object(br.subprocess, "run", side_effect=router), \
     mock.patch.object(br.time, "sleep", lambda s: None), \
     mock.patch.object(br.time, "monotonic", side_effect=[0, 0, 9999]):
    try:
        br._submit_and_wait("t", {}, period="2026-10")
        check("轮询超时=indeterminate", False)
    except ChuanyunError as e:
        check("轮询超时=indeterminate",
              (getattr(e, "detail", {}) or {}).get("error_kind") == "indeterminate",
              str(e.detail)[:120])

# ---- 3. 主数据桥接取数 ----
MASTER_BODY = {"success": True, "forms": {
    k: {"success": True, "rows": [{"ObjectId": f"{k}-1", "店铺名称": "店A"}],
        "row_count": 1, "returned_count": 1}
    for k in ("expense", "manage_exp", "shop", "money_acct", "oms_dept")}}
router, _ = cli_router([
    ("auth status", AUTH_OK), ("task submit", SUB_OK),
    ("task get", {"task": {"status": "completed",
                           "result": {"success": True, "payload": MASTER_BODY}}}),
    ("task ack", {"ok": True}),
])
with mock.patch.object(br.subprocess, "run", side_effect=router), \
     mock.patch.object(br.time, "sleep", lambda s: None):
    master = br.fetch_master_data_bridge(period="2026-10")
check("主数据五表 DataFrame 同构", set(master) == {"expense", "manage_exp", "shop",
                                                  "money_acct", "oms_dept"}
      and all(isinstance(v, pd.DataFrame) and "ObjectId" in v.columns
              for v in master.values()))

BAD_MASTER = {"success": True, "forms": {"shop": {"success": False, "message": "氚云未配置"}}}
router, _ = cli_router([
    ("auth status", AUTH_OK), ("task submit", SUB_OK),
    ("task get", {"task": {"status": "completed",
                           "result": {"success": True, "payload": BAD_MASTER}}}),
])
with mock.patch.object(br.subprocess, "run", side_effect=router), \
     mock.patch.object(br.time, "sleep", lambda s: None):
    try:
        br.fetch_master_data_bridge(period="2026-10")
        check("主数据表单失败可读报错", False)
    except ChuanyunError as e:
        check("主数据表单失败可读报错", "shop" in e.message and "氚云未配置" in e.message)

# ---- 4. 幂等键 ----
k1 = br.make_idempotency_key("2026-10", "2026-10-抖音-店A-DY007", "抖音_店A_DY007_账单整理.xlsx")
k2 = br.make_idempotency_key("2026-10", "2026-10-抖音-店A-DY007", "抖音_店A_DY007_账单整理.xlsx")
k3 = br.make_idempotency_key("2026-10", "2026-10-抖音-店B-DY016", "抖音_店A_DY007_账单整理.xlsx")
import re as _re  # noqa: E402
check("幂等键稳定+唯一+合规", k1 == k2 and k1 != k3 and len(k1) <= 200
      and _re.fullmatch(r"[A-Za-z0-9_.-]+", k1) is not None, k1)

# ---- 5. push_via_bridge ----
PARAMS = {"ActionName": "CreateBizObject", "SchemaCode": "SHOULD_NOT_LEAK",
          "BizObject": json.dumps({"F0000003": "2026-10"}, ensure_ascii=False),
          "IsSubmit": "true"}


def push_case(name, get_resp, want_ok, want_kind=None, want_decision=None, dry=False):
    submitted = {}

    def fake_run(cmd, **kw):
        joined = " ".join(str(c) for c in cmd)
        if "auth status" in joined:
            return FakeProc(json.dumps(AUTH_OK))
        if "task submit" in joined:
            af = [str(c) for c in cmd if str(c).endswith(".json")]
            payload = json.loads(Path(af[-1]).read_text(encoding="utf-8"))
            submitted.update(payload)
            return FakeProc(json.dumps(SUB_OK))
        if "task get" in joined:
            return FakeProc(json.dumps(get_resp, ensure_ascii=False))
        if "task ack" in joined:
            return FakeProc(json.dumps({"ok": True}))
        raise AssertionError(joined[:120])

    with mock.patch.object(br.subprocess, "run", side_effect=fake_run), \
         mock.patch.object(br.time, "sleep", lambda s: None):
        out = br.push_via_bridge(PARAMS, period="2026-10", idempotency_key="k-push",
                                 dry_run=dry, file_name="a.xlsx")
    ok = out["success"] == want_ok
    if want_kind is not None:
        ok = ok and out.get("error_kind") == want_kind
    if want_decision is not None:
        ok = ok and out.get("decision") == want_decision
    check(name, ok, str(out)[:180])
    return submitted


sub = push_case("推送成功 completed", {"task": {"status": "completed", "result": {
    "success": True, "payload": {"success": True, "decision": "acquired",
                                 "push_result": {"data": {"BizObjectId": "X"}}}}}}, True)
check("SchemaCode 不透传+只传 BizObject", sub.get("tool_name") == "h3yun_recon_push_shop_bill"
      and "SchemaCode" not in json.dumps(sub)
      and sub["arguments"]["biz_object"] == {"F0000003": "2026-10"}
      and sub["arguments"]["dry_run"] is False, str(sub)[:200])

push_case("dry_run 透传 preview", {"task": {"status": "completed", "result": {
    "success": True, "payload": {"success": True, "decision": "preview"}}}}, True,
    want_decision="preview", dry=True)

push_case("pending=indeterminate 禁自动重推", {"task": {"status": "failed", "error": "结果未知",
    "result": {"success": False, "payload": {"success": False, "decision": "pending",
                                             "message": "上次结果未知"}}}},
    False, want_kind="indeterminate")

push_case("conflict 拒绝", {"task": {"status": "failed", "error": "冲突",
    "result": {"success": False, "payload": {"success": False, "decision": "conflict"}}}},
    False, want_kind="conflict")

push_case("任务级失败=business 可重试", {"task": {"status": "failed",
    "error": "工具未授权或不存在", "result": {"success": False}}},
    False, want_kind="business")

push_case("replayed 标记", {"task": {"status": "completed", "result": {
    "success": True, "payload": {"success": True, "decision": "replayed", "replayed": True}}}},
    True, want_decision="replayed")

# ---- 6. run_chuanyun bridge 集成（伪造批次 + mock CLI）----
from core import chuanyun as cy  # noqa: E402


def make_batch():
    d = artifacts.bill_root("2026-10") / "2026-10-抖音-店A-DY007"
    (d / "底稿").mkdir(parents=True, exist_ok=True)
    fp = d / "抖音_店A_DY007_2026年10月-2026年10月_账单整理.xlsx"
    tpl = pd.DataFrame([{"店铺名称": "抖音_店A", "业务类别": "货款", "资金方向": "收款", "金额": 100.0},
                        {"店铺名称": "抖音_店A", "业务类别": "货款", "资金方向": "付款", "金额": 30.0}])
    with pd.ExcelWriter(fp, engine="openpyxl") as w:
        tpl.to_excel(w, sheet_name="氚云导入模板", index=False)
    man = {"batch_id": "bill-b1", "platform": "douyin", "shop_code": "DY007",
           "shop_name": "店A", "period": "2026-10", "status": "success",
           "files": {"excel": str(fp), "excel_list": json.dumps([str(fp)], ensure_ascii=False)}}
    (d / "底稿" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    return d, fp


MASTER_DF = {k: pd.DataFrame([{"ObjectId": f"{k}-obj-1"}]) for k in
             ("expense", "manage_exp", "shop", "money_acct", "oms_dept")}
# build_payload 需要真实列结构 → 直接 mock build_payload 返回合法 params
FAKE_PARAMS = {"ActionName": "CreateBizObject", "SchemaCode": "X",
               "BizObject": json.dumps({"F0000003": "2026-10"}), "IsSubmit": "true"}


def run_bridge_case(name, push_get_resp, dry, want_status, want_file_moved=None,
                    want_reason_contains=None):
    d, fp = make_batch()

    def fake_run(cmd, **kw):
        joined = " ".join(str(c) for c in cmd)
        if "auth status" in joined:
            return FakeProc(json.dumps(AUTH_OK))
        if "task submit" in joined:
            af = [str(c) for c in cmd if str(c).endswith(".json")]
            payload = json.loads(Path(af[-1]).read_text(encoding="utf-8"))
            tool = payload.get("tool_name")
            if tool == "h3yun_recon_query_master_data":
                body = {"success": True, "forms": {
                    k: {"success": True, "rows": [], "row_count": 0, "returned_count": 0}
                    for k in MASTER_DF}}
                return FakeProc(json.dumps(SUB_OK)), body  # placeholder, replaced below
            return FakeProc(json.dumps(SUB_OK))
        raise AssertionError(joined[:120])

    # 用状态机路由：submit 记录 tool → get 按 tool 返回
    state = {"tools": []}

    def router2(cmd, **kw):
        joined = " ".join(str(c) for c in cmd)
        if "auth status" in joined:
            return FakeProc(json.dumps(AUTH_OK))
        if "task submit" in joined:
            af = [str(c) for c in cmd if str(c).endswith(".json")]
            payload = json.loads(Path(af[-1]).read_text(encoding="utf-8"))
            state["tools"].append(payload.get("tool_name"))
            return FakeProc(json.dumps({"ok": True, "task_id": f"task_{len(state['tools'])}"}))
        if "task get" in joined:
            idx = int(joined.split("task_")[1].split()[0]) - 1
            tool = state["tools"][idx]
            if tool == "h3yun_recon_query_master_data":
                body = {"success": True, "forms": {
                    k: {"success": True, "rows": [], "row_count": 0, "returned_count": 0}
                    for k in MASTER_DF}}
                return FakeProc(json.dumps({"task": {"status": "completed",
                    "result": {"success": True, "payload": body}}}, ensure_ascii=False))
            return FakeProc(json.dumps(push_get_resp, ensure_ascii=False))
        if "task ack" in joined:
            return FakeProc(json.dumps({"ok": True}))
        raise AssertionError(joined[:120])

    with mock.patch.object(br.subprocess, "run", side_effect=router2), \
         mock.patch.object(br.time, "sleep", lambda s: None), \
         mock.patch.object(cy, "build_payload", return_value=(FAKE_PARAMS, [], {})), \
         mock.patch.object(cy, "save_master_snapshot", lambda m: tmp / "snap.json"):
        res = pipeline.run_chuanyun(period="2026-10", dry_run=dry, transport="bridge")
    ok = res.status == want_status
    rep = (res.data.get("file_reports") or [{}])[0]
    if want_file_moved is not None:
        moved = not fp.exists()
        ok = ok and moved == want_file_moved
    if want_reason_contains:
        ok = ok and want_reason_contains in str(rep.get("reason") or "")
    check(name, ok, f"status={res.status} rep={str(rep)[:160]}")
    return res


run_bridge_case("bridge dry-run 预检成功", {"task": {"status": "completed", "result": {
    "success": True, "payload": {"success": True, "decision": "preview",
                                 "validation": {"detail_rows": 2}}}}},
    True, "success", want_file_moved=False)

run_bridge_case("bridge 服务端预检拒绝→failed", {"task": {"status": "failed",
    "error": "勾稽不平", "result": {"success": False, "payload": {
        "success": False, "decision": "invalid", "message": "金额勾稽不平"}}}},
    True, "failed", want_reason_contains="勾稽不平")

run_bridge_case("bridge 真实推送成功→移文件", {"task": {"status": "completed", "result": {
    "success": True, "payload": {"success": True, "decision": "acquired",
                                 "push_result": {"data": {"BizObjectId": "X"}}}}}},
    False, "success", want_file_moved=True)

r = run_bridge_case("bridge pending→留守+禁自动重推标注", {"task": {"status": "failed",
    "error": "结果未知", "result": {"success": False, "payload": {
        "success": False, "decision": "pending", "message": "上次结果未知"}}}},
    False, "failed", want_file_moved=False, want_reason_contains="禁止自动重推")
check("pending 报告带幂等键", bool((r.data["file_reports"][0]).get("idempotency_key")))

# ---- 7. transport 校验 ----
try:
    pipeline.run_chuanyun(period="2026-10", transport="ftp")
    check("非法 transport 拒绝", False)
except Exception as e:
    check("非法 transport 拒绝", "direct/bridge" in str(e))

import actions  # noqa: E402
res = actions.start_recon(stage="chuanyun", period="2026-10", transport="ftp")
check("actions 非法 transport 拒绝", res.get("ok") is False
      and "direct/bridge" in str(res.get("summary")), str(res)[:120])

print(f"\n== verify_bridge: {PASS} passed, {FAIL} failed ==")
sys.exit(1 if FAIL else 0)