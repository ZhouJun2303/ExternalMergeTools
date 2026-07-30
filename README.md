# ExternalMergeTools

Windows 上的 Unity SmartMerge 配置中心。它会自动找到 Unity Editor 自带的 `UnityYAMLMerge.exe`，并为命令行 Git、Fork 和 GitHub Desktop 配置相同的 Unity YAML 合并规则。

## 功能

- 从 Unity Hub 自定义安装目录、注册表、默认安装目录和 PATH 自动发现所有 UnityYAMLMerge 版本。
- 用户级全局配置默认使用检测到的最高版本。
- 单仓库配置读取 `ProjectSettings/ProjectVersion.txt`，优先匹配项目使用的 Unity 版本。
- 单仓库规则可写入团队共享的 `.gitattributes`，也可仅写入 `.git/info/attributes`。
- Fork 使用 `ExternalMergeTools` 作为按扩展名分发器：Unity YAML 文件调用 UnityYAMLMerge，Excel 文件调用 ExcelMergeFork，其他文件回退到安装前的 Fork 合并工具。
- 与 [ForkExcelMergeTool](https://github.com/ZhouJun2303/ForkExcelMergeTool) 双向联动。

## 使用

完整单文件版无需 Python，运行 `ExternalMergeTools.exe` 后点击“一键配置全部”。配置 Fork 前请先退出 Fork。

源码运行：

```powershell
python ExternalMergeTools.py
```

命令行配置：

```powershell
ExternalMergeTools.exe --install-all
ExternalMergeTools.exe --uninstall-all
ExternalMergeTools.exe --install-global
ExternalMergeTools.exe --install-repo D:\Project --attributes tracked
ExternalMergeTools.exe --install-repo D:\Project --attributes local
```

`tracked` 修改仓库根目录 `.gitattributes`，适合提交给团队；`local` 只修改 `.git/info/attributes`。

## 写入内容

Git driver：

```text
[merge "unityyamlmerge"]
    name = Unity SmartMerge
    driver = "<UnityYAMLMerge.exe>" merge -p %O %B %A %A
    recursive = binary
```

attributes 使用 Unity Version Control 包采用的 Unity YAML 文件扩展名集合。工具只管理带 `ExternalMergeTools` begin/end 标记的区块，卸载不会删除区块外的用户配置。修改已有 attributes 和 Fork settings 前会创建时间戳备份。

Unity 项目应在 Project Settings > Editor > Asset Serialization 中使用 Force Text。本工具会检测并提示，但不会自动修改项目设置。

## 构建与测试

```powershell
python -m unittest discover -s Tests -v
build_exe.bat
package.bat --no-pause
```

构建需要 Python 3.7+、PyInstaller 和 Go。发布产物包括：

- `ExternalMergeTools.exe`
- `ExternalMergeTools-lite.exe`
- `ExternalMergeTools-package.zip`
- `ExternalMergeTools-lite-package.zip`
- `ExternalMergeTools-python.zip`
- 两个 exe 对应的 `.sha256`

`package.bat --release --no-pause` 使用已登录的 GitHub CLI 发布 Release；普通构建不会上传任何内容。
