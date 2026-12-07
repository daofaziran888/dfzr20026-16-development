# 电梯安全监察调度服务

接收电梯档案、维保计划与故障处置请求，分配可过期的安全监察租约并核对回执。

运行 `make setup` 安装依赖，`make run` 启动服务。OpenAPI 规范位于 `/openapi.json`，交互式接口文档位于 `/docs`。运行 `make test` 检查服务契约。

```sh
curl http://127.0.0.1:8000/api/health
curl -X POST http://127.0.0.1:8000/api/dispatch/jobs -H 'Content-Type: application/json' -d '{"reference":"RADIO-017","message":"发送排期"}'
curl -X POST http://127.0.0.1:8000/api/dispatch/claim -H 'Content-Type: application/json' -d '{"worker":"node-01"}'
curl http://127.0.0.1:8000/api/dispatch/jobs
```

用领取响应中的 `id` 与 `token` 向 `POST /api/dispatch/jobs/{id}/ack` 发送完成回执。租约有效期为 60 秒。重复投递相同编号及内容会返回原记录，编号冲突或租约失效返回 HTTP 409。数据保存在 `backend/runtime/`。`POST /api/intake/{模块}` 按各模块的字段契约登记资料。

## 换管签收工作流

电梯档案可登记使用单位；使用单位发生变更时，通过换管签收按梯确定当前整改归属，并把交接过程沉淀为可复查的签收回执。

1. `POST /api/handoff/applications`：换管申请先绑定选中的电梯（`电梯编号`），`关联整改` 只允许勾选该电梯的未结整改；同址另一台电梯的事项会被拒绝，不能搭车转移。
2. `POST /api/handoff/applications/{id}/sign`：由申请指定的新使用单位签收，生成签收回执并整体生效——电梯档案使用单位更新、交接清单内整改的归属单位转移。重复签收只返回同一份确认，不产生重复未结整改。
   - `补件处理方式=先验后交`：存在未验补件时禁止签收，须由原单位先验收合格再交割。
   - `补件处理方式=接件待验`：新单位接过尚未验收的补件，回执中明确后续合格确认责任归新单位。
3. 补件办理：`POST /api/handoff/rectifications/{id}/materials` 登记补件（签收后的补交归实际接办成员），`.../materials/{资料编号}/verify` 验收并记录合格确认单位，`.../close` 结案。已交割事项旧单位无改动权限（403），但可经 `GET /api/handoff/rectifications/submitted?unit=` 查询自己历史提交的资料；已办材料始终保留原编号与原提交单位。
4. `POST /api/handoff/receipts/{回执编号}/recheck`：值班员在监察接口凭签收回执提交复查，按实际接管范围确认补件验证责任——原单位先验签的直接引用那次已受理补件；签收在先的由新单位据交接清单验证同一份材料。仍有待验补件时复查通过会被拒绝。换管后当前结案权只归一个单位（当前归属单位）。

```sh
curl -X POST http://127.0.0.1:8000/api/handoff/applications -H 'Content-Type: application/json' \
  -d '{"电梯编号":"TJ-20230002","新使用单位":"城投物业公司","关联整改":[1,2],"补件处理方式":"接件待验","申请人":"赵磊"}'
curl -X POST http://127.0.0.1:8000/api/handoff/applications/1/sign -H 'Content-Type: application/json' \
  -d '{"签收单位":"城投物业公司","签收人":"新单位经办人"}'
curl -X POST http://127.0.0.1:8000/api/handoff/receipts/HZ-20261207-0001/recheck \
  -H 'Content-Type: application/json' -d '{"值班员":"值班员陈刚","复查结论":"通过","复查说明":"接管范围一致"}'
```
