# Release v1.8.0

> 发布日期：2026-04-05

## 概述

v1.8.0 是一个 **MINOR 版本更新**，主要新增了 MCP Streamable HTTP 支持、任务域 HTTP 工具扩展以及自服务 Token 管理能力。

## 新增功能

### MCP Streamable HTTP 支持

- 新增 Streamable HTTP 客户端握手支持，使 MCP 工具调用可通过标准 HTTP 协议进行
- 工具调用响应格式调整为标准 MCP `content` 数组格式，提升兼容性

### 任务域 HTTP 工具扩展

- 扩展任务管理相关的 HTTP 工具集，支持更多任务操作场景
- 新增任务域 HTTP endpoint，提供 RESTful 风格的任务管理接口

### 自服务 Token 管理

- 新增用户自服务 Token 管理能力，用户可自行创建、查看、撤销访问令牌
- 新增 HTTP endpoint 与 Token 管理接口，支持 MCP 客户端认证

## 改进

- 优化 MCP server 适配与发布打包设计
- 工具调用返回值统一使用标准 MCP 响应格式

## 变更文件

- `app/mcp/server.py` - MCP 响应格式标准化
- `app/core/version.py` - 版本号更新至 1.8.0

## 兼容性

- 向后兼容 v1.7.x 系列
- 无破坏性变更

## 部署说明

推送 `v1.8.0` tag 后，Gitea Actions 将自动触发部署流程。
部署前请确认 tag 版本号与 `app/core/version.py` 中版本号一致。
