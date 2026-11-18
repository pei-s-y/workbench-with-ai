# 核心增量回归

`verify-day-arrangement.py` 使用 Python 标准库、已构建的本地 Java 运行时及当前后端构建，无需安装测试依赖。

从项目根目录执行：

```powershell
python tests/verify-day-arrangement.py
python tests/verify-center-drag.py
```

默认使用 `.local/backend-current.txt` 指向的构建。如需指定其他已构建 JAR，可设置 `WORKBENCH_TEST_JAR` 为绝对文件路径。运行时创建临时工作目录、独立数据库、本机模拟模型和临时端口，不读取正式任务、不调用外部模型，不等同真实模型联调或浏览器验收。

覆盖：正式任务与无日期池合并候选、来源、固定占用、重复与过期过滤、预算限制、预览无写入、失效候选、整批回滚、确认后移出池与当天排程、能力任务依据校验／保存／归档及重复确认。

任务中心拖动接口另覆盖连续排序持久化、手动分区保留原日期、状态和完成日、象限重要性、失效目标、待分配事项转换与项目隔离。

前端对应检查在 frontend 目录运行：

```powershell
npm run test:arrangement
npm run test:tasks
npm run test:pomodoro
npm run build
```

这些前端检查覆盖确认请求保留来源 ID、移除建议不写入、未保存草稿保护、删除入口及跨午夜工时；构建检查类型与产物。实际页面的布局、拖拽和录屏需要另做浏览器验收。
