# 交底书章节结构 (Patent Disclosure Template)

This file defines the **required structure** every disclosure document must follow.
The evaluation harness in `prepare.py` checks that every required section heading is present.

> Headings below are exact: same level (`#` / `##` / `###`), same numbering, same Chinese text.
> Body content is up to the agent — only headings are checked for structure validation.
> Other quality dimensions (technical depth, claim quality, mermaid validity) are checked separately.

---

# 基本信息

发明创造的名称：<填写名称>

发明创造的概要：
<一段 150-300 字的摘要>

检索关键词：
技术类关键词：<逗号分隔>
应用类关键词：<逗号分隔>
算法类关键词：<逗号分隔>
产品类关键词：<逗号分隔>

## 1. 技术领域

<一段话说明所属技术领域，定位本发明与上下游技术的关系>

## 2. 背景技术

### 2.1 技术问题的描述

<列出 2-4 个具体痛点>

### 2.2 现有的解决方案

<列出 2-4 种现有方案>

### 2.3 该现有解决方案的缺点

<针对 2.2 的方案逐一指出缺点>

### 2.4 已知的现有方案对比文件列表

<列出对比文献，无则写 N/A>

## 3. 发明内容描述

### 3.1 发明要解决的技术问题

<总结 2-4 个本发明解决的核心问题>

### 3.2 技术方案

<可选：一段总览 + 一个 mermaid 流程图>

#### 3.2.1 <模块名>

- <一级 bullet>
  - <二级 bullet：自然语言展开技术细节，多举例，以"等"结尾>
- <一级 bullet>
  - <二级 bullet>

#### 3.2.2 <模块名>

<同上结构>

<至少 3 个 §3.2.x 子模块；每个子模块都需要两级 bullet point>

### 3.3 具体实施例

#### 实施例1：<场景名>

<ASCII 或 mermaid 图例展示核心数据结构、流程或状态变化>

<编号步骤>

#### 实施例2：<场景名>

<ASCII 或 mermaid 图例展示核心数据结构、流程或状态变化>

<编号步骤>

### 3.4 替代实施例及有益效果

#### 替代实施例1：<方案名>

- 技术方案：
- 有益效果：

### 3.5 有益效果

<列出 3-5 条本发明的有益效果>

## 4. 要求保护的方案要点

### 4.1 独立权利要求

<至少 1 条方法权利要求 + 1 条系统/装置权利要求>

### 4.2 从属权利要求

<至少 3 条从属权利要求；保持抽象，不嵌入具体数值/品牌名/单一实现>

### 4.3 核心技术特征

<列出 3-5 条核心技术特征>

## 5. 本技术方案的实现平台

### 5.1 硬件平台要求

<服务器端 / 部署端>

### 5.2 软件平台架构

<框架、依赖、接口>
