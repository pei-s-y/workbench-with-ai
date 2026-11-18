# Windows 中期测试版封装

`python packaging/build-preview.py` 读取 `.local/backend-current.txt` 指向的已构建后端及 `frontend/dist`，在全新临时目录组装 Windows x64 安装 EXE。使用系统 .NET Framework 编译器，不需要下载额外打包工具。

交付白名单：后端编译包、前端发布资源、运行环境必要目录、公开说明、Skill、启动器、卸载器。禁止整目录复制项目、`.local`、`data` 或 `任务要求`；禁止嵌入源码、Git、聊天截图、数据库、密钥配置、日志和 source map。运行环境排除开发工具命令、头文件、符号及可能含本机信息的 CDS 缓存。保留第三方许可。

`python packaging/verify-preview.py delivery/<本次目录>` 从实际安装 EXE 提取内容，逐个核对清单与哈希，以独立空白目录启动包含的环境。验证数据库初始为空、未配置 AI、开发环境变量不继承和前端可访问。该测试需要本机回环网络权限；不安装到系统、不读取真实数据。普通安装界面、桌面快捷方式及卸载体验还需人工验收。

安装位置为当前用户的 `Programs/WorkbenchPreview`；数据在当前用户的独立 `WorkbenchPreview` 目录。配置由接收者填写，使用 Windows 当前用户加密保存；更新及默认卸载不删除用户数据。启动器监听动态回环端口，避免误开开发版或其他本机工作台。

安装 EXE 未签名。最终交付目录包含安装 EXE、使用说明、SHA256、文件清单及验收结果。检查结果不等于商业安全审计。EXE 不携带项目源码，但前端资源和 Java 字节码仍可分析，不能承诺不可逆向。
