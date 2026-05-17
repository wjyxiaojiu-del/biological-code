# Biological Code 代码审核报告

> 审核日期: 2026-05-17
> 审核范围: agents, tools, memory, models, evaluation

---

## 一、总体评价

代码结构清晰，模块职责分明，工程化程度高。核心亮点：
- `@bio_tool` 装饰器设计优雅，自动生成 JSON Schema
- 三层记忆系统（Working/Episodic/Semantic）抽象合理
- ReAct Agent 同时支持原生 tool_calls 和文本 ACTION/INPUT fallback
- 工具调用日志完整，支持评测

**综合评分: B+** (结构良好，部分细节可优化)

---

## 二、问题清单（按严重程度）

### P1 - 高优先级

#### 1. react.py: 工具过滤逻辑重复

**问题**: `_build_system_prompt` 和 `run` 中重复了相同的工具过滤代码（filtered + general + dedup）。

**位置**: `react.py:50-63` 和 `react.py:227-237`

**建议**: 提取为 `_get_filtered_schemas(agent_category)` 方法。

```python
def _get_filtered_schemas(self, agent_category: str | None = None) -> list[dict[str, Any]]:
    if not agent_category:
        return self.tools.schemas
    filtered = self.tools.schemas_for_agent(agent_category)
    general = self.tools.schemas_for_agent("general")
    seen = set()
    schemas = []
    for s in filtered + general:
        name = s["function"]["name"]
        if name not in seen:
            seen.add(name)
            schemas.append(s)
    return schemas
```

#### 2. react.py: 类型注解不一致

**问题**: `messages: list[dict[str, str]]` 但实际包含非 str 值（tool_calls list, reasoning_content str）。

**位置**: `react.py:239`

**建议**: 使用 `list[dict[str, Any]]` 或定义 TypedDict。

#### 3. router.py: classify 方法大小写问题

**问题**: `query.lower()` 后又用 `re.IGNORECASE`，逻辑冗余。

**位置**: `router.py:86, 92`

**建议**: 去掉 `query.lower()`，让正则自己处理大小写。

#### 4. memory/manager.py: DeepSeekClient 重复实例化

**问题**: 每个 MemoryManager 实例都创建新的 DeepSeekClient，但配置是全局的。

**位置**: `manager.py:30`

**建议**: 使用单例或工厂模式复用客户端实例。

---

### P2 - 中优先级

#### 5. react.py: observations 列表未充分利用

**问题**: `observations` 只在 max_steps 时输出最后 3 条，中间过程丢失。

**位置**: `react.py:244, 324-326`

**建议**: 将完整 tool 执行轨迹加入返回结果，方便调试和评测。

#### 6. tools/registry.py: 全局注册表线程不安全

**问题**: `_registry` 和 `_call_log` 是模块级全局变量，多线程/多进程并发注册工具时会冲突。

**位置**: `registry.py:192-198`

**建议**: 加 threading.Lock 或使用线程安全的容器。

#### 7. react.py: 没有工具重试机制

**问题**: 工具调用失败（如网络超时）后直接报错，没有重试。

**位置**: `react.py:280-285`

**建议**: 对可恢复错误（超时、限流）增加 1-2 次指数退避重试。

#### 8. evaluation/runner.py: 实际工具调用未记录

**问题**: `run_case` 调用 `router.run()` 后读取 `get_call_log()`，但 log 在每次 run 开始时被 clear，所以实际只记录了最后一次运行的工具调用。

**位置**: `runner.py:36-44`, `react.py:204`

**建议**: 让 runner 在调用前保存 log 状态，或不让 run() 自动 clear。

---

### P3 - 低优先级（建议改进）

#### 9. prompts/cache.py: MD5 哈希用于缓存 key

**问题**: MD5 有哈希碰撞风险，虽然概率极低。

**建议**: 改用 SHA-256 或更短的确定性 hash。

#### 10. models/deepseek.py: reasoning_effort 参数未校验

**问题**: 直接透传用户输入的 reasoning_effort，可能传无效值。

**建议**: 加校验，只允许 `low`, `medium`, `high`, `max`, `xhigh`。

#### 11. agents/__init__.py: 循环导入风险

**问题**: `router.py` import `bioinfo.py`，`bioinfo.py` 继承 `react.py`，`react.py` import `tools.registry`，`tools.__init__.py` import 所有工具模块。

**建议**: 已通过 `import biological_code.tools # noqa: F401` 在 router 中触发注册，但 import 顺序敏感。建议改为显式注册机制。

#### 12. 缺少类型安全: bio_tool 装饰器

**问题**: `@bio_tool` 返回 `Callable[..., Any]`，丢失了原函数的签名信息。

**建议**: 使用 `typing.ParamSpec` 和 `TypeVar` 保留签名。

---

## 三、架构层面建议

### 1. Router 升级到 LLM-based 分类

当前关键词匹配在复杂/模糊 query 上容易出错（如 M1 多步骤任务）。建议增加 LLM-based fallback：

```python
def classify(self, query: str) -> tuple[str, float]:
    # 1. 先跑关键词匹配（快）
    intent, conf = self._keyword_classify(query)
    if conf >= 0.7:
        return intent, conf
    # 2. 关键词不确定时，用 LLM 分类（慢但准）
    return self._llm_classify(query)
```

### 2. Agent 执行可视化

当前工具调用轨迹只在 CLI/Web 展示文本表格。建议增加结构化输出（JSON/事件流），方便前端做动画展示 ReAct 循环。

### 3. 结果缓存层

相同的 query（如"查 TP53"）重复调用会重复调 API。建议加 query-level cache。

---

## 四、测试覆盖

| 模块 | 覆盖率 | 状态 |
|------|--------|------|
| agents | 60%+ | 良好 |
| tools/registry | 70%+ | 良好 |
| evaluation/metrics | 100% | 优秀 |
| memory | <10% | **不足** |
| models/deepseek | <35% | **不足** |
| ui/cli | 0% | **缺失** |

**建议**: 补 memory 和 models 的单元测试（可用 mock）。

---

## 五、安全与健壮性

| 检查项 | 状态 | 说明 |
|--------|------|------|
| API Key 不泄露 | 通过 | .env 在 .gitignore 中 |
| SQL 注入 | 通过 | 使用参数化查询 |
| 输入校验 | 部分 | Pydantic 校验工具参数，但 Router 输入未校验长度 |
| 超时控制 | 缺失 | httpx 有默认超时，但 Agent loop 无总超时 |
| 并发安全 | 缺失 | 全局注册表无锁保护 |

---

## 六、修复优先级排序

1. **提取工具过滤公共方法**（react.py）- 代码质量
2. **修复类型注解**（react.py）- 可维护性
3. **加 Router 输入校验** - 健壮性
4. **补 memory/models 测试** - 工程质量
5. **Agent 循环加总超时** - 健壮性
6. **LLM-based Router fallback** - 产品体验
