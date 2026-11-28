# 发布到 GitHub（Windows PowerShell）

目标仓库：`geass320-sketch/thinking-leap`，公开可见（Public）。本次用户已要求整理并上传发布。当前发布候选为 `v0.4.0-beta.1`，使用已有授权完成；缺少登录或仓库创建能力时，只在最后一步处理访问。

## 先核对

1. 阅读 README，核查所有文件没有客户机密、API Key、私有素材和未经授权的第三方代码。
2. 本版沿用未选许可证状态，公开可见不等于开放使用许可；所有者以后可另行选择授权。
3. Logo 保留为历史参考文件，未设置为发布标识。
4. 运行：`python -m unittest discover -s tests -v`。

## A. 使用 GitHub CLI 一次创建并推送（推荐）

先在 Windows 安装并登录 `gh`：

```powershell
gh auth login
gh auth status
```

在本仓库根目录运行：

```powershell
git init
git add .
git commit -m "feat: integrate bounded research and reversible context in Thinking Leap"
gh repo create geass320-sketch/thinking-leap --public --source . --remote origin --push
```

如果现有 Git 仓库已有提交/remote，请先使用 `git status`、`git remote -v` 确认状态，避免重复初始化或覆盖其他工作。不要向其他已有仓库直接推送这份代码。

## B. 网页创建空仓库后推送

在 https://github.com/new 创建 `thinking-leap`，设为 Public，暂时不要让网页初始化 README。然后在本地仓库运行：

```powershell
git init
git add .
git commit -m "feat: integrate bounded research and reversible context in Thinking Leap"
git branch -M main
git remote add origin https://github.com/geass320-sketch/thinking-leap.git
git push -u origin main
```

最后访问 https://github.com/geass320-sketch/thinking-leap，确认仓库的 Public 状态与文件完整性。

若命令需要身份信息或权限，按 GitHub 的登录提示操作；不要把 GitHub Token 粘贴给聊天助手。

## 发布测试版

先确认 `main` 为已测试版本，保留恢复的 v0.3.0 基线及本次独立变更。已有标签时核对其指向，不能强制覆盖。

```powershell
git tag v0.4.0-beta.1
git push origin v0.4.0-beta.1
gh release create v0.4.0-beta.1 --repo geass320-sketch/thinking-leap --title "思维跃迁 v0.4.0-beta.1" --notes-file docs/release-v0.4.0-beta.1.md --prerelease --verify-tag
```

验证仓库可见性、最新提交、Release 的 prerelease 标记及 CI 状态。没有观察到远程结果时，不报告已发布。CI 若失败，应先修复具体问题后再扩大使用。

## 回退

代码变更以独立提交保留。需要撤回时以 `git revert` 创建逆向提交，重新跑测试后推送；不要使用强制推送覆盖用户历史。调查旧版本时从 `v0.3.0` 新建分支，原分支与成果均保留。
