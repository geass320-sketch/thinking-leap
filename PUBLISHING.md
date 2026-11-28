# 发布到 GitHub（Windows PowerShell）

目标仓库：`geass320-sketch/thinking-leap`，建议公开可见（Public）。**以下命令仅在你确认要公开源码后执行。**

## 先核对

1. 阅读 README，核查所有文件没有客户机密、API Key、私有素材和未经授权的第三方代码。
2. 先决定是否需要 LICENSE。当前未加入许可证，公开可见不等于开放使用许可。
3. 如准备使用之前提供的 Logo，先确认与其他品牌的区分度及使用权。当前源码包未自动将那张类似现有品牌的图片设为仓库标志。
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
git commit -m "feat: thinking-leap v0.3 goal reframing"
gh repo create geass320-sketch/thinking-leap --public --source . --remote origin --push
```

如果现有 Git 仓库已有提交/remote，请先使用 `git status`、`git remote -v` 确认状态，避免重复初始化或覆盖其他工作。不要向其他已有仓库直接推送这份代码。

## B. 网页创建空仓库后推送

在 https://github.com/new 创建 `thinking-leap`，设为 Public，暂时不要让网页初始化 README。然后在本地仓库运行：

```powershell
git init
git add .
git commit -m "feat: thinking-leap v0.3 goal reframing"
git branch -M main
git remote add origin https://github.com/geass320-sketch/thinking-leap.git
git push -u origin main
```

最后访问 https://github.com/geass320-sketch/thinking-leap，确认仓库的 Public 状态与文件完整性。

若命令需要身份信息或权限，按 GitHub 的登录提示操作；不要把 GitHub Token 粘贴给聊天助手。
