# 🗺️ 中国地图（冬瓜版）· Home Assistant

> 把 Home Assistant 的地图换成国内底图：高德 / 腾讯，矢量或卫星，**首次登录页也一样**。

## ✨ 特性

- 🇨🇳 **国内直连**：底图由浏览器直接向高德 / 腾讯取，不经过 HA 服务器出口
- 🗺️ **四种底图**：高德矢量 / 高德卫星 / 腾讯矢量 / 腾讯卫星，随时切换
- 🌙 **暗色主题**：腾讯自带夜间底图，暗色模式下自动切换
- 🚪 **首次登录页也生效**：装好系统第一次选「家的位置」，地图不再是空白
- 🪶 **不依赖额外组件**：不用装卡片、不用改 Home Assistant 源码

## 🧭 为什么需要

Home Assistant 2026.9 起，官方地图改用 OpenStreetMap 的矢量瓦片，而且**请求由 HA 服务器发出**。国内服务器的网络访问不到瓦片服务，结果是：

- 侧栏「地图」面板一片空白
- 仪表盘上的 `type: map` 地图卡片一片空白
- 首次登录选「家的位置」时，地图停在中国以外的位置，什么都没有

|  | 官方地图 | 装上之后 |
|---|---|---|
| 底图来源 | OpenStreetMap | 高德 / 腾讯 |
| 谁来取瓦片 | HA 服务器 | 你的浏览器 |
| 国内可用 | 否 | **是** |
| 覆盖范围 | 侧栏地图 | 侧栏地图 + 地图卡片 + **首次登录页** |

## 🚀 安装

> 适用：Home Assistant **2026.9 及以上**。

### 装法一：自建升级通道（推荐）

**第一步：放文件**（只需要做一次）

下载 `map_cn_wg-0.7.0.zip`，解压后把里面的 `custom_components/map_cn_wg` 整个文件夹
放进 Home Assistant 的 `custom_components/` 目录，然后重启 Home Assistant。

- 下载：`http://ota.wghaos.com/wgi/map_cn_wg/map_cn_wg-0.7.0.zip`
- 备用：[GitCode](https://gitcode.com/wgihaos/map_cn_wg) / [GitHub](https://github.com/waxgourd-ha/map_cn_wg)

**第二步：添加集成**

**设置 → 设备与服务 → 添加集成**，搜索 **中国地图** 添加。也可以在 `configuration.yaml`
里写一行，重启后自动变成集成条目：

```yaml
map_cn_wg:
```

**以后怎么升级**

不用再手动放文件。**设置 → 系统 → 更新** 里会多出「中国地图（冬瓜版）」，
集成自己检查新版本、自己提示；点一下就会自动下载、校验、替换并重启。

### 装法二：Marketplace（备用）

**设置 → Marketplace** → 先点 **连接 GitHub**（添加第三方仓库的官方要求，只读公开信息，
可随时在 GitHub 撤销）→ 右上角 **从链接添加**，填入
`https://github.com/waxgourd-ha/map_cn_wg` → 搜索 **中国地图** → **下载** → 重启。

> Marketplace 走的是 GitHub 仓库，版本号按提交号显示，不如装法一清楚；
> **两种装法选一种就好，不要重复安装**，否则「设置 → 系统 → 更新」里会出现两个更新入口，
> 都操作同一个目录，容易互相覆盖。

> 装好后地图就换了，不需要再改任何卡片或仪表盘。Home Assistant 更新版本后依然有效。

## ⚙️ 配置

添加集成后，点 **配置** 可以随时改，改完刷新浏览器生效。

| 选项 | 默认 | 说明 |
|---|---|---|
| 底图来源 | 高德（矢量） | 见下表，随时可换 |
| 首次登录页中心纬度 | 30.0 | 首次登录页地图的初始位置 |
| 首次登录页中心经度 | 103.0 | 同上 |
| 首次登录页缩放 | 1.6 | 数字越大越近，1.6 大约是亚欧大陆视野 |

### 底图怎么选

| 底图 | 特点 |
|---|---|
| **高德（矢量）** | 默认。街道、地名齐全，日常最顺眼 |
| 高德卫星 | 卫星影像 + 地名标注，看实景 |
| 腾讯（矢量） | 备选，风格与高德不同 |
| 腾讯卫星 | 纯卫星影像，无标注 |

### 写在 YAML 里

```yaml
map_cn_wg:
  provider: tencent              # gaode | gaode_satellite | tencent | tencent_satellite
  onboarding_latitude: 30.0
  onboarding_longitude: 103.0
  onboarding_zoom: 1.6
```

## 🌙 暗色主题

地图会跟着 Home Assistant 切换明暗：

- 腾讯底图：切换到腾讯自带的夜间底图，颜色正常
- 高德底图：没有夜间版本，用滤镜压暗（能看，但不如原生）
- 卫星影像：图片本身不做处理

切换主题后如果地图没跟着变，刷新一下页面。

## ❓ 常见问题

**改完底图没变化？**
配置保存后需要**刷新浏览器**。地图设置在页面加载时生效。

**地图一片空白？**
换一个底图来源试试，判断是不是单一服务商的问题；也可以在浏览器里打开 `webrd01.is.autonavi.com` 或 `rt0.map.gtimg.com` 看网络是否可达。

**标记位置和底图对不上？**
本集成只负责**底图展示**，不做坐标转换（火星坐标 GCJ-02 与 WGS84 之间的换算不在此范围内）。标记、轨迹、区域圈仍按 Home Assistant 的原始坐标绘制。

## 📮 反馈

- 问题与建议：[Issues](https://github.com/waxgourd-ha/map_cn_wg/issues)
- 使用说明：[README](https://github.com/waxgourd-ha/map_cn_wg)

## 📄 许可

[MIT](https://github.com/waxgourd-ha/map_cn_wg/blob/main/LICENSE)
