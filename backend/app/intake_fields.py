from pydantic import BaseModel, ConfigDict, Field


class Intake(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class ElevatorInput(Intake):
    '登记每台电梯基本档案。'
    field_1: str = Field(
        alias='注册代码',
        min_length=1,
    )
    field_2: str = Field(
        alias='使用单位',
        min_length=1,
    )
    field_3: str = Field(
        alias='安装地址',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='制造单位',
        default=None,
    )
    field_5: str | None = Field(
        alias='额定载重',
        default=None,
    )
    field_6: str | None = Field(
        alias='层站数',
        default=None,
    )
    field_7: str | None = Field(
        alias='年检日期',
        default=None,
    )


class PlanInput(Intake):
    '制定每台电梯定期维保计划。'
    field_1: str = Field(
        alias='电梯编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='维保类型',
        min_length=1,
    )
    field_3: str = Field(
        alias='计划日期',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='维保单位',
        default=None,
    )
    field_5: str | None = Field(
        alias='维保人员',
        default=None,
    )
    field_6: str | None = Field(
        alias='预计工时',
        default=None,
    )
    field_7: str | None = Field(
        alias='状态',
        default=None,
    )


class RepairInput(Intake):
    '接收故障报修派遣维修。'
    field_1: str = Field(
        alias='电梯编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='故障现象',
        min_length=1,
    )
    field_3: str = Field(
        alias='报修人',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='报修时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='紧急程度',
        default=None,
    )
    field_6: str | None = Field(
        alias='维修人员',
        default=None,
    )
    field_7: str | None = Field(
        alias='修复时间',
        default=None,
    )


class PartInput(Intake):
    '登记维保配件现有量与补充需求。'
    field_1: str = Field(
        alias='配件名称',
        min_length=1,
    )
    field_2: str = Field(
        alias='规格型号',
        min_length=1,
    )
    field_3: str = Field(
        alias='适用机型',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='现有数量',
        default=None,
    )
    field_5: str | None = Field(
        alias='最小备件量',
        default=None,
    )
    field_6: str | None = Field(
        alias='供应商',
        default=None,
    )
    field_7: str | None = Field(
        alias='备注',
        default=None,
    )


class AnnualInput(Intake):
    '记录年度检验结果与整改。'
    field_1: str = Field(
        alias='电梯编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='年检日期',
        min_length=1,
    )
    field_3: str = Field(
        alias='检验机构',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='检验结论',
        default=None,
    )
    field_5: str | None = Field(
        alias='不合格项',
        default=None,
    )
    field_6: str | None = Field(
        alias='整改期限',
        default=None,
    )
    field_7: str | None = Field(
        alias='下次年检',
        default=None,
    )


class RescueInput(Intake):
    '记录电梯困人事件及救援。'
    field_1: str = Field(
        alias='电梯编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='困人时间',
        min_length=1,
    )
    field_3: str = Field(
        alias='被困人数',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='到达时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='解救时间',
        default=None,
    )
    field_6: str | None = Field(
        alias='救援单位',
        default=None,
    )
    field_7: str | None = Field(
        alias='总结',
        default=None,
    )


class ContractInput(Intake):
    '管理维保服务合同。'
    field_1: str = Field(
        alias='合同编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='使用单位',
        min_length=1,
    )
    field_3: str = Field(
        alias='维保单位',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='服务范围',
        default=None,
    )
    field_5: str | None = Field(
        alias='合同金额',
        default=None,
    )
    field_6: str | None = Field(
        alias='签订日期',
        default=None,
    )
    field_7: str | None = Field(
        alias='到期日期',
        default=None,
    )


class DispatchInput(Intake):
    '记录每次派发任务状态。'
    field_1: str = Field(
        alias='派发时间',
        min_length=1,
    )
    field_2: str = Field(
        alias='接收端',
        min_length=1,
    )
    field_3: str = Field(
        alias='任务类型',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='任务编号',
        default=None,
    )
    field_5: str | None = Field(
        alias='租约到期',
        default=None,
    )
    field_6: str | None = Field(
        alias='回执状态',
        default=None,
    )
    field_7: str | None = Field(
        alias='操作员',
        default=None,
    )


class EndpointInput(Intake):
    '注册各维保端回调地址。'
    field_1: str = Field(
        alias='端名称',
        min_length=1,
    )
    field_2: str = Field(
        alias='端类型',
        min_length=1,
    )
    field_3: str = Field(
        alias='回调地址',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='协议版本',
        default=None,
    )
    field_5: str | None = Field(
        alias='负责人',
        default=None,
    )
    field_6: str | None = Field(
        alias='注册日期',
        default=None,
    )
    field_7: str | None = Field(
        alias='在线状态',
        default=None,
    )


class RouteInput(Intake):
    '定义消息路由规则。'
    field_1: str = Field(
        alias='规则名称',
        min_length=1,
    )
    field_2: str = Field(
        alias='消息类型',
        min_length=1,
    )
    field_3: str = Field(
        alias='目标端',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='优先级',
        default=None,
    )
    field_5: str | None = Field(
        alias='是否启用',
        default=None,
    )
    field_6: str | None = Field(
        alias='创建人',
        default=None,
    )
    field_7: str | None = Field(
        alias='备注',
        default=None,
    )


class LeaseInput(Intake):
    '管理任务租约生命周期。'
    field_1: str = Field(
        alias='任务编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='租约时长',
        min_length=1,
    )
    field_3: str = Field(
        alias='领取时间',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='到期时间',
        default=None,
    )
    field_5: str | None = Field(
        alias='领取端',
        default=None,
    )
    field_6: str | None = Field(
        alias='是否续约',
        default=None,
    )
    field_7: str | None = Field(
        alias='状态',
        default=None,
    )


class RetryInput(Intake):
    '配置各类型任务失败重试。'
    field_1: str = Field(
        alias='策略名称',
        min_length=1,
    )
    field_2: str = Field(
        alias='最大重试',
        min_length=1,
    )
    field_3: str = Field(
        alias='退避间隔',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='超时秒数',
        default=None,
    )
    field_5: str | None = Field(
        alias='适用任务',
        default=None,
    )
    field_6: str | None = Field(
        alias='创建人',
        default=None,
    )
    field_7: str | None = Field(
        alias='状态',
        default=None,
    )


class CallbackInput(Intake):
    '接收确认各维保端回执。'
    field_1: str = Field(
        alias='任务编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='回执端',
        min_length=1,
    )
    field_3: str = Field(
        alias='回执时间',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='回执结果',
        default=None,
    )
    field_5: str | None = Field(
        alias='详情摘要',
        default=None,
    )
    field_6: str | None = Field(
        alias='接收时间',
        default=None,
    )
    field_7: str | None = Field(
        alias='确认状态',
        default=None,
    )


class QuotaInput(Intake):
    '管理维保端调用配额。'
    field_1: str = Field(
        alias='端名称',
        min_length=1,
    )
    field_2: str = Field(
        alias='每日限额',
        min_length=1,
    )
    field_3: str = Field(
        alias='并发上限',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='已用量',
        default=None,
    )
    field_5: str | None = Field(
        alias='重置周期',
        default=None,
    )
    field_6: str | None = Field(
        alias='创建人',
        default=None,
    )
    field_7: str | None = Field(
        alias='备注',
        default=None,
    )


class SuperviseInput(Intake):
    '派发安全监察任务。'
    field_1: str = Field(
        alias='任务编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='监察对象',
        min_length=1,
    )
    field_3: str = Field(
        alias='监察内容',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='监察人员',
        default=None,
    )
    field_5: str | None = Field(
        alias='监察日期',
        default=None,
    )
    field_6: str | None = Field(
        alias='监察结论',
        default=None,
    )
    field_7: str | None = Field(
        alias='整改要求',
        default=None,
    )


class SatisfyInput(Intake):
    '收集用户维保服务评价。'
    field_1: str = Field(
        alias='任务编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='评价人',
        min_length=1,
    )
    field_3: str = Field(
        alias='评分',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='评价内容',
        default=None,
    )
    field_5: str | None = Field(
        alias='评价时间',
        default=None,
    )
    field_6: str | None = Field(
        alias='回复内容',
        default=None,
    )
    field_7: str | None = Field(
        alias='回复时间',
        default=None,
    )


class BlacklistInput(Intake):
    '管理不合格维保单位。'
    field_1: str = Field(
        alias='单位名称',
        min_length=1,
    )
    field_2: str = Field(
        alias='列入原因',
        min_length=1,
    )
    field_3: str = Field(
        alias='列入日期',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='处理人',
        default=None,
    )
    field_5: str | None = Field(
        alias='解除条件',
        default=None,
    )
    field_6: str | None = Field(
        alias='解除日期',
        default=None,
    )
    field_7: str | None = Field(
        alias='状态',
        default=None,
    )


class StatsInput(Intake):
    '电梯安全运行统计。'
    field_1: str = Field(
        alias='统计日期',
        min_length=1,
    )
    field_2: str = Field(
        alias='指标名称',
        min_length=1,
    )
    field_3: str = Field(
        alias='指标值',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='环比变化',
        default=None,
    )
    field_5: str | None = Field(
        alias='统计口径',
        default=None,
    )
    field_6: str | None = Field(
        alias='数据来源',
        default=None,
    )
    field_7: str | None = Field(
        alias='备注',
        default=None,
    )


class AuditInput(Intake):
    '记录所有关键操作审计。'
    field_1: str = Field(
        alias='操作时间',
        min_length=1,
    )
    field_2: str = Field(
        alias='操作端',
        min_length=1,
    )
    field_3: str = Field(
        alias='操作类型',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='操作对象',
        default=None,
    )
    field_5: str | None = Field(
        alias='详情',
        default=None,
    )
    field_6: str | None = Field(
        alias='操作人',
        default=None,
    )
    field_7: str | None = Field(
        alias='结果',
        default=None,
    )


class RuntimeInput(Intake):
    '监测电梯日常运行数据。'
    field_1: str = Field(
        alias='电梯编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='运行次数',
        min_length=1,
    )
    field_3: str = Field(
        alias='故障次数',
        min_length=1,
    )
    field_4: str | None = Field(
        alias='停梯时长',
        default=None,
    )
    field_5: str | None = Field(
        alias='监测日期',
        default=None,
    )
    field_6: str | None = Field(
        alias='数据来源',
        default=None,
    )
    field_7: str | None = Field(
        alias='备注',
        default=None,
    )


class RectificationInput(Intake):
    '登记按梯归属的整改与补件事项。'
    field_1: str = Field(
        alias='电梯编号',
        min_length=1,
    )
    field_2: str = Field(
        alias='来源编号',
        min_length=1,
    )
    field_3: str = Field(
        alias='整改要求',
        min_length=1,
    )
    field_4: str = Field(
        alias='归属单位',
        min_length=1,
    )
    field_5: str | None = Field(
        alias='来源类型',
        default=None,
    )
    field_6: str | None = Field(
        alias='整改期限',
        default=None,
    )
    field_7: str | None = Field(
        alias='整改编号',
        default=None,
    )


PAYLOADS = {
    'elevator': ElevatorInput,
    'plan': PlanInput,
    'repair': RepairInput,
    'part': PartInput,
    'annual': AnnualInput,
    'rescue': RescueInput,
    'contract': ContractInput,
    'dispatch': DispatchInput,
    'endpoint': EndpointInput,
    'route': RouteInput,
    'lease': LeaseInput,
    'retry': RetryInput,
    'callback': CallbackInput,
    'quota': QuotaInput,
    'supervise': SuperviseInput,
    'satisfy': SatisfyInput,
    'blacklist': BlacklistInput,
    'stats': StatsInput,
    'audit': AuditInput,
    'runtime': RuntimeInput,
    'rectification': RectificationInput,
}
