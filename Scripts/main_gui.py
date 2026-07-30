# -*- coding: utf-8 -*-
import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from app_settings import selected_unity_path, update_settings
from companion_registry import APP_EXCEL, find_app, launch_or_open_repo
from external_merge_tools import current_launcher_path, install_all
from fork_integration import (
    ForkRunningError,
    install_fork_integration,
    integration_status as fork_status,
    uninstall_fork_integration,
)
from git_integration import (
    github_desktop_status,
    install_integration,
    integration_status as git_status,
    repository_root,
    uninstall_integration,
)
from gui_common import (
    UpdateButtonController,
    apply_app_icon,
    gui_log,
    install_global_button_loading,
    make_badge,
    make_header_icon,
    make_icon_button,
    make_separator,
    make_update_card,
    run_loading_task,
    setup_merge_styles,
)
from unity_discovery import discover_unity_yaml_merge, read_project_version, select_for_project
from version import __version__ as APP_VERSION


class MainWindow:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("ExternalMergeTools v%s" % APP_VERSION)
        self.root.geometry("1040x760")
        self.root.minsize(860, 660)
        setup_merge_styles(self.root)
        apply_app_icon(self.root)
        self.status_var = tk.StringVar(self.root, value="")
        self.global_status_var = tk.StringVar(self.root, value="正在读取配置...")
        self.fork_status_var = tk.StringVar(self.root, value="")
        self.github_status_var = tk.StringVar(self.root, value="")
        self.excel_status_var = tk.StringVar(self.root, value="")
        self.repo_path_var = tk.StringVar(self.root, value="")
        self.repo_status_var = tk.StringVar(self.root, value="请选择 Unity Git 仓库")
        self.repo_mode_var = tk.StringVar(self.root, value="tracked")
        self.unity_choice_var = tk.StringVar(self.root, value="")
        self.detected = []
        self.choice_paths = {}
        self.busy = False
        self.update_controller = None
        self._build_ui()
        install_global_button_loading(self.root)
        self.refresh()
        if self.update_controller:
            self.update_controller.start_background_check()

    def _panel(self, parent, column, weight=1, padx=(0, 0)):
        panel = ttk.Frame(parent, padding=16, style="Panel.TFrame")
        panel.grid(row=0, column=column, sticky="nsew", padx=padx)
        parent.columnconfigure(column, weight=weight)
        return panel

    def _build_ui(self):
        shell = ttk.Frame(self.root, padding=(16, 16, 16, 10), style="App.TFrame")
        shell.pack(fill=tk.BOTH, expand=True)
        header = ttk.Frame(shell, style="App.TFrame")
        header.pack(fill=tk.X)
        make_header_icon(header, self.root).pack(side=tk.LEFT, padx=(0, 10))
        title_box = ttk.Frame(header, style="App.TFrame")
        title_box.pack(side=tk.LEFT, fill=tk.X, expand=True)
        title_row = ttk.Frame(title_box, style="App.TFrame")
        title_row.pack(fill=tk.X)
        ttk.Label(title_row, text="ExternalMergeTools", style="Title.TLabel").pack(side=tk.LEFT)
        make_badge(title_row, "v%s" % APP_VERSION, "primary").pack(side=tk.LEFT, padx=(10, 0))
        ttk.Label(title_box, text="Git / Fork / GitHub Desktop Unity SmartMerge 配置中心", style="Subtitle.TLabel").pack(anchor=tk.W, pady=(2, 0))

        body = ttk.Frame(shell, style="App.TFrame")
        body.pack(fill=tk.BOTH, expand=True, pady=(14, 0))
        body.rowconfigure(0, weight=1)
        left = self._panel(body, 0, weight=3, padx=(0, 12))
        right = self._panel(body, 1, weight=2)

        ttk.Label(left, text="全局配置", style="Section.TLabel").pack(anchor=tk.W)
        ttk.Label(left, textvariable=self.global_status_var, style="Panel.TLabel", wraplength=560).pack(anchor=tk.W, pady=(8, 0))
        ttk.Label(left, text="UnityYAMLMerge", style="Muted.TLabel").pack(anchor=tk.W, pady=(12, 3))
        unity_row = ttk.Frame(left, style="Panel.TFrame")
        unity_row.pack(fill=tk.X)
        self.unity_combo = ttk.Combobox(unity_row, textvariable=self.unity_choice_var, state="readonly")
        self.unity_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self.unity_combo.bind("<<ComboboxSelected>>", self._on_unity_selected)
        make_icon_button(unity_row, self.root, "定位", "folder", command=self._choose_unity_exe).pack(side=tk.LEFT)

        action_row = ttk.Frame(left, style="Panel.TFrame")
        action_row.pack(fill=tk.X, pady=(12, 0))
        self.install_all_button = make_icon_button(action_row, self.root, "一键配置全部", "check", command=self._install_all, style="Accent.TButton")
        self.install_all_button.pack(side=tk.LEFT, padx=(0, 8))
        self.uninstall_all_button = make_icon_button(action_row, self.root, "移除全局配置", "cancel", command=self._uninstall_all)
        self.uninstall_all_button.pack(side=tk.LEFT, padx=(0, 8))
        self.refresh_button = make_icon_button(action_row, self.root, "刷新", "refresh", command=self.refresh)
        self.refresh_button.pack(side=tk.LEFT)

        make_separator(left).pack(fill=tk.X, pady=16)
        ttk.Label(left, text="单仓库配置", style="Section.TLabel").pack(anchor=tk.W)
        repo_row = ttk.Frame(left, style="Panel.TFrame")
        repo_row.pack(fill=tk.X, pady=(10, 0))
        ttk.Entry(repo_row, textvariable=self.repo_path_var, state="readonly").pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        make_icon_button(repo_row, self.root, "选择仓库", "folder", command=self._choose_repo).pack(side=tk.LEFT)
        ttk.Label(left, textvariable=self.repo_status_var, style="Muted.TLabel", wraplength=560).pack(anchor=tk.W, pady=(8, 0))

        mode_row = ttk.Frame(left, style="Panel.TFrame")
        mode_row.pack(fill=tk.X, pady=(10, 0))
        ttk.Radiobutton(mode_row, text="团队共享 .gitattributes", variable=self.repo_mode_var, value="tracked", command=self._refresh_repo_status).pack(side=tk.LEFT, padx=(0, 18))
        ttk.Radiobutton(mode_row, text="仅本机 .git/info/attributes", variable=self.repo_mode_var, value="local", command=self._refresh_repo_status).pack(side=tk.LEFT)
        repo_action = ttk.Frame(left, style="Panel.TFrame")
        repo_action.pack(fill=tk.X, pady=(10, 0))
        self.repo_install_button = make_icon_button(repo_action, self.root, "配置仓库", "check", command=self._install_repo)
        self.repo_install_button.pack(side=tk.LEFT, padx=(0, 8))
        self.repo_uninstall_button = make_icon_button(repo_action, self.root, "移除仓库配置", "cancel", command=self._uninstall_repo)
        self.repo_uninstall_button.pack(side=tk.LEFT)

        ttk.Label(right, text="环境状态", style="Section.TLabel").pack(anchor=tk.W)
        for variable in (self.fork_status_var, self.github_status_var, self.excel_status_var):
            ttk.Label(right, textvariable=variable, style="Panel.TLabel", wraplength=340).pack(anchor=tk.W, pady=(9, 0))
        companion_row = ttk.Frame(right, style="Panel.TFrame")
        companion_row.pack(fill=tk.X, pady=(12, 0))
        make_icon_button(companion_row, self.root, "打开 ExcelMergeFork", "open", command=self._open_excel).pack(side=tk.LEFT)

        make_separator(right).pack(fill=tk.X, pady=16)
        (
            update_card,
            update_button,
            update_state_var,
            update_state_label,
            update_state_icon,
            progress_row,
            progress_var,
            progress_label,
            progress_bar,
        ) = make_update_card(right, self.root, include_button=True)
        update_card.pack(fill=tk.X)
        self.update_controller = UpdateButtonController(self.root, update_button, self.status_var, on_quit=self._quit)
        self.update_controller.bind_state_widget(update_state_var, update_state_label, update_state_icon)
        self.update_controller.bind_progress_widgets(progress_bar, progress_var, progress_label, progress_row)

        status = ttk.Label(shell, textvariable=self.status_var, style="Subtitle.TLabel", anchor=tk.W)
        status.pack(fill=tk.X, pady=(8, 0))

    def _selected_path(self):
        return self.choice_paths.get(self.unity_choice_var.get(), "")

    def _on_unity_selected(self, _event=None):
        path = self._selected_path()
        if path:
            update_settings(selected_unity_path=path)
        self._refresh_status_values()

    def _choose_unity_exe(self):
        path = filedialog.askopenfilename(
            title="选择 UnityYAMLMerge.exe",
            filetypes=(("UnityYAMLMerge", "UnityYAMLMerge.exe"), ("Executable", "*.exe")),
        )
        if not path:
            return
        if os.path.basename(path).lower() != "unityyamlmerge.exe":
            messagebox.showerror("文件无效", "请选择 Unity Editor 自带的 UnityYAMLMerge.exe")
            return
        update_settings(selected_unity_path=os.path.abspath(path))
        self.refresh()

    def refresh(self):
        if self.busy:
            return
        saved = selected_unity_path()
        self.detected = discover_unity_yaml_merge(extra_paths=[saved] if saved else [])
        values = []
        self.choice_paths = {}
        for item in self.detected:
            label = "%s  |  %s" % (item["version"], item["path"])
            values.append(label)
            self.choice_paths[label] = item["path"]
        self.unity_combo["values"] = values
        selected_label = next((label for label in values if os.path.normcase(self.choice_paths[label]) == os.path.normcase(saved)), "")
        self.unity_choice_var.set(selected_label or (values[0] if values else "未检测到 UnityYAMLMerge.exe"))
        self._refresh_status_values()
        self._refresh_repo_status()
        gui_log("环境状态已刷新", self.status_var)

    def _refresh_status_values(self):
        unity_path = self._selected_path()
        if unity_path:
            status = git_status(unity_path)
            self.global_status_var.set("Git：%s\n%s" % ("已配置" if status.get("installed") else "未配置", unity_path))
        else:
            self.global_status_var.set("Git：未配置\n未检测到 UnityYAMLMerge.exe")
        try:
            status = fork_status(current_launcher_path())
            if not status.get("settings_exists"):
                text = "Fork：未检测到配置"
            elif status.get("installed"):
                text = "Fork：分发器已配置"
            elif status.get("running"):
                text = "Fork：正在运行，退出后可配置"
            else:
                text = "Fork：未配置分发器"
            self.fork_status_var.set(text)
        except Exception as error:
            self.fork_status_var.set("Fork：%s" % error)
        github = github_desktop_status(unity_path) if unity_path else {"installed": False, "configured": False}
        if github.get("installed"):
            self.github_status_var.set("GitHub Desktop：%s" % ("已读取全局配置" if github.get("configured") else "已安装，尚未读取配置"))
        else:
            self.github_status_var.set("GitHub Desktop：未检测到")
        excel = find_app(APP_EXCEL, current_path=current_launcher_path())
        self.excel_status_var.set("ExcelMergeFork：%s" % ("已安装" if excel else "未检测到，点击打开仓库"))

    def _choose_repo(self):
        path = filedialog.askdirectory(title="选择 Unity Git 仓库")
        if not path:
            return
        try:
            self.repo_path_var.set(repository_root(path))
            self._refresh_repo_status()
        except Exception as error:
            messagebox.showerror("仓库无效", str(error))

    def _force_text_status(self, root):
        path = os.path.join(root, "ProjectSettings", "EditorSettings.asset")
        try:
            with open(path, "r", encoding="utf-8-sig") as stream:
                return bool(re.search(r"^\s*m_SerializationMode:\s*2\s*$", stream.read(), re.MULTILINE))
        except OSError:
            return False

    def _refresh_repo_status(self):
        root = self.repo_path_var.get()
        if not root:
            return
        selected, reason = select_for_project(self.detected, root)
        reason_labels = {"exact": "精确匹配", "series": "同系列回退", "latest": "使用全局最新", "missing": "未找到"}
        version = read_project_version(root) or "未知"
        tool = selected["version"] if selected else "无"
        force = "Force Text 已启用" if self._force_text_status(root) else "未检测到 Force Text"
        current = git_status(selected["path"] if selected else None, scope="repo", repo_path=root, attributes_mode=self.repo_mode_var.get())
        self.repo_status_var.set("项目 %s；工具 %s（%s）；%s；当前%s配置" % (version, tool, reason_labels.get(reason, reason), force, "已" if current.get("installed") else "未"))

    def _set_busy(self, busy):
        self.busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        for button in (self.install_all_button, self.uninstall_all_button, self.refresh_button, self.repo_install_button, self.repo_uninstall_button):
            button.config(state=state)

    def _task(self, text, worker, success):
        if self.busy:
            return
        self._set_busy(True)
        gui_log(text, self.status_var)
        run_loading_task(
            self.root,
            "external_merge_task",
            text,
            worker,
            lambda result: self._task_done(result, success),
            self._task_error,
        )

    def _task_done(self, result, success):
        self._set_busy(False)
        success(result)
        self.refresh()

    def _task_error(self, error):
        self._set_busy(False)
        gui_log(str(error), self.status_var, is_error=True)
        messagebox.showerror("操作失败", str(error))

    def _install_all(self):
        path = self._selected_path()
        if not path:
            messagebox.showwarning("无法配置", "未检测到 UnityYAMLMerge.exe")
            return
        if not messagebox.askokcancel("一键配置全部", "将写入用户级 Git 配置，并在 Fork 已退出时配置按文件类型分发器。"):
            return
        self._task("正在配置 Git、Fork 和 GitHub Desktop...", lambda: install_all(path), self._show_all_result)

    def _show_all_result(self, result):
        fork = result.get("fork") or {}
        suffix = "\n\nFork：%s" % ("配置完成" if fork.get("installed") else fork.get("error", "已跳过"))
        messagebox.showinfo("配置完成", "全局 Git UnityYAMLMerge 配置完成。" + suffix)

    def _uninstall_all(self):
        if not messagebox.askokcancel("移除全局配置", "将移除本工具管理的全局 Git 配置和 Fork 分发器，并保留其他用户设置。"):
            return

        def worker():
            result = {"git": uninstall_integration(scope="global")}
            try:
                result["fork"] = uninstall_fork_integration(current_launcher_path())
            except (FileNotFoundError, ForkRunningError) as error:
                result["fork"] = {"skipped": True, "error": str(error)}
            return result

        self._task("正在移除全局配置...", worker, lambda _result: messagebox.showinfo("已移除", "本工具管理的全局配置已移除。"))

    def _repo_selection(self):
        root = self.repo_path_var.get()
        if not root:
            raise ValueError("请先选择 Git 仓库")
        selected, _reason = select_for_project(self.detected, root)
        if not selected:
            raise FileNotFoundError("未检测到 UnityYAMLMerge.exe")
        return root, selected

    def _install_repo(self):
        try:
            root, selected = self._repo_selection()
        except Exception as error:
            messagebox.showerror("无法配置", str(error))
            return
        mode = self.repo_mode_var.get()
        if mode == "tracked" and not messagebox.askokcancel("配置仓库", "这会修改仓库根目录的 .gitattributes，该文件可提交给团队。"):
            return
        self._task("正在配置仓库...", lambda: install_integration(selected["path"], scope="repo", repo_path=root, attributes_mode=mode), lambda _result: messagebox.showinfo("配置完成", "仓库 UnityYAMLMerge 配置已完成。"))

    def _uninstall_repo(self):
        root = self.repo_path_var.get()
        if not root:
            messagebox.showwarning("无法移除", "请先选择 Git 仓库")
            return
        mode = self.repo_mode_var.get()
        self._task("正在移除仓库配置...", lambda: uninstall_integration(scope="repo", repo_path=root, attributes_mode=mode), lambda _result: messagebox.showinfo("已移除", "仓库中的托管配置已移除。"))

    def _open_excel(self):
        result = launch_or_open_repo(APP_EXCEL, current_path=current_launcher_path())
        gui_log("已打开 %s" % (result.get("path") or result.get("url")), self.status_var)

    def activate(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _quit(self):
        self.root.quit()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
