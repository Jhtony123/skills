---
title: ComfyUI-Mie-Tela 安装：rename WinError 5 的直接解压绕过法
tags: [comfyui, mie-tela, install, windows, winerror5]
updated: 2026-12-15T05:04:35Z
---

# ComfyUI-Mie-Tela 部署（本机实测 2026-12-15）

## 事实
- 插件无 requirements.txt / pip 依赖；克隆到 custom_nodes 后只需用内嵌 Python 跑 `install.py`，下载 Tela 官方运行时（独立 exe/dll，含 CUDA 库）到插件内 `.runtime/`。
- 默认 v0.5.20 cu128（约 572MB zip）；驱动支持 CUDA 13 也可选 cu134（`--update` 或 Check Runtime 节点切换）。
- GitHub 直连慢/不稳：走本机代理 `http://127.0.0.1:7897`（curl -x 或设 HTTPS_PROXY）。

## 坑：install.py 的 publish_runtime rename 失败
症状：下载+SHA256+解压都成功，最后 `.runtime\install-xxx\runtime` → `.runtime\tela-v0.5.20` 报 `[WinError 5] 拒绝访问`，内置 0.1~3.2s 重试仍失败（杀软实时扫描新解压 exe/dll 异步占句柄）。重试 install.py 无效。

## 绕过法（已验证成功）
1. 用 curl 走代理把官方 zip 下到插件根目录（与 install.py 同级），Get-FileHash 对照 runtime_release.json 的 sha256。
2. 写脚本 importlib 加载插件 install.py 复用其函数：`extract_archive(archive, 最终目录)` 直接解压到 `.runtime/tela-v0.5.20`（跳过 rename），`is_complete` 校验必需文件，写 `mie-tela-release.json`（json.dumps(release)）+ `activate_runtime(rt, runtime_key(release))`，再跑官方 `verify_runtime(dest, release)`（ABI 探针 + --version + CLI 特性检查）。
3. 复跑 `install.py` 应输出 "Keeping installed Tela v0.5.20"。
4. 验证：`.runtime\tela-v0.5.20\bin\tela.exe doctor` → gpu supported / CUDA build / ffmpeg ok。doctor 退出码非零可能仅因 models not found（权重在 ComfyUI models 目录，节点经 COMFYUI_MODELS 传入，属正常）。
5. 重启 ComfyUI，加 **Tela Check Runtime 🐑** 点 Check Runtime 确认 Runtime ready。

## 本机权重（已就位，无需下载）
models/diffusion_models/minimax_h3/（fl2va_ref2va int8 19.5GB、ref2va int8_convrot 31.7GB）、text_encoders/minimax_h3/qwen3vl_32b nvfp4、vae/MinimaxH3/（video int8_convrot + audio fp32）、loras/Minimax_h3/pika_h3_flex_ref2va 等。入门工作流：example_workflows/Tela FL2VA Sampler V2.json（pika_6 六步，960×544×124帧带音频）。

## 纪律
- 写 ComfyUI 安装目录前先 grant_path（插件目录）。
- 多步检查合并单脚本执行（用户全局规则）。
- 离线包安装成功后会被安装器删除；直接解压法保留 zip 可留作备份或手动删。
