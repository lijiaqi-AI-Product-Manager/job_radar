# 安装与数据渠道

分项核查日期见下表。代码版本、数据快照与镜像同步分别核实；搜索引擎缓存不作为当前版本依据。

| 渠道 | 当前状态 | 如何使用 |
| :--- | :--- | :--- |
| [PyPI](https://pypi.org/project/jobsearchradar/) | 通过官方索引安装，使用下方版本核查方法 | 按安装说明升级当前正式版 |
| [GitHub 软件发行](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/latest) | 提供 wheel、源码包和可独立导入的技能压缩包 | 需要上传技能时选择 jobradar-skill.zip |
| [GitHub 数据快照](https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/tag/data-latest) | 2026-12-15 实测默认下载约 163 MB，三库约 670 MB | 执行 `jobradar update` |
| Gitee | 暂缓同步 | 使用 GitHub |
| npm | 2026-12-15 核查 jobsearchradar、jobradar、job_radar 三个无作用域包名均未找到 | 使用 Python 安装 |

## 技能和工具目录

2026-12-15 使用 [Skills 命令行](https://skills.sh/docs/cli)从本仓库发现一个名为 jobradar 的技能。可在仓库根目录运行 `npx skills add . --list` 检查。本地发现与目录上架分开核实。

本次公开检索未确认 Skills 目录、ClawHub、Glama 和 MCP Registry 有可归属本项目的条目，Smithery 查询服务未返回有效结果。同名工具可能来自不同作者，请核对仓库链接。优先从 GitHub 发行页下载，按[平台接入指南](PLATFORMS.md)配置。

## Gitee恢复条件

Gitee同步暂缓；工作流仅在仓库变量`GITEE_MIRROR_ENABLED=true`时启用。此状态不影响GitHub数据下载和PyPI软件发布，不作为当前可用渠道推荐。

镜像地址由仓库变量 `GITEE_REPO` 指定，本次确认其值为 `qgauss/job_radar`。
只有确认仓库存在、公开下载可用、发布凭据具有相应权限，并完成三库分片及整文件匿名SHA-256核验后，才能恢复可用声明。404不能单独区分仓库已删除、变为私有或地址变化。

`--mirror gitee` 保留为已有客户端参数；镜像不可用时客户端会尝试GitHub备用渠道。不要把回退下载成功记录成Gitee同步成功。默认命令已经使用GitHub，无需额外配置。

同步任务先匿名检查公开仓库入口。缺少发布配置、仓库未公开或公开入口返回404时，报告“未执行同步”，跳过大文件下载和上传；这不计为镜像恢复或同步成功。网络超时、限流、服务错误及无效响应仍报告失败，不会用正常跳过掩盖。只有后续上传及完整匿名SHA-256验证完成，才算一次镜像发布成功。

## 版本和时间

包版本不代表数据时间。查看 `jobradar --version` 确认代码，查看 `jobradar doctor` 或 `jobradar stats` 确认数据和来源观测时间。定时任务成功不保证每个来源都成功刷新。

正式安装和历史验证见[安装指南](INSTALLATION.md)；发布流程见[发布配置](PUBLISHING.md)。
